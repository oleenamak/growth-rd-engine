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


def create_objective(con, project_id: str, title: str, north_star_metric: str | None, owner: str,
                     label: str = "real") -> str:
    """Create a project's measurable outcome objective."""
    if not db.one(con, "select id from projects where id = ?", project_id):
        raise ValueError(f"unknown project: {project_id}")
    oid = db.new_id("obj")
    with con:
        con.execute("insert into objectives (id,title,north_star_metric,data_label,created_at,project_id) "
                    "values (?,?,?,?,?,?)", (oid, title, north_star_metric, label, db.now(), project_id))
        db.event(con, owner, "objective", oid, "created", project_id=project_id)
    return oid


def capture_signal(con, project_id: str, title: str, notes: str, source: str, owner: str,
                   label: str = "real") -> str:
    """Capture an observation or idea as a signal without pretending it is already a validated opportunity."""
    project = db.one(con, "select objective_id from projects where id = ?", project_id)
    if project is None:
        raise ValueError(f"unknown project: {project_id}")
    sid = db.new_id("sig")
    with con:
        con.execute("insert into signals (id,objective_id,title,source,observed_at,data_label,project_id,owner,notes,status) "
                    "values (?,?,?,?,?,?,?,?,?,?)",
                    (sid, project["objective_id"], title, source or None, db.now(), label,
                     project_id, owner, notes or None, "new"))
        db.event(con, owner, "signal", sid, "captured", project_id=project_id, source=source or None)
    return sid


def qualify_signal(con, signal_id: str, title: str, decision_question: str, owner: str,
                   rubric: Rubric | dict, investment_at_risk: float | None = None,
                   p_failure: float | None = None, p_detect: float | None = None,
                   test_cost: float | None = None) -> dict:
    """Score an opportunity separately from risk and feasibility; VOI is optional and assumption-labeled."""
    sig = db.one(con, "select * from signals where id = ?", signal_id)
    if sig is None:
        raise ValueError(f"unknown signal: {signal_id}")
    score = opportunity_score(rubric)
    voi_values = (investment_at_risk, p_failure, p_detect, test_cost)
    voi = None
    if any(v is not None for v in voi_values):
        if any(v is None for v in voi_values):
            raise ValueError("VOI requires investment_at_risk, p_failure, p_detect and test_cost")
        voi = value_of_information(*voi_values)
    oid = db.new_id("opp")
    with con:
        con.execute("insert into opportunities (id,objective_id,title,rubric_json,opportunity_score,voi_json,data_label,"
                    "created_at,project_id,signal_id,owner,decision_question,status) values (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (oid, sig["objective_id"], title, json.dumps(score, sort_keys=True), score["score"],
                     json.dumps(voi, sort_keys=True) if voi else None, sig["data_label"], db.now(),
                     sig["project_id"], signal_id, owner, decision_question, "prioritized"))
        db.link(con, "signal", signal_id, "supports", "opportunity", oid)
        db.event(con, owner, "opportunity", oid, "prioritized", score=score["score"], band=score["band"], voi=voi)
        con.execute("update signals set status = 'qualified' where id = ?", (signal_id,))
    return {"id": oid, "score": score, "voi": voi}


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
