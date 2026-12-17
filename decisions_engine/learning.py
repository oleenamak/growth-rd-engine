"""Learning records, the belief registry, and the adaptive loop (evidence -> belief -> next hypothesis).

Code decides whether a learning counts as validated; agents only write the words.
Belief confidence is a documented, subjective update rule, not a Bayesian posterior.
"""
from __future__ import annotations

from . import db, lifecycle
from .contracts import HypothesisProposal, LearningProposal

INFORMATIVE = {"positive", "negative", "neutral"}
# How far one validated learning moves a belief's confidence, by the strength of the claim it supports.
UPDATE_WEIGHT = {"causal": 0.5, "demand": 0.3, "directional": 0.0}


def record(con, eid: str, proposal: LearningProposal | dict, actor="agent") -> dict:
    p = proposal if isinstance(proposal, LearningProposal) else LearningProposal(**proposal)
    a = lifecycle.latest_analysis(con, eid)
    if a is None or not a.get("decision_grade"):
        raise ValueError(f"{eid}: no decision-grade analysis yet; a learning needs evidence first")
    cls = a.get("outcome_class")
    claim = a.get("claim_type", "causal")
    valid = cls != "invalid"
    validated = valid and cls in INFORMATIVE and claim in ("causal", "demand")
    kind = "evidence" if valid else "operational"
    lid = db.new_id("lrn")
    exp = db.one(con, "select data_label from experiments where id = ?", eid)
    with con:
        con.execute("insert into learnings (id, experiment_id, kind, claim_type, expected, actual, outcome_class, validity,"
                    " conclusion, applicability, remaining_uncertainty, next_action, validated, data_label, created_at)"
                    " values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (lid, eid, kind, claim, p.expected, p.actual, cls, "valid" if valid else "invalid", p.conclusion,
                     p.applicability, p.remaining_uncertainty, p.next_action, int(validated), exp["data_label"], db.now()))
        db.link(con, "experiment", eid, "produced", "learning", lid)
        db.event(con, actor, "learning", lid, "recorded", validated=validated, outcome_class=cls)
        if lifecycle.state(con, eid) == "evaluated":
            lifecycle.transition(con, eid, "closed", actor, learning=lid)
    return {"id": lid, "validated": validated, "kind": kind, "supports": p.supports_hypothesis}


def add_belief(con, claim: str, segment: str, confidence: float, label: str) -> str:
    bid = db.new_id("blf")
    with con:
        con.execute("insert into beliefs (id, claim, segment, confidence, data_label, created_at) values (?,?,?,?,?,?)",
                    (bid, claim, segment, confidence, label, db.now()))
        db.event(con, "human", "belief", bid, "created", confidence=confidence)
    return bid


def update_belief(con, belief_id: str, learning_id: str, supports: bool, actor="engine") -> dict:
    """Move confidence toward 1 (supports) or 0 (contradicts) by the claim's weight. Neutral results contradict
    'X lifts Y' claims: they rule out an effect big enough to matter."""
    lrn = db.one(con, "select * from learnings where id = ?", learning_id)
    if not lrn["validated"]:
        raise ValueError(f"{learning_id}: only validated learnings update beliefs")
    b = db.one(con, "select * from beliefs where id = ?", belief_id)
    w = UPDATE_WEIGHT[lrn["claim_type"]]
    before = b["confidence"]
    after = before + (1 - before) * w if supports else before * (1 - w)
    reason = (f"{lrn['outcome_class']} {lrn['claim_type']} evidence {'supports' if supports else 'contradicts'} the claim;"
              f" weight {w}")
    with con:
        con.execute("update beliefs set confidence = ?, last_validated_at = ? where id = ?", (after, db.now(), belief_id))
        con.execute("insert into belief_updates (belief_id, learning_id, before, after, reason, created_at) values (?,?,?,?,?,?)",
                    (belief_id, learning_id, before, after, reason, db.now()))
        db.link(con, "learning", learning_id, "updates", "belief", belief_id)
        db.event(con, actor, "belief", belief_id, "updated", before=before, after=after, learning=learning_id)
    return {"before": before, "after": after, "reason": reason}


def next_hypothesis(con, learning_id: str, proposal: HypothesisProposal | dict, created_by="agent") -> str:
    """The adaptive step: a validated learning seeds the next hypothesis, linked for provenance."""
    p = proposal if isinstance(proposal, HypothesisProposal) else HypothesisProposal(**proposal)
    p.parent_learning_id = learning_id
    lrn = db.one(con, "select data_label from learnings where id = ?", learning_id)
    return lifecycle.propose_hypothesis(con, p, created_by, lrn["data_label"])


def provenance(con, entity_type: str, entity_id: str, depth: int = 12) -> list[dict]:
    """Walk evidence links backwards from any record: next hypothesis <- learning <- experiment <- hypothesis <- ..."""
    trail, cur = [], (entity_type, entity_id)
    for _ in range(depth):
        r = db.one(con, "select * from evidence_links where to_type = ? and to_id = ? order by id limit 1", *cur)
        if not r:
            break
        trail.append(r)
        cur = (r["from_type"], r["from_id"])
    return list(reversed(trail))
