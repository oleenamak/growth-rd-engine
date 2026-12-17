"""`make demo`: one reproducible end-to-end run of the experimentation loop on a fictional product.

Labels: narrative records (objective, opportunities, decisions, agent runs) are 'demo'; experiment outcome
data comes from a seeded simulator with a known true effect and is labeled 'simulated'. Nothing here is a
real business result.

Product: "Ledgerly", a fictional B2B invoicing app. Objective: activated workspaces per week
(activation = a new workspace sends its first invoice within 7 days).
"""
from __future__ import annotations

import datetime as dt
import json

import numpy as np

from . import db, evals, governance, intelligence, learning, lifecycle, sim

SEED = 2026
DAYS = 56  # the demo replays an 8-week timeline ending today; timestamps are demo time, labeled as such
RUN = {"agent": "research-agent", "model": "claude-opus-5-5", "prompt_version": "hypothesis-v1",
       "input_tokens": 4200, "output_tokens": 650, "cost_usd": 0.12, "cost_is_estimate": True}


def plan(**kw):
    base = {"objective": "Activated workspaces per week", "evidence_mode": "optimization", "population": "new workspaces",
            "assignment_unit": "workspace", "primary_metric": "activated within 7 days", "baseline": 0.20, "mde": 0.02,
            "alpha": 0.05, "power": 0.8, "sample_size_per_arm": 6510, "daily_eligible": 1000, "maturation_days": 7,
            "max_duration_days": 28, "decision_rule": "Ship if positive and at least +2 pp; otherwise keep control.",
            "guardrails": [{"metric": "support tickets per workspace", "max_increase": 0.01}]}
    base.update(kw)
    return base


def simulate(rng, n1, p1, n2, p2):
    return [{"arm": "control", "assigned": n1, "conversions": int(rng.binomial(n1, p1))},
            {"arm": "treatment", "assigned": n2, "conversions": int(rng.binomial(n2, p2))}]


def say(log, msg):
    log.append(msg)


START = None


def at(day: float):
    """Set the engine clock to `day` days into the demo timeline."""
    db.set_clock(START + dt.timedelta(days=day))


def decide(con, subject, kind, rec, alts, exp, scores, ready, decided, decision, by="growth lead"):
    """A material decision: recommended on day `ready`, quality scored before the outcome, resolved on day `decided`."""
    at(ready)
    did = intelligence.record_decision(con, subject, kind, rec, alts, "demo", exp)
    intelligence.score_decision_quality(con, did, scores, "reviewer")
    at(decided)
    intelligence.resolve_decision(con, did, decision, by)
    return did


Q_GOOD = dict(framing=4, alternatives=3, information=4, tradeoffs=3, reasoning=4, commitment=4,
              rationale="metric, threshold and kill rule stated before launch")


def run(path="var/demo.db", quiet=False) -> dict:
    import os
    if path != ":memory:" and os.path.exists(path):
        os.remove(path)
    global START
    START = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=DAYS)).replace(hour=15, minute=0, second=0, microsecond=0)
    at(0)
    con = db.connect(path)
    rng = np.random.default_rng(SEED)
    log: list[str] = []
    governance.ensure_policy(con)

    # ---- 1. Objective, signals, opportunities (scored), hypotheses
    with con:
        con.execute("insert into objectives (id, title, north_star_metric, data_label, created_at) values (?,?,?,?,?)",
                    ("obj_activation", "Grow activated workspaces", "activated workspaces per week", "demo", db.now()))
        for sid, title, src, s in [
            ("sig_dropoff", "62% of new workspaces never create a client record", "product analytics (fictional)", 0.8),
            ("sig_tickets", "Top support theme: 'how do I send my first invoice'", "support tags (fictional)", 0.6),
            ("sig_pricing", "Pricing page visitors rarely reach checkout", "web analytics (fictional)", 0.5)]:
            con.execute("insert into signals (id, objective_id, title, source, strength, observed_at, data_label)"
                        " values (?,?,?,?,?,?,?)", (sid, "obj_activation", title, src, s, db.now(), "demo"))
    opps = {}
    for oid, title, rub in [
        ("opp_setup", "Guided setup for new workspaces", dict(strategic_alignment=5, commercial_upside=4, evidence=4,
                                                               learning_value=4, speed_to_signal=4, resource_efficiency=3)),
        ("opp_annual", "Annual-plan nudge on pricing", dict(strategic_alignment=3, commercial_upside=4, evidence=2,
                                                             learning_value=3, speed_to_signal=2, resource_efficiency=4)),
        ("opp_copy", "Onboarding copy polish", dict(strategic_alignment=2, commercial_upside=2, evidence=1,
                                                     learning_value=2, speed_to_signal=5, resource_efficiency=5))]:
        s = intelligence.opportunity_score(rub)
        voi = intelligence.value_of_information(investment_at_risk=40000, p_failure=0.5, p_detect=0.8, test_cost=3000)
        with con:
            con.execute("insert into opportunities (id, objective_id, title, rubric_json, opportunity_score, voi_json,"
                        " data_label, created_at) values (?,?,?,?,?,?,?,?)",
                        (oid, "obj_activation", title, json.dumps(s), s["score"], json.dumps(voi), "demo", db.now()))
            db.link(con, "objective", "obj_activation", "has_opportunity", "opportunity", oid)
        opps[oid] = s
        say(log, f"opportunity  {title}: {s['score']} ({s['band']})")

    belief_setup = learning.add_belief(con, "Guided setup lifts 7-day activation for new workspaces", "new workspaces", 0.5,
                                       "demo")
    belief_copy = learning.add_belief(con, "Onboarding copy changes move activation", "new workspaces", 0.5, "demo")

    # ---- 2. Governance: the launch envelope a human grants once
    env = governance.grant_envelope(con, {"action_types": ["launch_experiment", "stop_experiment"], "experiment_ids": "*",
                                          "channels": ["in_app"]}, budget_cap=0, days=30, approved_by="growth lead")
    say(log, f"envelope     in-app experiments approved by the growth lead ({env})")

    # ---- 3. E1: the main loop, positive result -> learning -> belief -> next hypothesis
    at(1)
    h1 = lifecycle.propose_hypothesis(con, {"statement": "A 3-step setup checklist raises 7-day activation by at least 2 pp",
                                            "mechanism": "it removes the blank-page problem before the first invoice",
                                            "primary_metric": "activated within 7 days", "opportunity_id": "opp_setup",
                                            "run": RUN}, "research-agent", "demo")
    e1 = lifecycle.create_experiment(con, h1, "Setup checklist", plan(hypothesis="checklist lifts activation",
                                     mechanism="removes the blank page", control="empty dashboard",
                                     treatment="3-step checklist"), "simulated")
    at(2)
    d1 = intelligence.record_decision(con, "Run the setup checklist test?", "launch", "Run it: 6,510 per arm, 21 days",
                                      ["run as A/B", "ship without a test", "do nothing"], "demo", e1)
    intelligence.score_decision_quality(con, d1, dict(framing=5, alternatives=3, information=4, tradeoffs=3, reasoning=4,
                                                      commitment=5, rationale="clear metric, MDE and kill rule"), "reviewer")
    con.execute("insert into forecasts (subject_type, subject_id, forecaster, event, probability, created_at, data_label)"
                " values (?,?,?,?,?,?,?)", ("experiment", e1, "research-agent", "outcome is positive", 0.65, db.now(), "demo"))
    f = lifecycle.validate_design(con, e1)
    at(3)
    intelligence.resolve_decision(con, d1, "run", "growth lead")
    say(log, f"E1 design    feasible={f['feasible']}, needs {f['required']['n_control']}/arm, {f['days_needed']} days")
    out = lifecycle.launch(con, e1, "launch:" + e1, channel="in_app")
    say(log, f"E1 launch    {out['status']} ({out['verdict']['reasons'][0]})")
    again = lifecycle.launch(con, e1, "launch:" + e1, channel="in_app")
    say(log, f"E1 retry     replayed={again['replayed']}, state still {lifecycle.state(con, e1)} (no duplicate launch)")
    at(24)
    lifecycle.record_results(con, e1, simulate(rng, 6510, 0.20, 6510, 0.228), "simulator seed 2026, true lift +2.8 pp")
    lifecycle.complete(con, e1)
    a1 = lifecycle.evaluate(con, e1, guardrails=[{"metric": "support tickets per workspace", "control": (390, 6510),
                                                  "treatment": (402, 6510), "max_increase": 0.01}])
    say(log, f"E1 result    {a1['outcome_class']}: {a1['difference']['estimate']:+.2%} "
             f"[{a1['difference']['ci'][0]:+.2%}, {a1['difference']['ci'][1]:+.2%}], p = {a1['test']['p_value']:.2g}")
    l1 = learning.record(con, e1, {"expected": "+2 pp or more", "actual": f"{a1['difference']['estimate']:+.1%}",
                                   "conclusion": "Guided setup raises 7-day activation for new workspaces",
                                   "applicability": "self-serve new workspaces; not tested on invited teammates",
                                   "remaining_uncertainty": "long-term retention effect unknown",
                                   "next_action": "Ship to 100% and test the checklist for invited teammates",
                                   "supports_hypothesis": True})
    u1 = learning.update_belief(con, belief_setup, l1["id"], supports=True)
    say(log, f"E1 learning  validated={l1['validated']}; belief 'guided setup lifts activation' {u1['before']:.2f} -> "
             f"{u1['after']:.2f}")
    con.execute("update forecasts set resolved_at = ?, outcome = ? where subject_id = ?",
                (db.now(), int(a1["outcome_class"] == "positive"), e1))
    con.commit()
    decide(con, "Ship the setup checklist?", "ship", "Ship to 100%", ["ship", "keep control", "iterate"], e1,
           dict(framing=4, alternatives=3, information=5, tradeoffs=4, reasoning=4, commitment=5,
                rationale="preregistered rule met, guardrail held"), 24, 25, "ship")
    at(26)
    h_next = learning.next_hypothesis(con, l1["id"], {"statement": "The setup checklist also raises activation for invited "
                                                                   "teammates by at least 2 pp",
                                                      "mechanism": "invited users face the same blank page",
                                                      "primary_metric": "invited teammate activation", "run": RUN},
                                      "research-agent")
    e5 = lifecycle.create_experiment(con, h_next, "Checklist for invited teammates",
                                     plan(hypothesis="checklist lifts invited activation", mechanism="same blank page",
                                          control="no checklist", treatment="checklist", population="invited teammates",
                                          daily_eligible=700), "simulated")
    say(log, f"adaptive     learning {l1['id']} -> next hypothesis {h_next} -> experiment {e5} (proposed)")

    # ---- 4. E2: underpowered design is rejected, then re-scoped as a validation test
    at(5)
    h2 = lifecycle.propose_hypothesis(con, {"statement": "An annual-plan nudge raises annual checkouts by at least 2 pp",
                                            "mechanism": "price anchoring on the pricing page",
                                            "primary_metric": "annual checkout",
                                            "opportunity_id": "opp_annual", "run": RUN}, "research-agent", "demo")
    e2 = lifecycle.create_experiment(con, h2, "Annual-plan nudge (A/B)", plan(
        hypothesis="nudge raises annual checkout", mechanism="anchoring", control="current page", treatment="nudge",
        population="pricing page visitors", baseline=0.06, sample_size_per_arm=800, daily_eligible=60, maturation_days=0),
        "simulated")
    f2 = lifecycle.validate_design(con, e2)
    say(log, f"E2 design    rejected: {f2['reasons'][0]}")
    at(6)
    e2b = lifecycle.create_experiment(con, h2, "Annual-quote demand test (validation)", plan(
        evidence_mode="validation", hypothesis="enough visitors want an annual quote", mechanism="stated intent by click",
        control="n/a", treatment="'Request annual quote' button", population="pricing page visitors", baseline=0.06,
        mde=0.06, success_threshold=0.05, sample_size_per_arm=400, daily_eligible=60, maturation_days=0,
        decision_rule="Build annual plans if the 95% interval clears 5% of visitors.", guardrails=[]), "simulated")
    lifecycle.validate_design(con, e2b)
    decide(con, "Run a demand test before building annual plans?", "launch", "Yes: 400 visitors, 7 days",
           ["demand test", "build annual plans now", "drop it"], e2b, Q_GOOD, 6, 7, "run")
    lifecycle.launch(con, e2b, "launch:" + e2b, channel="in_app")
    at(14)
    lifecycle.record_results(con, e2b, [{"arm": "treatment", "assigned": 400, "conversions": int(rng.binomial(400, 0.09))}],
                             "simulator, true rate 9%")
    lifecycle.complete(con, e2b)
    a2 = lifecycle.evaluate(con, e2b)
    say(log, f"E2b result   {a2['outcome_class']} demand: {a2['rate']:.1%} [{a2['ci'][0]:.1%}, {a2['ci'][1]:.1%}] vs bar 5%")
    learning.record(con, e2b, {"expected": "at least 5% request a quote", "actual": f"{a2['rate']:.1%}",
                               "conclusion": "Demand for annual billing clears the bar among pricing visitors",
                               "applicability": "pricing-page visitors only; stated intent, not purchase",
                               "remaining_uncertainty": "conversion from request to paid annual plan",
                               "next_action": "Build a manual annual-quote flow before engineering annual plans"})
    decide(con, "Build annual plans?", "build", "Start with a manual quote flow", ["manual flow", "full build", "stop"], e2b,
           Q_GOOD, 14, 16, "manual flow first")

    # ---- 5. E3: a broken split is flagged invalid -> operational learning
    at(8)
    h3 = lifecycle.propose_hypothesis(con, {"statement": "A shorter welcome email raises day-1 activation by 2 pp",
                                            "mechanism": "less to read before the first action", "primary_metric":
                                            "day-1 activation", "run": RUN}, "research-agent", "demo")
    e3 = lifecycle.create_experiment(con, h3, "Short welcome email", plan(hypothesis="short email", mechanism="less to read",
                                     control="current email", treatment="short email"), "simulated")
    lifecycle.validate_design(con, e3)
    decide(con, "Run the short welcome email test?", "launch", "Run it", ["run", "skip"], e3, Q_GOOD, 8, 9, "run")
    lifecycle.launch(con, e3, "launch:" + e3, channel="in_app")
    at(30)
    lifecycle.record_results(con, e3, simulate(rng, 6510, 0.20, 5860, 0.21), "simulator: logging bug dropped 10% of treatment")
    lifecycle.complete(con, e3)
    a3 = lifecycle.evaluate(con, e3)
    say(log, f"E3 result    {a3['outcome_class']}: {[c['detail'] for c in a3['validity'] if not c['ok']][0]}")
    learning.record(con, e3, {"expected": "a readable A/B", "actual": "sample ratio mismatch",
                              "conclusion": "Treatment assignments were lost in logging; the effect can't be read",
                              "applicability": "every email experiment using the same logger",
                              "remaining_uncertainty": "the email's real effect", "next_action":
                              "Fix assignment logging, add an SRM alert, rerun"})
    decide(con, "Rerun the welcome email test after the logging fix?", "rerun", "Yes, after the SRM alert ships",
           ["rerun", "abandon"], e3, Q_GOOD, 30, 31, "rerun")

    # ---- 6. E4: neutral (precise null) -> belief down
    at(12)
    h4 = lifecycle.propose_hypothesis(con, {"statement": "Friendlier tooltip copy raises activation by at least 2 pp",
                                            "mechanism": "warmer tone lowers hesitation",
                                            "primary_metric": "activated within 7 days",
                                            "opportunity_id": "opp_copy", "run": RUN}, "research-agent", "demo")
    e4 = lifecycle.create_experiment(con, h4, "Tooltip copy", plan(hypothesis="copy", mechanism="tone", control="current copy",
                                     treatment="friendly copy", sample_size_per_arm=40000, daily_eligible=4000,
                                     equivalence_margin=0.01), "simulated")
    lifecycle.validate_design(con, e4)
    decide(con, "Run the tooltip copy test?", "launch", "Run it at 40,000 per arm to rule out small effects",
           ["run", "ship copy untested"], e4, Q_GOOD, 12, 13, "run")
    lifecycle.launch(con, e4, "launch:" + e4, channel="in_app")
    at(40)
    lifecycle.record_results(con, e4, simulate(rng, 40000, 0.20, 40000, 0.20), "simulator, true lift 0")
    lifecycle.complete(con, e4)
    a4 = lifecycle.evaluate(con, e4)
    say(log, f"E4 result    {a4['outcome_class']}: {a4['difference']['estimate']:+.2%}, 90% CI "
             f"[{a4['equivalence']['ci_90'][0]:+.2%}, {a4['equivalence']['ci_90'][1]:+.2%}] inside +/-1 pp")
    l4 = learning.record(con, e4, {"expected": "+2 pp", "actual": "no effect, ruled out anything beyond 1 pp",
                                   "conclusion": "Tooltip tone does not move activation", "applicability": "in-app copy",
                                   "remaining_uncertainty": "larger copy rewrites untested",
                                   "next_action": "Stop copy polish; move effort to guided setup", "supports_hypothesis": False})
    u4 = learning.update_belief(con, belief_copy, l4["id"], supports=False)
    decide(con, "Keep investing in onboarding copy?", "kill", "Stop; move effort to guided setup",
           ["stop", "continue"], e4, Q_GOOD, 40, 41, "stop")
    say(log, f"E4 learning  belief 'copy changes move activation' {u4['before']:.2f} -> {u4['after']:.2f}")

    # ---- 7. E6: discovery interviews -> directional only
    at(27)
    h6 = lifecycle.propose_hypothesis(con, {"statement": "Payment reminders are the next activation lever",
                                            "mechanism": "users stall waiting on the first payment", "primary_metric":
                                            "interview mentions", "run": RUN}, "research-agent", "demo")
    e6 = lifecycle.create_experiment(con, h6, "8 customer interviews", plan(
        evidence_mode="discovery", hypothesis="reminders matter", mechanism="stall on payment", control="n/a",
        treatment="interviews", sample_size_per_arm=8, daily_eligible=2, maturation_days=0, guardrails=[]), "simulated")
    lifecycle.validate_design(con, e6)
    lifecycle.launch(con, e6, "launch:" + e6, channel="in_app")
    at(34)
    lifecycle.record_results(con, e6, [{"arm": "treatment", "assigned": 8, "conversions": 6}], "6 of 8 mentioned reminders")
    lifecycle.complete(con, e6)
    lifecycle.evaluate(con, e6)
    learning.record(con, e6, {"expected": "reminders come up", "actual": "6 of 8 interviews",
                              "conclusion": "Reminders are a strong candidate for the next test",
                              "applicability": "small, non-random sample", "remaining_uncertainty": "everything causal",
                              "next_action": "Design an A/B on automatic payment reminders"})
    say(log, "E6 result    discovery: directional only, not counted as validated learning")

    # ---- 8. E7: guardrail breach stops a running test (rollback to control)
    at(42)
    h7 = lifecycle.propose_hypothesis(con, {"statement": "An urgent trial-expiry email raises upgrades by 2 pp",
                                            "mechanism": "loss aversion", "primary_metric": "upgrade", "run": RUN},
                                      "research-agent", "demo")
    e7 = lifecycle.create_experiment(con, h7, "Urgent trial-expiry email", plan(
        hypothesis="urgency", mechanism="loss aversion", control="current email", treatment="urgent email",
        population="trials ending", guardrails=[{"metric": "unsubscribe", "max_increase": 0.005}]), "simulated")
    lifecycle.validate_design(con, e7)
    decide(con, "Run the urgent trial-expiry email?", "launch", "Run with an unsubscribe guardrail",
           ["run", "skip"], e7, Q_GOOD, 42, 43, "run")
    lifecycle.launch(con, e7, "launch:" + e7, channel="in_app")
    held = lifecycle.state(con, e7)
    say(log, f"E7 launch    {held}: the 30-day in-app envelope expired on day 30, so the engine held the launch")
    governance.grant_envelope(con, {"action_types": ["launch_experiment", "stop_experiment"], "experiment_ids": "*",
                                    "channels": ["in_app"]}, budget_cap=0, days=30, approved_by="growth lead")
    lifecycle.unblock(con, e7, "growth lead")
    r7 = lifecycle.launch(con, e7, "launch:" + e7, channel="in_app")
    say(log, f"E7 launch    renewed envelope -> same key re-authorized: {r7['status']}, state {lifecycle.state(con, e7)}")
    at(46)
    lifecycle.record_results(con, e7, simulate(rng, 2100, 0.20, 2100, 0.21), "simulator, first 3 days")
    g = lifecycle.check_guardrails(con, e7, [{"metric": "unsubscribe", "control": (21, 2100), "treatment": (48, 2100),
                                              "max_increase": 0.005}], "guard:" + e7)
    say(log, f"E7 guardrail unsubscribes +{g['result']['breached'][0]['increase']:.2%} > 0.5% limit -> "
             f"{lifecycle.state(con, e7)}, rolled back to control")
    lifecycle.evaluate(con, e7)
    learning.record(con, e7, {"expected": "+2 pp upgrades", "actual": "stopped on unsubscribes",
                              "conclusion": "Urgency framing costs list health faster than it earns upgrades",
                              "applicability": "lifecycle email to trial users", "remaining_uncertainty": "the upgrade effect",
                              "next_action": "Test a reminder with a softer tone"})
    decide(con, "Test a softer trial reminder next?", "next", "Yes, same guardrail", ["softer reminder", "drop the email"], e7,
           Q_GOOD, 46, 48, "softer reminder")

    # ---- 9. Governance edge cases (all must hold or deny)
    at(49)
    cases = [("spend_without_envelope", {"action_type": "spend_budget", "amount": 500, "channel": "ads"}),
             ("use_personal_data", {"action_type": "use_personal_data"}),
             ("unknown_action", {"action_type": "rewrite_pricing"})]
    for key, act in cases:
        r = governance.execute(con, "gov:" + key, act, fn=lambda: {"ran": True}, actor="research-agent")
        say(log, f"governance   {key}: {r['status']} ({r['verdict']['reasons'][0]})")
    ads = governance.grant_envelope(con, {"action_types": ["spend_budget"], "channels": ["ads"]}, budget_cap=300, days=14,
                                    approved_by="growth lead")
    r1 = governance.execute(con, "spend:ads:1", {"action_type": "spend_budget", "amount": 200, "channel": "ads"},
                            fn=lambda: {"spent": 200})
    r1b = governance.execute(con, "spend:ads:1", {"action_type": "spend_budget", "amount": 200, "channel": "ads"},
                             fn=lambda: {"spent": 200})
    r2 = governance.execute(con, "spend:ads:2", {"action_type": "spend_budget", "amount": 150, "channel": "ads"},
                            fn=lambda: {"spent": 150})
    spent = db.one(con, "select sum(amount) as s from spend_ledger where envelope_id = ?", ads)["s"]
    say(log, f"governance   spend $200 {r1['status']}; retry replayed={r1b['replayed']}; $150 more {r2['status']} "
             f"({r2['verdict']['reasons'][0]}); ledger ${spent:.0f}")
    at(52)
    governance.revoke_envelope(con, ads, "growth lead")
    r3 = governance.execute(con, "spend:ads:3", {"action_type": "spend_budget", "amount": 10, "channel": "ads"})
    say(log, f"governance   after revocation: {r3['status']}")

    # ---- 10. Statistical self-checks and agent evaluation
    at(DAYS)
    sims = sim.run_all(con, quick=True)
    for s in sims:
        say(log, f"simulation   {s['study']}: {s['rate']:.1%} (pass={s['pass']})")
    evals.make_cases(con)
    for e in evals.EVALUATORS:
        r = evals.run(con, e)
        say(log, f"agent eval   {e}: {r['accuracy']:.0%} [{r['ci95'][0]:.0%}, {r['ci95'][1]:.0%}] n={r['n']} -> "
                 f"{r['autonomy']['level']}")

    trail = learning.provenance(con, "experiment", e5)
    say(log, "provenance   " + " -> ".join(f"{t['from_type']}:{t['from_id']}" for t in trail) + f" -> experiment:{e5}")
    db.set_clock(None)
    if not quiet:
        print("\n".join(log))
    return {"db": path, "log": log, "experiments": [e1, e2, e2b, e3, e4, e5, e6, e7]}
