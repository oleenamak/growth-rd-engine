"""Statistics service: deterministic, versioned, verified against statsmodels/SciPy in tests.

LLMs never produce numbers here. Agents propose designs; this module decides whether a design can
be read, and what a result means.

Conventions
- Arms: "control" (1) and "treatment" (2). Effects are treatment minus control: d = p2 - p1.
- MDE and margins are absolute differences in proportion (0.02 = 2 percentage points).
- Intervals are two-sided at 1 - alpha unless named otherwise.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from scipy import stats as sps

STATS_VERSION = "stats-1.0"
SRM_THRESHOLD = 0.001  # p below this means the split is broken: the result is invalid, not inconclusive


def _z(q: float) -> float:
    return float(sps.norm.ppf(q))


# ---------------------------------------------------------------- intervals

def wilson(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Wilson score interval for one proportion. Well behaved at 0/n and n/n."""
    if n <= 0:
        raise ValueError("n must be positive")
    if not 0 <= k <= n:
        raise ValueError("need 0 <= k <= n")
    z = _z(1 - alpha / 2)
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, mid - half), min(1.0, mid + half)


def newcombe_diff(k1: int, n1: int, k2: int, n2: int, alpha: float = 0.05) -> tuple[float, float]:
    """Newcombe hybrid score interval (method 10) for p2 - p1. Handles zero counts without corrections."""
    p1, p2 = k1 / n1, k2 / n2
    l1, u1 = wilson(k1, n1, alpha)
    l2, u2 = wilson(k2, n2, alpha)
    d = p2 - p1
    lo = d - math.sqrt((p2 - l2) ** 2 + (u1 - p1) ** 2)
    hi = d + math.sqrt((u2 - p2) ** 2 + (p1 - l1) ** 2)
    return lo, hi


def ratio_ci(k1: int, n1: int, k2: int, n2: int, alpha: float = 0.05) -> dict:
    """Relative lift p2/p1 - 1 with a log-scale (Katz) interval.

    With a zero count the log interval is undefined; we then add 0.5 to each count and 1 to each n
    (Haldane-Anscombe) and say so in the output.
    """
    corrected = k1 == 0 or k2 == 0 or k1 == n1 or k2 == n2
    a, b = (k1 + 0.5, n1 + 1) if corrected else (k1, n1)
    c, d = (k2 + 0.5, n2 + 1) if corrected else (k2, n2)
    rr = (c / d) / (a / b)
    se = math.sqrt(1 / c - 1 / d + 1 / a - 1 / b)
    z = _z(1 - alpha / 2)
    return {"lift": rr - 1, "lo": rr * math.exp(-z * se) - 1, "hi": rr * math.exp(z * se) - 1,
            "zero_count_correction": corrected}


# ---------------------------------------------------------------- tests

def two_proportion_test(k1: int, n1: int, k2: int, n2: int) -> dict:
    """Two-sided test of p1 = p2. Pooled z-test when every expected cell is at least 5, else Fisher's exact test."""
    pooled = (k1 + k2) / (n1 + n2)
    expected = [n1 * pooled, n1 * (1 - pooled), n2 * pooled, n2 * (1 - pooled)]
    if min(expected) < 5:
        _, p = sps.fisher_exact([[k2, n2 - k2], [k1, n1 - k1]], alternative="two-sided")
        return {"method": "fisher_exact", "statistic": None, "p_value": float(p)}
    se = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    if se == 0:
        return {"method": "z_pooled", "statistic": 0.0, "p_value": 1.0}
    z = (k2 / n2 - k1 / n1) / se
    return {"method": "z_pooled", "statistic": z, "p_value": float(2 * sps.norm.sf(abs(z)))}


def srm_check(assigned: list[int], allocation: list[float], threshold: float = SRM_THRESHOLD) -> dict:
    """Sample ratio mismatch: chi-square goodness of fit of assigned counts to the planned split."""
    total = sum(assigned)
    share = [a / sum(allocation) for a in allocation]
    expected = [total * s for s in share]
    chi2, p = sps.chisquare(assigned, expected)
    return {"chi2": float(chi2), "p_value": float(p), "threshold": threshold, "mismatch": bool(p < threshold)}


# ---------------------------------------------------------------- power and feasibility

def sample_size(p1: float, mde: float, alpha: float = 0.05, power: float = 0.8, ratio: float = 1.0,
                method: str = "pooled") -> dict:
    """Per-arm sample size to detect p2 = p1 + mde with a two-sided test.

    method: "pooled" (variance under H0 pooled: the classic Fleiss formula), "unpooled", or
    "arcsine" (Cohen's h; what statsmodels' NormalIndPower uses). ratio = n2 / n1.
    """
    p2 = p1 + mde
    if not (0 < p1 < 1 and 0 < p2 < 1) or mde == 0:
        raise ValueError("need 0 < p1, p1 + mde < 1 and mde != 0")
    za, zb = _z(1 - alpha / 2), _z(power)
    q1, q2 = 1 - p1, 1 - p2
    if method == "pooled":
        pb = (p1 + ratio * p2) / (1 + ratio)
        n1 = (za * math.sqrt(pb * (1 - pb) * (1 + 1 / ratio)) + zb * math.sqrt(p1 * q1 + p2 * q2 / ratio)) ** 2 / mde ** 2
    elif method == "unpooled":
        n1 = (za + zb) ** 2 * (p1 * q1 + p2 * q2 / ratio) / mde ** 2
    elif method == "arcsine":
        h = 2 * math.asin(math.sqrt(p2)) - 2 * math.asin(math.sqrt(p1))
        n1 = ((za + zb) / h) ** 2 * (1 + 1 / ratio)
    else:
        raise ValueError(f"unknown method {method!r}")
    n1c = math.ceil(n1 - 1e-9)
    return {"method": method, "n_control": n1c, "n_treatment": math.ceil(n1c * ratio - 1e-9), "exact_n_control": n1,
            "p1": p1, "p2": p2, "alpha": alpha, "power": power, "ratio": ratio}


def achieved_power(p1: float, p2: float, n1: int, n2: int, alpha: float = 0.05) -> float:
    """Power of the two-sided pooled z-test at the given sizes (normal approximation)."""
    za = _z(1 - alpha / 2)
    r = n2 / n1
    pb = (p1 + r * p2) / (1 + r)
    num = abs(p2 - p1) * math.sqrt(n1) - za * math.sqrt(pb * (1 - pb) * (1 + 1 / r))
    return float(sps.norm.cdf(num / math.sqrt(p1 * (1 - p1) + p2 * (1 - p2) / r)))


ALTERNATIVES = {
    "optimization": "Not enough traffic for a controlled test. Try a validation test (one arm against a preset bar: "
                    "sign-ups, replies, pre-orders) or discovery (5-8 interviews) to narrow the question first.",
    "validation": "Not enough volume to clear the bar with confidence. Run discovery first (interviews, smoke-test "
                  "landing page) or lower the decision's stakes.",
}


def feasibility(plan: dict) -> dict:
    """Can this design be read in time? Uses the plan's traffic, maturation and maximum duration."""
    mode = plan["evidence_mode"]
    if mode == "discovery":
        return {"feasible": True, "reason": "discovery has no sample-size requirement; results are directional only"}
    if mode == "validation":
        n = plan["sample_size_per_arm"]
        lo, hi = wilson(round(n * plan["baseline"]), n, plan["alpha"])
        need = plan["mde"] / 2
        half = (hi - lo) / 2
        days = math.ceil(n / plan["daily_eligible"]) + plan.get("maturation_days", 0)
        ok = half <= need and days <= plan["max_duration_days"]
        return {"feasible": ok, "interval_half_width": half, "needed_half_width": need, "days": days,
                "reason": None if ok else ALTERNATIVES["validation"]}
    req = sample_size(plan["baseline"], plan["mde"], plan["alpha"], plan["power"], plan.get("allocation_ratio", 1.0),
                      plan.get("sample_size_method", "pooled"))
    planned = plan["sample_size_per_arm"]
    total = req["n_control"] + req["n_treatment"]
    days = math.ceil(total / plan["daily_eligible"]) + plan.get("maturation_days", 0)
    powered = planned >= req["n_control"]
    in_time = days <= plan["max_duration_days"]
    reasons = []
    if not powered:
        p_at_plan = achieved_power(plan["baseline"], plan["baseline"] + plan["mde"], planned,
                                   math.ceil(planned * plan.get("allocation_ratio", 1.0)), plan["alpha"])
        reasons.append(f"underpowered: {planned}/arm planned, {req['n_control']}/arm needed (power at plan: {p_at_plan:.0%})")
    if not in_time:
        reasons.append(f"too slow: {days} days needed at {plan['daily_eligible']}/day, limit {plan['max_duration_days']}")
    return {"feasible": powered and in_time, "required": req, "days_needed": days, "reasons": reasons,
            "recommendation": None if powered and in_time else ALTERNATIVES["optimization"]}


# ---------------------------------------------------------------- analysis and classification

@dataclass
class Arm:
    assigned: int
    conversions: int
    exposed: int | None = None


def validity_checks(plan: dict, control: Arm, treatment: Arm) -> list[dict]:
    checks = []
    for name, a in (("control", control), ("treatment", treatment)):
        if a.assigned <= 0:
            checks.append({"check": f"{name}_has_units", "ok": False, "detail": "no units assigned"})
        denom = a.exposed if a.exposed is not None else a.assigned
        if a.exposed is not None and a.exposed > a.assigned:
            checks.append({"check": f"{name}_exposure", "ok": False, "detail": "more exposed than assigned: tracking error"})
        if a.conversions > denom:
            checks.append({"check": f"{name}_conversions", "ok": False, "detail": "more conversions than units: tracking error"})
    if all(c["ok"] for c in checks):
        srm = srm_check([control.assigned, treatment.assigned], [1.0, plan.get("allocation_ratio", 1.0)])
        checks.append({"check": "sample_ratio", "ok": not srm["mismatch"],
                       "detail": f"chi2 p = {srm['p_value']:.2g} (invalid below {SRM_THRESHOLD})"})
    return checks


def analyze(plan: dict, control: Arm, treatment: Arm, guardrails: list[dict] | None = None) -> dict:
    """Analyze a two-arm binary experiment against its preregistered plan."""
    alpha = plan["alpha"]
    checks = validity_checks(plan, control, treatment)
    out = {"stats_version": STATS_VERSION, "validity": checks, "plan_hash": plan.get("_hash")}
    if not all(c["ok"] for c in checks):
        out.update(outcome_class="invalid", decision_grade=True,
                   reason="validity check failed: fix assignment or tracking before reading the effect")
        return out
    n1 = control.exposed if control.exposed is not None else control.assigned
    n2 = treatment.exposed if treatment.exposed is not None else treatment.assigned
    k1, k2 = control.conversions, treatment.conversions
    p1, p2 = k1 / n1, k2 / n2
    d = p2 - p1
    lo, hi = newcombe_diff(k1, n1, k2, n2, alpha)
    test = two_proportion_test(k1, n1, k2, n2)
    margin = plan.get("equivalence_margin") or abs(plan["mde"])
    elo, ehi = newcombe_diff(k1, n1, k2, n2, 2 * alpha)  # (1 - 2 alpha) interval = two one-sided tests at alpha
    equivalent = -margin < elo and ehi < margin
    practical = plan.get("practical_threshold")
    practical = abs(plan["mde"]) if practical is None else practical
    sign = 1 if plan.get("direction", "increase") == "increase" else -1
    significant = test["p_value"] < alpha
    interim = plan.get("stopping_rule", "fixed_horizon") == "fixed_horizon" and min(n1, n2) < plan["sample_size_per_arm"]
    guard_out: list[dict] = []
    for g in guardrails or []:
        gd = g["treatment"][0] / g["treatment"][1] - g["control"][0] / g["control"][1]
        guard_out.append({"metric": g["metric"], "increase": gd, "max_increase": g["max_increase"],
                          "breached": gd > g["max_increase"]})
    out.update(
        control={"n": n1, "conversions": k1, "rate": p1, "ci": wilson(k1, n1, alpha)},
        treatment={"n": n2, "conversions": k2, "rate": p2, "ci": wilson(k2, n2, alpha)},
        difference={"estimate": d, "ci": [lo, hi], "ci_level": 1 - alpha, "method": "newcombe_hybrid_score"},
        relative=ratio_ci(k1, n1, k2, n2, alpha),
        test=test,
        equivalence={"margin": margin, "ci_90": [elo, ehi], "equivalent": equivalent},
        practically_significant=sign * d >= practical,
        guardrails=guard_out,
    )
    if interim:
        out.update(outcome_class=None, decision_grade=False,
                   reason=f"interim look: {min(n1, n2)}/{plan['sample_size_per_arm']} per arm under a fixed-horizon "
                          "plan. Not decision-grade; reading early inflates false positives")
        return out
    if significant and sign * d > 0:
        cls = "positive"
    elif significant:
        cls = "negative"
    elif equivalent:
        cls = "neutral"
    else:
        cls = "inconclusive"
    reasons = {
        "positive": "significant in the hypothesized direction",
        "negative": "significant against the hypothesized direction",
        "neutral": f"no significant effect and the 90% interval sits inside +/-{margin:.3g}: the effect is too small to matter",
        "inconclusive": "no significant effect, and the interval is too wide to rule out an effect that matters",
    }
    out.update(outcome_class=cls, decision_grade=True, reason=reasons[cls])
    if any(g["breached"] for g in guard_out):
        out["reason"] = reasons[cls] + "; a guardrail was breached: do not ship"
    return out


def analyze_validation(plan: dict, conversions: int, n: int) -> dict:
    """One arm against a preregistered bar (e.g. 'at least 10% of visitors sign up'). Evidence of demand, not causal lift."""
    alpha, bar = plan["alpha"], plan["success_threshold"]
    lo, hi = wilson(conversions, n, alpha)
    interim = n < plan["sample_size_per_arm"]
    out = {"stats_version": STATS_VERSION, "rate": conversions / n, "ci": [lo, hi], "bar": bar, "n": n,
           "claim_type": "demand", "validity": [{"check": "counts", "ok": 0 <= conversions <= n, "detail": ""}]}
    if not 0 <= conversions <= n:
        return {**out, "outcome_class": "invalid", "decision_grade": True, "reason": "tracking error"}
    if interim:
        return {**out, "outcome_class": None, "decision_grade": False, "reason": "interim look, not decision-grade"}
    cls = "positive" if lo > bar else "negative" if hi < bar else "inconclusive"
    return {**out, "outcome_class": cls, "decision_grade": True,
            "reason": {"positive": "interval clears the bar", "negative": "interval sits below the bar",
                       "inconclusive": "interval straddles the bar"}[cls]}


# ---------------------------------------------------------------- forecasts

def brier(pairs: list[tuple[float, int]], bins: int = 5) -> dict:
    """Brier score with sample size, standard error and a reliability table (stated probability vs observed rate)."""
    n = len(pairs)
    if n == 0:
        return {"n": 0, "brier": None, "se": None, "bins": []}
    sq = [(p - o) ** 2 for p, o in pairs]
    b = sum(sq) / n
    se = math.sqrt(sum((x - b) ** 2 for x in sq) / (n - 1) / n) if n > 1 else None
    table = []
    for i in range(bins):
        lo, hi = i / bins, (i + 1) / bins
        inb = [(p, o) for p, o in pairs if lo <= p < hi or (i == bins - 1 and p == 1.0)]
        if inb:
            table.append({"bin": f"{lo:.1f}-{hi:.1f}", "n": len(inb), "mean_forecast": sum(p for p, _ in inb) / len(inb),
                          "observed": sum(o for _, o in inb) / len(inb)})
    return {"n": n, "brier": b, "se": se, "bins": table, "baseline_brier_0.5": 0.25}
