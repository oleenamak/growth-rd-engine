"""Experiment lifecycle: an enforced state machine from proposal to closed learning.

proposed -> validated -> authorized -> running -> completed | stopped -> evaluated -> closed
any non-terminal state -> blocked (waiting on a human or a fix) or failed.

Agents propose (hypotheses, designs, learnings). Code validates the design, authorizes the launch at
execution time, locks the preregistration, computes the analysis, and moves the state.
"""
from __future__ import annotations

import hashlib
import json

from . import db, governance, stats, work
from .contracts import ArmResult, HypothesisProposal, Plan, ResearchDesign

TRANSITIONS = {
    "proposed": {"validated", "blocked", "failed"},
    "validated": {"authorized", "blocked", "failed"},
    "authorized": {"running", "blocked", "failed"},
    "running": {"completed", "stopped", "failed"},
    "completed": {"evaluated", "failed"},
    "stopped": {"evaluated", "failed"},
    "evaluated": {"closed"},
    "blocked": {"proposed", "validated", "failed"},
    "failed": set(),
    "closed": set(),
}


class TransitionError(ValueError):
    pass


class LockedPlanError(ValueError):
    pass


def _record_run(con, run, purpose, label):
    if run is None:
        return None
    rid = db.new_id("run")
    con.execute("insert into agent_runs (id, agent, model, prompt_version, purpose, input_tokens, output_tokens, cost_usd,"
                " cost_is_estimate, status, started_at, finished_at, data_label) values (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (rid, run.agent, run.model, run.prompt_version, purpose, run.input_tokens, run.output_tokens, run.cost_usd,
                 int(run.cost_is_estimate), "ok", db.now(), db.now(), label))
    return rid


def propose_hypothesis(con, proposal: HypothesisProposal | dict, created_by: str, label: str) -> str:
    p = proposal if isinstance(proposal, HypothesisProposal) else HypothesisProposal(**proposal)
    hid = db.new_id("hyp")
    with con:
        run_id = _record_run(con, p.run, "propose_hypothesis", label)
        con.execute("insert into hypotheses (id, opportunity_id, parent_learning_id, statement, mechanism, primary_metric,"
                    " created_by, agent_run_id, data_label, created_at) values (?,?,?,?,?,?,?,?,?,?)",
                    (hid, p.opportunity_id, p.parent_learning_id, p.statement, p.mechanism, p.primary_metric, created_by,
                     run_id, label, db.now()))
        if p.parent_learning_id:
            db.link(con, "learning", p.parent_learning_id, "informs", "hypothesis", hid)
        if p.opportunity_id:
            db.link(con, "opportunity", p.opportunity_id, "motivates", "hypothesis", hid)
        db.event(con, created_by, "hypothesis", hid, "proposed")
    return hid


def create_experiment(con, hypothesis_id: str, title: str, plan: Plan | ResearchDesign | dict, label: str, actor: str = "agent",
                      project_id: str | None = None, campaign_id: str | None = None,
                      owner: str | None = None) -> str:
    raw = plan.model_dump() if isinstance(plan, (Plan, ResearchDesign)) else plan
    if isinstance(plan, (Plan, ResearchDesign)):
        p = plan
    elif raw.get("evidence_mode") == "optimization" or "baseline" in raw:
        p = Plan(**raw)
    else:
        p = ResearchDesign(**raw)
    project_id = work.ensure_campaign_project(con, project_id, campaign_id)
    if label == "real" and (not project_id or not owner):
        raise ValueError("real experiments require project_id and owner")
    eid = db.new_id("exp")
    with con:
        con.execute("insert into experiments (id, hypothesis_id, title, evidence_mode, state, data_label, created_at, updated_at,"
                    " project_id,campaign_id,owner) values (?,?,?,?,?,?,?,?,?,?,?)",
                    (eid, hypothesis_id, title, p.evidence_mode, "proposed", label, db.now(), db.now(),
                     project_id, campaign_id, owner))
        con.execute("insert into preregistrations (experiment_id, plan_json) values (?,?)", (eid, p.model_dump_json()))
        db.link(con, "hypothesis", hypothesis_id, "tested_by", "experiment", eid)
        db.event(con, actor, "experiment", eid, "created", to_state="proposed")
    return eid


def state(con, eid) -> str:
    r = db.one(con, "select state from experiments where id = ?", eid)
    if not r:
        raise KeyError(eid)
    return r["state"]


def transition(con, eid, to, actor, **detail):
    frm = state(con, eid)
    if to not in TRANSITIONS[frm]:
        raise TransitionError(f"{eid}: {frm} -> {to} is not allowed")
    con.execute("update experiments set state = ?, updated_at = ? where id = ?", (to, db.now(), eid))
    db.event(con, actor, "experiment", eid, "transition", from_state=frm, to_state=to, **detail)


def plan_of(con, eid) -> dict:
    r = db.one(con, "select * from preregistrations where experiment_id = ?", eid)
    p = json.loads(r["plan_json"])
    p["_hash"], p["_locked_at"] = r["plan_hash"], r["locked_at"]
    if r["feasibility_json"]:
        p["_feasibility"] = json.loads(r["feasibility_json"])
    return p


def update_plan(con, eid, changes: dict, actor="agent"):
    r = db.one(con, "select plan_json, locked_at from preregistrations where experiment_id = ?", eid)
    if r["locked_at"]:
        raise LockedPlanError(f"{eid}: the preregistration was locked at {r['locked_at']}; changes need a new experiment")
    p = Plan(**{**json.loads(r["plan_json"]), **changes})
    with con:
        con.execute("update preregistrations set plan_json = ?, feasibility_json = null where experiment_id = ?",
                    (p.model_dump_json(), eid))
        db.event(con, actor, "experiment", eid, "plan_updated", fields=sorted(changes))


def validate_design(con, eid, actor="engine") -> dict:
    """Feasibility gate. An underpowered or too-slow design is blocked with a recommended alternative."""
    plan = plan_of(con, eid)
    if plan.get("evidence_mode") in ("discovery", "validation") and "baseline" not in plan:
        d = ResearchDesign(**{k: v for k, v in plan.items() if not k.startswith("_")})
        if d.evidence_mode == "validation":
            estimated_days = d.target_sample / d.daily_eligible
            feasible = estimated_days <= d.max_duration_days
            reasons = [] if feasible else [
                f"estimated enrollment is {estimated_days:.1f} days, beyond the {d.max_duration_days}-day limit"
            ]
        else:
            estimated_days, feasible, reasons = None, True, []
        f = {"feasible": feasible, "mode": d.evidence_mode, "method": d.method,
             "estimated_enrollment_days": estimated_days,
             "statistical_power": "not applicable" if d.evidence_mode == "discovery" else "demand threshold",
             "reasons": reasons,
             "recommendation": "Design completeness passed; discovery evidence remains directional." if feasible else
                              "Change the audience, method, target sample or timebox before launch."}
    else:
        f = stats.feasibility(plan)
    with con:
        con.execute("update preregistrations set feasibility_json = ? where experiment_id = ?", (json.dumps(f), eid))
        if f["feasible"]:
            transition(con, eid, "validated", actor)
        else:
            transition(con, eid, "blocked", actor, reasons=f.get("reasons") or [f.get("reason")],
                       recommendation=f.get("recommendation") or f.get("reason"))
    return f


def _lock(con, eid):
    r = db.one(con, "select plan_json from preregistrations where experiment_id = ?", eid)
    h = hashlib.sha256(json.dumps(json.loads(r["plan_json"]), sort_keys=True).encode()).hexdigest()
    con.execute("update preregistrations set plan_hash = ?, locked_at = ? where experiment_id = ?", (h, db.now(), eid))
    return h


def launch(con, eid, idempotency_key: str, channel: str | None = None, budget: float = 0.0, actor="engine") -> dict:
    """Authorize at execution time, lock the plan, and start. A hold blocks the experiment until a human acts."""
    if state(con, eid) not in ("validated", "authorized", "running"):
        raise TransitionError(f"{eid}: only a validated design can launch (state: {state(con, eid)})")

    def go():
        h = _lock(con, eid)
        transition(con, eid, "authorized", actor, plan_hash=h)
        transition(con, eid, "running", actor)
        return {"plan_hash": h}

    out = governance.execute(con, idempotency_key, {"action_type": "launch_experiment", "experiment_id": eid,
                                                     "channel": channel, "amount": budget}, fn=go, actor=actor)
    if out["status"] in ("held", "denied") and not out["replayed"] and state(con, eid) == "validated":
        with con:
            transition(con, eid, "blocked", actor, reasons=out["verdict"]["reasons"])
    return out


def unblock(con, eid, actor):
    """After a human grants an approval or envelope, a blocked design returns to validated."""
    with con:
        transition(con, eid, "validated", actor)


def record_results(con, eid, arms: list[ArmResult | dict], source: str):
    st = state(con, eid)
    if st not in ("running", "completed", "stopped"):
        raise TransitionError(f"{eid}: results only come from a launched experiment (state: {st})")
    with con:
        for a in arms:
            a = a if isinstance(a, ArmResult) else ArmResult(**a)
            con.execute("insert into results (experiment_id, arm, assigned, exposed, conversions, source, recorded_at)"
                        " values (?,?,?,?,?,?,?) on conflict(experiment_id, arm) do update set assigned = excluded.assigned,"
                        " exposed = excluded.exposed, conversions = excluded.conversions, recorded_at = excluded.recorded_at",
                        (eid, a.arm, a.assigned, a.exposed, a.conversions, source, db.now()))
        db.event(con, "engine", "experiment", eid, "results_recorded", source=source)


def record_observation(con, eid: str, method: str, summary: str, source: str,
                       sample_size: int | None = None, positive_count: int | None = None,
                       detail: dict | None = None):
    """Record qualitative discovery or validation evidence without coercing it into A/B results."""
    st = state(con, eid)
    if st not in ("running", "completed", "stopped"):
        raise TransitionError(f"{eid}: observations only come from a launched experiment (state: {st})")
    if sample_size is not None and sample_size < 0:
        raise ValueError("sample_size must be non-negative")
    if positive_count is not None and (sample_size is None or positive_count < 0 or positive_count > sample_size):
        raise ValueError("positive_count must be between 0 and sample_size")
    oid = db.new_id("obs")
    with con:
        con.execute("insert into experiment_observations (id,experiment_id,source,method,summary,sample_size,"
                    "positive_count,detail_json,created_at) values (?,?,?,?,?,?,?,?,?)",
                    (oid, eid, source, method, summary, sample_size, positive_count,
                     json.dumps(detail or {}, sort_keys=True), db.now()))
        db.event(con, "engine", "experiment", eid, "observation_recorded", observation_id=oid,
                 method=method, sample_size=sample_size)
    return oid


def _arms(con, eid):
    r = {x["arm"]: x for x in db.rows(con, "select * from results where experiment_id = ?", eid)}
    if not r:
        raise ValueError(f"{eid}: no results recorded")
    return r


def check_guardrails(con, eid, guardrails: list[dict], idempotency_key: str, actor="engine") -> dict:
    """Read guardrails while running. A breach stops the experiment (rollback to control): stopping is always allowed."""
    plan = plan_of(con, eid)
    r = _arms(con, eid)
    a = stats.analyze({**plan, "sample_size_per_arm": 1}, stats.Arm(r["control"]["assigned"], r["control"]["conversions"]),
                      stats.Arm(r["treatment"]["assigned"], r["treatment"]["conversions"]), guardrails)
    breached = [g for g in a.get("guardrails", []) if g["breached"]]
    if breached and state(con, eid) == "running":
        def stop():
            transition(con, eid, "stopped", actor, reason="guardrail breach", breached=breached)
            return {"rolled_back_to": "control", "breached": breached}
        return governance.execute(con, idempotency_key, {"action_type": "stop_experiment", "experiment_id": eid}, fn=stop)
    return {"status": "ok", "breached": []}


def complete(con, eid, actor="engine"):
    with con:
        transition(con, eid, "completed", actor)


def evaluate(con, eid, guardrails: list[dict] | None = None, actor="engine") -> dict:
    """Compute the analysis against the locked plan. Interim looks are stored but don't move the state."""
    plan = plan_of(con, eid)
    if not plan.get("_hash"):
        raise LockedPlanError(f"{eid}: no locked preregistration; results can't be evaluated")
    st = state(con, eid)
    if plan["evidence_mode"] == "discovery" and "baseline" not in plan:
        observations = db.rows(con, "select * from experiment_observations where experiment_id = ? order by created_at", eid)
        if not observations:
            raise ValueError(f"{eid}: record at least one observation before evaluation")
        a = {"stats_version": stats.STATS_VERSION, "outcome_class": "inconclusive", "decision_grade": True,
             "claim_type": "directional", "reason": "discovery evidence is directional; no statistical claim",
             "method": plan["method"], "observations": len(observations),
             "sample_size": sum(o["sample_size"] or 0 for o in observations),
             "synthesis": "\\n\\n".join(o["summary"] for o in observations)}
    elif plan["evidence_mode"] == "validation" and "baseline" not in plan:
        observations = db.rows(con, "select * from experiment_observations where experiment_id = ? order by created_at", eid)
        if not observations:
            raise ValueError(f"{eid}: record at least one demand observation before evaluation")
        n = sum(o["sample_size"] or 0 for o in observations)
        k = sum(o["positive_count"] or 0 for o in observations)
        validation_plan = {"alpha": 0.05, "success_threshold": plan["success_threshold"],
                           "sample_size_per_arm": plan["target_sample"]}
        a = stats.analyze_validation(validation_plan, k, n)
        a.update(method=plan["method"], observations=len(observations),
                 synthesis="\\n\\n".join(o["summary"] for o in observations))
    else:
        r = _arms(con, eid)
        if plan["evidence_mode"] == "validation":
            t = r.get("treatment") or r.get("control")
            a = stats.analyze_validation(plan, t["conversions"], t["exposed"] if t["exposed"] is not None else t["assigned"])
        elif plan["evidence_mode"] == "optimization":
            a = stats.analyze(plan, stats.Arm(r["control"]["assigned"], r["control"]["conversions"], r["control"]["exposed"]),
                              stats.Arm(r["treatment"]["assigned"], r["treatment"]["conversions"], r["treatment"]["exposed"]),
                              guardrails)
            a["claim_type"] = "causal"
        else:
            a = {"stats_version": stats.STATS_VERSION, "outcome_class": "inconclusive", "decision_grade": True,
                 "claim_type": "directional", "reason": "discovery evidence is directional; no statistical claim"}
    if st == "stopped" and a.get("outcome_class") is None:
        a.update(outcome_class="inconclusive", decision_grade=True,
                 reason="stopped early by a guardrail; the effect is unread, the harm is the finding")
    with con:
        con.execute("insert into analyses (experiment_id, analysis_json, outcome_class, decision_grade, stats_version,"
                    " created_at)"
                    " values (?,?,?,?,?,?)", (eid, json.dumps(a, default=float), a.get("outcome_class"),
                                              int(a["decision_grade"]), a["stats_version"], db.now()))
        if a["decision_grade"] and st in ("completed", "stopped"):
            transition(con, eid, "evaluated", actor, outcome_class=a["outcome_class"])
    return a


def latest_analysis(con, eid) -> dict | None:
    r = db.one(con, "select analysis_json from analyses where experiment_id = ? order by id desc limit 1", eid)
    return json.loads(r["analysis_json"]) if r else None
