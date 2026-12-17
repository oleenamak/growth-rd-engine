"""End-to-end and invariant tests for the loop: lifecycle, governance, learning, decision intelligence, evals, dashboard."""
from __future__ import annotations

import datetime as dt
import json

import pytest

from decisions_engine import db, demo, evals, governance, intelligence, learning, lifecycle, metrics, site
from decisions_engine.lifecycle import LockedPlanError, TransitionError


@pytest.fixture
def con():
    c = db.connect(":memory:")
    governance.ensure_policy(c)
    yield c
    db.set_clock(None)


def plan(**kw):
    base = {"objective": "o", "evidence_mode": "optimization", "hypothesis": "h", "mechanism": "m", "population": "p",
            "assignment_unit": "user", "control": "c", "treatment": "t", "primary_metric": "conv", "baseline": 0.20,
            "mde": 0.02, "alpha": 0.05, "power": 0.8, "sample_size_per_arm": 6510, "daily_eligible": 1000,
            "maturation_days": 0, "max_duration_days": 28, "decision_rule": "ship if positive", "guardrails": []}
    base.update(kw)
    return base


def hyp(con, **kw):
    return lifecycle.propose_hypothesis(con, {"statement": "X lifts Y by 2 pp", "mechanism": "because", "primary_metric": "conv",
                                              **kw}, "agent", "simulated")


def envelope(con, days=30):
    return governance.grant_envelope(con, {"action_types": ["launch_experiment", "stop_experiment"], "experiment_ids": "*"},
                                     budget_cap=0, days=days, approved_by="human")


def launched(con, **kw):
    e = lifecycle.create_experiment(con, hyp(con), "t", plan(**kw), "simulated")
    assert lifecycle.validate_design(con, e)["feasible"]
    envelope(con)
    assert lifecycle.launch(con, e, "launch:" + e)["status"] == "done"
    return e


# ---------------------------------------------------------------- lifecycle

def test_state_machine_rejects_skipping_steps(con):
    e = lifecycle.create_experiment(con, hyp(con), "t", plan(), "simulated")
    with pytest.raises(TransitionError):
        lifecycle.transition(con, e, "running", "agent")
    with pytest.raises(TransitionError):
        lifecycle.record_results(con, e, [{"arm": "control", "assigned": 10, "conversions": 1}], "x")


def test_launch_without_approval_is_held_and_blocks(con):
    e = lifecycle.create_experiment(con, hyp(con), "t", plan(), "simulated")
    lifecycle.validate_design(con, e)
    out = lifecycle.launch(con, e, "launch:" + e)
    assert out["status"] == "held" and lifecycle.state(con, e) == "blocked"
    # a human grants an envelope; the same key is authorized again (held outcomes are not replayed)
    envelope(con)
    lifecycle.unblock(con, e, "human")
    again = lifecycle.launch(con, e, "launch:" + e)
    assert again["status"] == "done" and not again["replayed"] and lifecycle.state(con, e) == "running"


def test_completed_launch_is_idempotent(con):
    e = launched(con)
    r = lifecycle.launch(con, e, "launch:" + e)
    assert r["replayed"] and lifecycle.state(con, e) == "running"
    assert db.one(con, "select count(*) as n from executions where idempotency_key = ?", "launch:" + e)["n"] == 1


def test_expired_envelope_does_not_authorize(con):
    db.set_clock(dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc))
    envelope(con, days=10)
    db.advance(days=11)
    e = lifecycle.create_experiment(con, hyp(con), "t", plan(), "simulated")
    lifecycle.validate_design(con, e)
    assert lifecycle.launch(con, e, "k")["status"] == "held"


def test_underpowered_design_is_rejected_with_a_reason(con):
    e = lifecycle.create_experiment(con, hyp(con), "t", plan(sample_size_per_arm=800), "simulated")
    f = lifecycle.validate_design(con, e)
    assert not f["feasible"] and "underpowered" in f["reasons"][0]
    assert lifecycle.state(con, e) == "blocked"


def test_plan_is_locked_at_launch(con):
    e = launched(con)
    with pytest.raises(LockedPlanError):
        lifecycle.update_plan(con, e, {"mde": 0.01})


def test_interim_read_is_not_decision_grade(con):
    e = launched(con)
    lifecycle.record_results(con, e, [{"arm": "control", "assigned": 2000, "conversions": 400},
                                      {"arm": "treatment", "assigned": 2000, "conversions": 470}], "sim")
    a = lifecycle.evaluate(con, e)
    assert not a["decision_grade"] and lifecycle.state(con, e) == "running"


def test_srm_makes_result_invalid(con):
    e = launched(con)
    lifecycle.record_results(con, e, [{"arm": "control", "assigned": 6510, "conversions": 1300},
                                      {"arm": "treatment", "assigned": 5860, "conversions": 1250}], "sim")
    lifecycle.complete(con, e)
    assert lifecycle.evaluate(con, e)["outcome_class"] == "invalid"


def test_guardrail_breach_stops_experiment(con):
    e = launched(con)
    lifecycle.record_results(con, e, [{"arm": "control", "assigned": 2100, "conversions": 420},
                                      {"arm": "treatment", "assigned": 2100, "conversions": 440}], "sim")
    g = lifecycle.check_guardrails(con, e, [{"metric": "unsub", "control": (21, 2100), "treatment": (48, 2100),
                                             "max_increase": 0.005}], "guard:" + e)
    assert g["status"] == "done" and lifecycle.state(con, e) == "stopped"


# ---------------------------------------------------------------- governance

def test_prohibited_and_unknown_actions(con):
    assert governance.authorize(con, {"action_type": "use_personal_data"})["decision"] == "deny"
    assert governance.authorize(con, {"action_type": "rewrite_pricing"})["decision"] == "hold"
    assert governance.authorize(con, {"action_type": "stop_experiment"})["decision"] == "allow"


def test_budget_cap_ledger_and_revocation(con):
    env = governance.grant_envelope(con, {"action_types": ["spend_budget"], "channels": ["ads"]}, 300, 14, "human")
    act = {"action_type": "spend_budget", "amount": 200, "channel": "ads"}
    assert governance.execute(con, "s1", act)["status"] == "done"
    assert governance.execute(con, "s1", act)["replayed"]  # retry: no second charge
    assert governance.execute(con, "s2", {**act, "amount": 150})["status"] == "denied"
    assert db.one(con, "select sum(amount) as s from spend_ledger")["s"] == 200
    governance.revoke_envelope(con, env, "human")
    assert governance.execute(con, "s3", {**act, "amount": 10})["status"] == "held"


def test_failed_execution_is_recorded_not_swallowed(con):
    def boom():
        raise RuntimeError("provider down")
    r = governance.execute(con, "f1", {"action_type": "propose_hypothesis"}, fn=boom)
    assert r["status"] == "failed" and "provider down" in r["result"]["error"]


# ---------------------------------------------------------------- learning and beliefs

def _positive(con):
    e = launched(con)
    lifecycle.record_results(con, e, [{"arm": "control", "assigned": 6510, "conversions": 1302},
                                      {"arm": "treatment", "assigned": 6510, "conversions": 1530}], "sim")
    lifecycle.complete(con, e)
    lifecycle.evaluate(con, e)
    return e


LP = {"expected": "+2", "actual": "+3.5", "conclusion": "X lifts Y for new users", "applicability": "all new users",
      "remaining_uncertainty": "long-run effect", "next_action": "ship to 100%", "supports_hypothesis": True}


def test_learning_needs_decision_grade_evidence(con):
    e = launched(con)
    with pytest.raises(ValueError):
        learning.record(con, e, LP)


def test_validated_learning_updates_belief_and_seeds_next_hypothesis(con):
    e = _positive(con)
    lr = learning.record(con, e, LP)
    assert lr["validated"] and lifecycle.state(con, e) == "closed"
    b = learning.add_belief(con, "X lifts Y", "all", 0.5, "simulated")
    u = learning.update_belief(con, b, lr["id"], supports=True)
    assert u["before"] == 0.5 and u["after"] == 0.75
    h = learning.next_hypothesis(con, lr["id"], {"statement": "X also lifts Z for invited users", "mechanism": "same blank page",
                                                 "primary_metric": "z"})
    trail = learning.provenance(con, "hypothesis", h)
    assert [t["to_type"] for t in trail][-1] == "hypothesis" and any(t["from_type"] == "learning" for t in trail)


def test_invalid_result_is_operational_not_validated(con):
    e = launched(con)
    lifecycle.record_results(con, e, [{"arm": "control", "assigned": 6510, "conversions": 1300},
                                      {"arm": "treatment", "assigned": 5860, "conversions": 1250}], "sim")
    lifecycle.complete(con, e)
    lifecycle.evaluate(con, e)
    lr = learning.record(con, e, LP)
    assert not lr["validated"] and lr["kind"] == "operational"
    b = learning.add_belief(con, "c", "s", 0.5, "simulated")
    with pytest.raises(ValueError):
        learning.update_belief(con, b, lr["id"], supports=True)


# ---------------------------------------------------------------- decision intelligence

def test_opportunity_score_is_transparent():
    s = intelligence.opportunity_score(dict(strategic_alignment=5, commercial_upside=5, evidence=5, learning_value=5,
                                            speed_to_signal=5, resource_efficiency=5))
    assert s["score"] == 100 and s["band"] == "priority" and "uncalibrated" in s["version"]


def test_voi_states_what_it_leaves_out():
    v = intelligence.value_of_information(40000, 0.5, 0.8, 3000)
    assert v["avoided_loss"] == 16000 and v["voi"] == 13000 and "false positives" in v["excludes"]


def test_quality_is_scored_before_outcome_and_weakest_link_gates(con):
    d = intelligence.record_decision(con, "s", "launch", "r", ["a", "b"], "demo")
    q = intelligence.score_decision_quality(con, d, dict(framing=5, alternatives=2, information=5, tradeoffs=5, reasoning=5,
                                                         commitment=5, rationale="one option only was compared"), "reviewer")
    assert not q["pass"] and q["weakest"] == "alternatives"
    intelligence.resolve_decision(con, d, "go", "human", outcome_known=True)
    with pytest.raises(ValueError):
        intelligence.score_decision_quality(con, d, dict(framing=5, alternatives=5, information=5, tradeoffs=5, reasoning=5,
                                                         commitment=5, rationale="scored after the result: hindsight"),
                                            "reviewer")


# ---------------------------------------------------------------- evals

def test_eval_scores_against_ground_truth_and_gates_autonomy(con):
    evals.make_cases(con, n_per_truth=10)
    naive = evals.run(con, "naive_point_estimate")
    engine = evals.run(con, "engine_rules")
    assert engine["accuracy"] > naive["accuracy"]
    assert evals.autonomy_level(100, 0.95, 1)["level"].startswith("L1")
    assert evals.autonomy_level(10, 0.99, 0)["level"].startswith("L2")
    assert evals.autonomy_level(100, 0.92, 0)["level"].startswith("L3")


def test_recorded_predictions_can_be_scored_without_a_model(con):
    cases = evals.make_cases(con, n_per_truth=2)
    preds = {c["id"]: {"prediction": "dont_ship", "confidence": 0.3} for c in cases}
    r = evals.run(con, "recorded_llm", preds)
    assert r["n"] == 8 and r["false_ship"] == 0 and r["calibration"]["n"] == 8


# ---------------------------------------------------------------- the full loop, metrics and dashboard

def test_demo_end_to_end_metrics_and_site(tmp_path):
    out = demo.run(str(tmp_path / "demo.db"), quiet=True)
    con = db.connect(out["db"])
    log = "\n".join(out["log"])
    for must in ["E1 result    positive", "rejected: underpowered", "E3 result    invalid", "E4 result    neutral",
                 "use_personal_data: denied", "replayed=True", "adaptive"]:
        assert must in log, must
    m = metrics.compute(con)
    assert m["learning_velocity"]["n"] >= 1 and m["decision_throughput"]["n"] >= 1
    assert m["commercial_impact"]["value"] is None  # never invented
    # learning velocity counts only validated learnings
    assert db.one(con, "select count(*) as n from learnings where validated = 1 and outcome_class in"
                       " ('invalid', 'inconclusive')")["n"] == 0
    files = site.build(con, str(tmp_path / "site"))
    assert len(files) >= 6
    html = (tmp_path / "site" / "index.html").read_text()
    assert "Learning velocity" in html and "simulated" in html
    assert json.loads(json.dumps(metrics.dictionary()))[0]["version"] == 1
