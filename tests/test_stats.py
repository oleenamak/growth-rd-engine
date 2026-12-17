"""Statistics are verified against independent implementations (statsmodels, SciPy) and published fixtures."""
import math

import pytest
from statsmodels.stats.power import NormalIndPower
from statsmodels.stats.proportion import (
    confint_proportions_2indep,
    proportion_confint,
    proportion_effectsize,
    proportions_ztest,
)

from decisions_engine import stats as S

PLAN = {"evidence_mode": "optimization", "baseline": 0.20, "mde": 0.02, "alpha": 0.05, "power": 0.8,
        "sample_size_per_arm": 6510, "daily_eligible": 1000, "max_duration_days": 28, "maturation_days": 0}


# ---- sample size: the spec fixture (20% baseline, +2 pp, 80% power, two-sided 5%)

def test_spec_fixture_pooled_is_6510():
    assert S.sample_size(0.20, 0.02, method="pooled")["n_control"] == 6510


def test_spec_fixture_unpooled_is_6507():
    assert S.sample_size(0.20, 0.02, method="unpooled")["n_control"] == 6507


@pytest.mark.parametrize("p1,mde,ratio", [(0.20, 0.02, 1.0), (0.05, 0.01, 1.0), (0.30, -0.03, 1.0), (0.10, 0.02, 2.0)])
def test_arcsine_matches_statsmodels(p1, mde, ratio):
    h = proportion_effectsize(p1 + mde, p1)
    sm = NormalIndPower().solve_power(effect_size=abs(h), alpha=0.05, power=0.8, ratio=ratio, alternative="two-sided")
    ours = S.sample_size(p1, mde, ratio=ratio, method="arcsine")["exact_n_control"]
    assert ours == pytest.approx(sm, rel=2e-3)  # statsmodels adds the far-tail term; difference < 0.2%


def test_achieved_power_at_required_n_is_about_80pct():
    n = S.sample_size(0.20, 0.02, method="pooled")["n_control"]
    assert S.achieved_power(0.20, 0.22, n, n) == pytest.approx(0.80, abs=0.005)


# ---- feasibility: underpowered designs are rejected with an alternative

def test_underpowered_design_rejected():
    f = S.feasibility({**PLAN, "sample_size_per_arm": 800, "daily_eligible": 60})
    assert not f["feasible"]
    assert any("underpowered" in r for r in f["reasons"])
    assert "validation" in f["recommendation"]


def test_powered_design_feasible():
    f = S.feasibility(PLAN)
    assert f["feasible"] and f["days_needed"] == 14


# ---- intervals

@pytest.mark.parametrize("k,n", [(0, 20), (3, 20), (20, 20), (412, 2000)])
def test_wilson_matches_statsmodels(k, n):
    lo, hi = proportion_confint(k, n, alpha=0.05, method="wilson")
    assert S.wilson(k, n) == pytest.approx((lo, hi), abs=1e-12)


@pytest.mark.parametrize("k1,n1,k2,n2", [(40, 200, 56, 200), (0, 50, 4, 50), (1300, 6510, 1432, 6510), (10, 10, 7, 10)])
def test_newcombe_matches_statsmodels(k1, n1, k2, n2):
    # statsmodels compares the first sample to the second; ours is treatment (2) minus control (1)
    lo, hi = confint_proportions_2indep(k2, n2, k1, n1, method="newcomb", compare="diff", alpha=0.05)
    assert S.newcombe_diff(k1, n1, k2, n2) == pytest.approx((lo, hi), abs=1e-10)


def test_ratio_matches_statsmodels_log_method():
    lo, hi = confint_proportions_2indep(56, 200, 40, 200, method="log", compare="ratio", alpha=0.05)
    r = S.ratio_ci(40, 200, 56, 200)
    assert (r["lo"] + 1, r["hi"] + 1) == pytest.approx((lo, hi), abs=1e-10)
    assert r["lift"] == pytest.approx(0.4)


def test_ratio_zero_count_is_corrected_and_flagged():
    r = S.ratio_ci(0, 50, 4, 50)
    assert r["zero_count_correction"] and math.isfinite(r["hi"])


# ---- tests

def test_z_matches_statsmodels():
    ours = S.two_proportion_test(1300, 6510, 1432, 6510)
    z, p = proportions_ztest([1432, 1300], [6510, 6510])
    assert ours["method"] == "z_pooled"
    assert ours["statistic"] == pytest.approx(z) and ours["p_value"] == pytest.approx(p)


def test_small_counts_use_fisher():
    assert S.two_proportion_test(0, 12, 3, 12)["method"] == "fisher_exact"


def test_srm_detects_broken_split():
    assert S.srm_check([5000, 5000], [1, 1])["mismatch"] is False
    assert S.srm_check([5000, 5400], [1, 1])["mismatch"] is True


# ---- classification: the four acceptance cases

def arms(k1, n1, k2, n2):
    return S.Arm(n1, k1), S.Arm(n2, k2)


def test_positive():
    a = S.analyze(PLAN, *arms(1300, 6510, 1480, 6510))
    assert a["outcome_class"] == "positive" and a["decision_grade"]


def test_negative():
    assert S.analyze(PLAN, *arms(1400, 6510, 1250, 6510))["outcome_class"] == "negative"


def test_neutral_vs_inconclusive_same_point_estimate():
    """Same +0.1 pp estimate: precise enough to rule out a 2 pp effect -> neutral; too imprecise -> inconclusive."""
    big = {**PLAN, "sample_size_per_arm": 40000}
    neutral = S.analyze(big, *arms(8000, 40000, 8040, 40000))
    small = S.analyze({**PLAN, "sample_size_per_arm": 2000}, *arms(400, 2000, 402, 2000))
    assert neutral["outcome_class"] == "neutral"
    assert small["outcome_class"] == "inconclusive"
    assert neutral["difference"]["estimate"] == pytest.approx(small["difference"]["estimate"])


def test_srm_makes_result_invalid_not_inconclusive():
    a = S.analyze(PLAN, S.Arm(6510, 1300), S.Arm(7200, 1500))
    assert a["outcome_class"] == "invalid"


def test_tracking_error_invalid():
    a = S.analyze(PLAN, S.Arm(6510, 1300, exposed=6000), S.Arm(6510, 6200, exposed=6100))
    assert a["outcome_class"] == "invalid"


def test_interim_look_is_not_decision_grade():
    a = S.analyze(PLAN, *arms(300, 1500, 380, 1500))
    assert a["decision_grade"] is False and a["outcome_class"] is None


def test_guardrail_breach_reported():
    a = S.analyze(PLAN, *arms(1300, 6510, 1480, 6510),
                  guardrails=[{"metric": "unsubscribe", "control": (65, 6510), "treatment": (140, 6510), "max_increase": 0.005}])
    assert a["guardrails"][0]["breached"] and "do not ship" in a["reason"]


def test_validation_mode():
    plan = {"alpha": 0.05, "success_threshold": 0.05, "sample_size_per_arm": 400}
    assert S.analyze_validation(plan, 40, 400)["outcome_class"] == "positive"
    assert S.analyze_validation(plan, 22, 400)["outcome_class"] == "inconclusive"
    assert S.analyze_validation(plan, 5, 400)["outcome_class"] == "negative"
    assert S.analyze_validation(plan, 5, 100)["decision_grade"] is False


def test_brier():
    b = S.brier([(0.9, 1), (0.8, 1), (0.3, 0), (0.6, 0)])
    assert b["n"] == 4 and b["brier"] == pytest.approx((0.01 + 0.04 + 0.09 + 0.36) / 4)
