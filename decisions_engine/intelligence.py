"""Decision intelligence: opportunity score, value of information, decision quality.

All three are transparent, reproducible from stored inputs, and labeled uncalibrated until enough
outcomes exist to fit them. Risk (governance.py) is kept separate on purpose: a high-value idea
can still be high-risk, and one number would hide that.
"""
from __future__ import annotations

import json

from . import db, work
from .contracts import QualityScores, Rubric

WEIGHTS = {"strategic_alignment": 0.20, "commercial_upside": 0.25, "evidence": 0.15,
           "learning_value": 0.20, "speed_to_signal": 0.10, "resource_efficiency": 0.10}
BANDS = [(80, "priority"), (65, "explore"), (50, "strengthen evidence"), (0, "deprioritize")]
RUBRIC_VERSION = "opportunity-v0 (uncalibrated: starting weights, not fitted)"


def opportunity_score(r: Rubric | dict) -> dict:
    r = r if isinstance(r, Rubric) else Rubric(**r)
    vals = r.model_dump()
    score = 100 * sum(WEIGHTS[k] * vals[k] / 5 for k in WEIGHTS)
    band = next(b for cut, b in BANDS if score >= cut)
    return {"score": round(score, 1), "band": band, "ratings": vals, "weights": WEIGHTS, "version": RUBRIC_VERSION}


def value_of_information(investment_at_risk: float, p_failure: float, p_detect: float, test_cost: float) -> dict:
    """Simplified avoided-loss VOI: the loss a test lets you avoid, minus what the test costs.

    Leaves out false positives, missed upside, delay and alternatives (stated in the output).
    """
    for name, p in (("p_failure", p_failure), ("p_detect", p_detect)):
        if not 0 <= p <= 1:
            raise ValueError(f"{name} must be a probability")
    avoided = investment_at_risk * p_failure * p_detect
    return {"avoided_loss": avoided, "test_cost": test_cost, "voi": avoided - test_cost, "worth_testing": avoided > test_cost,
            "assumptions": {"investment_at_risk": investment_at_risk, "p_failure": p_failure, "p_detect": p_detect},
            "excludes": ["false positives", "missed upside", "cost of delay", "alternative actions"]}


QUALITY_ANCHORS = {
    "framing": ("vague", "objective stated", "objective + constraints + success criteria"),
    "alternatives": ("one option", "several options", "feasible options incl. status quo"),
    "information": ("unsupported", "relevant", "traceable, with uncertainty"),
    "tradeoffs": ("ignored", "acknowledged", "quantified"),
    "reasoning": ("assertion", "logical", "sensitivity tested"),
    "commitment": ("none", "an action", "owner + deadline + trigger"),
}
QUALITY_MIN = 3


def score_decision_quality(con, decision_id: str, scores: QualityScores | dict, scorer: str) -> dict:
    """Weakest-link gate: every dimension must reach 3. Rejected if the outcome is already known (hindsight bias)."""
    s = scores if isinstance(scores, QualityScores) else QualityScores(**scores)
    d = db.one(con, "select outcome_known_at from decisions where id = ?", decision_id)
    if d is None:
        raise KeyError(decision_id)
    if d["outcome_known_at"]:
        raise ValueError(f"{decision_id}: outcome already known at {d['outcome_known_at']}; quality must be scored before")
    vals = s.model_dump()
    rationale = vals.pop("rationale")
    weakest = min(vals, key=vals.get)
    passed = all(v >= QUALITY_MIN for v in vals.values())
    out = {"scores": vals, "weakest": weakest, "pass": passed, "min_required": QUALITY_MIN, "rationale": rationale,
           "scorer": scorer}
    with con:
        con.execute("update decisions set quality_json = ?, quality_pass = ?, quality_scored_at = ? where id = ?",
                    (json.dumps(out), int(passed), db.now(), decision_id))
        db.event(con, scorer, "decision", decision_id, "quality_scored", passed=passed, weakest=weakest)
    return out


def record_decision(con, subject: str, kind: str, recommendation: str, alternatives: list[str], label: str,
                    experiment_id: str | None = None, policy_verdict: dict | None = None,
                    project_id: str | None = None, campaign_id: str | None = None,
                    owner: str | None = None, rationale: str | None = None) -> str:
    project_id = work.ensure_campaign_project(con, project_id, campaign_id)
    did = db.new_id("dec")
    with con:
        con.execute("insert into decisions (id, experiment_id, subject, kind, recommendation, alternatives_json,"
                    " policy_verdict_json, data_label, created_at, project_id,campaign_id,owner,rationale)"
                    " values (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (did, experiment_id, subject, kind, recommendation, json.dumps(alternatives),
                     json.dumps(policy_verdict) if policy_verdict else None, label, db.now(),
                     project_id, campaign_id, owner, rationale))
        db.event(con, owner or "agent", "decision", did, "recommended")
    return did


def resolve_decision(con, decision_id: str, decision: str, decided_by: str, outcome_known: bool = False):
    with con:
        con.execute("update decisions set decision = ?, decided_by = ?, decided_at = ?, outcome_known_at = ? where id = ?",
                    (decision, decided_by, db.now(), db.now() if outcome_known else None, decision_id))
        db.event(con, decided_by, "decision", decision_id, "resolved", decision=decision)
