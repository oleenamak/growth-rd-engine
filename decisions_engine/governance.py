"""Governance: deterministic policy, risk tiers, approval envelopes, budgets, and idempotent execution.

Authorization runs at EXECUTION time, not only when an action is proposed: an agent's recommendation
never authorizes anything. Risk tiers (docs/ARCHITECTURE.md):
four dimensions scored 0-2, tier 3 if reversibility or reach-into-life is 2, an envelope caps
exposure and money at 1 but never covers tier 3.
"""
from __future__ import annotations

import datetime as dt
import json
from typing import Any

from . import db
from .contracts import ActionRequest

POLICY_V1: dict[str, Any] = {
    "version": "policy-1",
    "autonomous_max_tier": 0,
    # Default risk per action type: reversibility, exposure, money, impact (0-2 each).
    "actions": {
        "propose_hypothesis": [0, 0, 0, 0],
        "record_learning": [0, 0, 0, 0],
        "update_belief": [0, 0, 0, 0],
        "stop_experiment": [0, 0, 0, 0],      # stopping is always allowed: it is the safe direction
        "launch_experiment": [1, 1, 0, 0],    # real users see a change, not in anyone's name
        "send_message": [1, 2, 0, 0],         # outbound message to customers
        "spend_budget": [1, 0, 2, 0],         # new spend
        "publish": [1, 2, 0, 1],
    },
    "prohibited": ["delete_data_without_backup", "use_personal_data", "contact_without_consent"],
}


def _tier(r, e, m, l, envelope=False):
    """Non-compensatory tiers: any 2 on reversibility or impact is tier 3; any other 2, or a sum of 4+, is tier 2."""
    if envelope and r < 2 and l < 2:
        e, m = min(e, 1), min(m, 1)
    s = r + e + m + l
    if r == 2 or l == 2:
        return 3
    if max(r, e, m, l) == 2 or s >= 4:
        return 2
    return 1 if s >= 2 else 0


def ensure_policy(con, policy: dict[str, Any] = POLICY_V1):
    if not db.one(con, "select id from policy_versions where version = ?", policy["version"]):
        con.execute("insert into policy_versions (version, rules_json, created_at) values (?,?,?)",
                    (policy["version"], json.dumps(policy, sort_keys=True), db.now()))
    return policy


def grant_envelope(con, scope: dict, budget_cap: float, days: int, approved_by: str, policy: dict[str, Any] = POLICY_V1) -> str:
    ensure_policy(con, policy)
    eid = db.new_id("env")
    expires = (db.utcnow() + dt.timedelta(days=days)).isoformat()
    con.execute("insert into envelopes (id, scope_json, budget_cap, expires_at, approved_by, policy_version, created_at) "
                "values (?,?,?,?,?,?,?)", (eid, json.dumps(scope, sort_keys=True), budget_cap, expires, approved_by,
                                           policy["version"], db.now()))
    db.event(con, approved_by, "envelope", eid, "granted", scope=scope, budget_cap=budget_cap, expires_at=expires)
    return eid


def revoke_envelope(con, envelope_id: str, by: str):
    con.execute("update envelopes set revoked_at = ? where id = ?", (db.now(), envelope_id))
    db.event(con, by, "envelope", envelope_id, "revoked")


def approve(con, action_key: str, by: str, note: str = ""):
    con.execute("insert into approvals (action_key, approved_by, note, created_at) values (?,?,?,?)",
                (action_key, by, note, db.now()))


def _spent(con, envelope_id):
    r = db.one(con, "select coalesce(sum(amount), 0) as s from spend_ledger where envelope_id = ?", envelope_id)
    return r["s"] if r else 0.0


def _covering_envelope(con, a: ActionRequest, now: str):
    for e in db.rows(con, "select * from envelopes where revoked_at is null and expires_at > ? order by created_at", now):
        scope = json.loads(e["scope_json"])
        if a.action_type not in scope.get("action_types", []):
            continue
        exps = scope.get("experiment_ids", "*")
        if exps != "*" and a.experiment_id not in exps:
            continue
        chans = scope.get("channels", "*")
        if chans != "*" and a.channel not in chans:
            continue
        return e
    return None


def authorize(con, action: ActionRequest | dict, action_key: str | None = None, policy: dict[str, Any] = POLICY_V1) -> dict:
    """Decide allow / hold / deny for one action, now. Pure policy + current envelopes and ledger."""
    a = action if isinstance(action, ActionRequest) else ActionRequest(**action)
    ensure_policy(con, policy)
    v = {"policy_version": policy["version"], "action_type": a.action_type, "reasons": [], "envelope_id": None}
    if a.action_type in policy["prohibited"]:
        return {**v, "decision": "deny", "tier": None, "reasons": ["prohibited by policy"]}
    if a.action_type not in policy["actions"]:
        return {**v, "decision": "hold", "tier": None, "reasons": ["unknown action type: held for a human"]}
    r, e, m, l = policy["actions"][a.action_type]
    if a.amount > 0:
        m = max(m, 2)  # any spend is money 2 unless an envelope with budget covers it
    env = _covering_envelope(con, a, db.now())
    tier_raw = _tier(r, e, m, l)
    tier = _tier(r, e, m, l, envelope=env is not None)
    v.update(tier=tier, tier_without_envelope=tier_raw)
    if a.amount > 0:
        if env is None:
            return {**v, "decision": "hold", "reasons": ["spend needs an approved envelope with budget"]}
        left = env["budget_cap"] - _spent(con, env["id"])
        if a.amount > left + 1e-9:
            return {**v, "decision": "deny", "envelope_id": env["id"],
                    "reasons": [f"over budget: {a.amount:.2f} requested, {left:.2f} left of {env['budget_cap']:.2f}"]}
    if tier <= policy["autonomous_max_tier"]:
        return {**v, "decision": "allow", "reasons": [f"tier {tier}: agents may act"]}
    if action_key and db.one(con, "select id from approvals where action_key = ?", action_key):
        return {**v, "decision": "allow", "reasons": ["explicit human approval on record"]}
    if env is not None and tier < 3:
        return {**v, "decision": "allow", "envelope_id": env["id"],
                "reasons": [f"inside envelope {env['id']} (expires {env['expires_at']})"]}
    return {**v, "decision": "hold", "reasons": [f"tier {tier}: needs a human approval or a covering envelope"]}


def execute(con, idempotency_key: str, action: ActionRequest | dict, fn=None, actor: str = "engine") -> dict:
    """Authorize now and run fn at most once per idempotency key.

    A retry of a completed action (done or failed) replays the first outcome: no duplicate side effects.
    A retry of a held or denied action is authorized again, so a human approval or a new envelope takes effect.
    """
    a = action if isinstance(action, ActionRequest) else ActionRequest(**action)
    prior = db.one(con, "select * from executions where idempotency_key = ?", idempotency_key)
    if prior and prior["status"] in ("done", "failed"):
        return {"status": prior["status"], "verdict": json.loads(prior["verdict_json"]), "replayed": True,
                "result": json.loads(prior["result_json"]) if prior["result_json"] else None}
    verdict = authorize(con, a, action_key=idempotency_key)
    status, result = {"allow": "done", "deny": "denied", "hold": "held"}[verdict["decision"]], None
    if verdict["decision"] == "allow" and fn is not None:
        try:
            result = fn()
        except Exception as exc:  # noqa: BLE001 - the failure is recorded, not swallowed
            status, result = "failed", {"error": str(exc)}
    with con:
        cur = con.execute(
            "insert into executions (idempotency_key, action_type, experiment_id, amount, payload_json, verdict_json, status,"
            " result_json, created_at) values (?,?,?,?,?,?,?,?,?) on conflict(idempotency_key) do update set"
            " verdict_json = excluded.verdict_json, status = excluded.status, result_json = excluded.result_json,"
            " created_at = excluded.created_at returning id",
            (idempotency_key, a.action_type, a.experiment_id, a.amount, json.dumps(a.payload, sort_keys=True),
             json.dumps(verdict, sort_keys=True), status, json.dumps(result, sort_keys=True) if result is not None else None,
             db.now()))
        exec_id = cur.fetchone()[0]
        if status == "done" and a.amount > 0 and verdict.get("envelope_id"):
            con.execute("insert into spend_ledger (envelope_id, execution_id, amount, created_at) values (?,?,?,?)",
                        (verdict["envelope_id"], exec_id, a.amount, db.now()))
        db.event(con, actor, "execution", idempotency_key, status, action_type=a.action_type, decision=verdict["decision"],
                 retry_of=prior["status"] if prior else None)
    return {"status": status, "verdict": verdict, "replayed": False, "result": result}
