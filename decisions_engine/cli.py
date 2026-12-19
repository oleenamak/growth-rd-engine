"""`ge`: the Growth R&D Engine command line. Agents call it with JSON; humans call it to approve and to look.

  ge demo                      rebuild var/demo.db with the end-to-end run, then the dashboard
  ge site [--db PATH]          write the static dashboard to site/
  ge watch [--db PATH]         keep the dashboard current as the database changes
  ge app [--db PATH]           open the local workspace: capture work and view the live dashboard
  ge sim                       run the statistical self-checks (A/A, power, SRM curve, peeking)
  ge power --baseline 0.2 --mde 0.02 [--method pooled]
  ge analyze < analysis.json   {"plan": {...}, "control": [k, n], "treatment": [k, n]}
  ge propose-hypothesis < h.json     (agents) validated against contracts.HypothesisProposal
  ge create-experiment < x.json      register a preregistered experiment
  ge record-decision < d.json        record and optionally resolve an owner-backed decision
  ge sync-inbox < inbox.json         idempotently mirror Heptabase Master Inbox items
  ge authorize < action.json   policy verdict for one action, now (does not execute)
  ge eval [--predictions file.json --evaluator NAME]
  ge metrics [--db PATH]
"""
from __future__ import annotations

import argparse
import json
import sys

from . import app, db, demo, evals, governance, intelligence, lifecycle, metrics, sim, site, stats, work


def _out(x):
    print(json.dumps(x, indent=1, default=str))


def _refresh(con, out_dir="site"):
    files = site.build(con, out_dir)
    print(f"dashboard refreshed: {files[0]}", file=sys.stderr)
    return files


def main(argv=None):
    p = argparse.ArgumentParser(prog="ge", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--db", default=db.DEFAULT_DB)
    sp = p.add_subparsers(dest="cmd", required=True)
    sp.add_parser("demo")
    s = sp.add_parser("site")
    s.add_argument("--out", default="site")
    s = sp.add_parser("watch")
    s.add_argument("--out", default="site")
    s.add_argument("--interval", type=float, default=1.0)
    s = sp.add_parser("app", help="run the local browser workspace")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8765)
    sp.add_parser("sim")
    s = sp.add_parser("power")
    s.add_argument("--baseline", type=float, required=True)
    s.add_argument("--mde", type=float, required=True)
    s.add_argument("--alpha", type=float, default=0.05)
    s.add_argument("--power", type=float, default=0.8)
    s.add_argument("--method", default="pooled", choices=["pooled", "unpooled", "arcsine"])
    sp.add_parser("analyze")
    sp.add_parser("propose-hypothesis")
    sp.add_parser("create-experiment")
    sp.add_parser("record-decision")
    sp.add_parser("sync-inbox")
    sp.add_parser("authorize")
    s = sp.add_parser("eval")
    s.add_argument("--predictions")
    s.add_argument("--evaluator", default="recorded")
    sp.add_parser("metrics")
    a = p.parse_args(argv)

    if a.cmd == "demo":
        demo.run("var/demo.db")
        files = site.build(db.connect("var/demo.db"))
        print(f"\ndashboard: {files[0]} (+{len(files) - 1} pages)")
    elif a.cmd == "site":
        files = site.build(db.connect(a.db), a.out)
        print(f"{len(files)} pages in {a.out}/")
    elif a.cmd == "watch":
        site.watch(db.connect(a.db), a.out, a.interval)
    elif a.cmd == "app":
        app.serve(a.db, a.host, a.port)
    elif a.cmd == "sim":
        con = db.connect(a.db)
        _out(sim.run_all(con))
        _refresh(con)
    elif a.cmd == "power":
        _out(stats.sample_size(a.baseline, a.mde, a.alpha, a.power, method=a.method))
    elif a.cmd == "analyze":
        x = json.load(sys.stdin)
        (k1, n1), (k2, n2) = x["control"], x["treatment"]
        _out(stats.analyze(x["plan"], stats.Arm(n1, k1), stats.Arm(n2, k2), x.get("guardrails")))
    elif a.cmd == "propose-hypothesis":
        x = json.load(sys.stdin)
        con = db.connect(a.db)
        _out({"id": lifecycle.propose_hypothesis(con, x, x.get("run", {}).get("agent", "agent"),
                                                 x.pop("data_label", "demo"))})
        _refresh(con)
    elif a.cmd == "create-experiment":
        x = json.load(sys.stdin)
        con = db.connect(a.db)
        if x.get("project"):
            work.upsert_project(con, x["project"])
        if x.get("campaign"):
            work.upsert_campaign(con, x["campaign"])
        eid = lifecycle.create_experiment(con, x["hypothesis_id"], x["title"], x["plan"],
                                          x.get("data_label", "real"), x.get("actor", "agent"),
                                          x.get("project_id"), x.get("campaign_id"), x.get("owner"))
        _out({"id": eid, "state": lifecycle.state(con, eid)})
        _refresh(con)
    elif a.cmd == "record-decision":
        x = json.load(sys.stdin)
        con = db.connect(a.db)
        if x.get("project"):
            work.upsert_project(con, x["project"])
        if x.get("campaign"):
            work.upsert_campaign(con, x["campaign"])
        label = x.get("data_label", "real")
        if label == "real" and (not x.get("project_id") or not x.get("owner")):
            p.error("real decisions require project_id and owner")
        did = intelligence.record_decision(
            con, x["subject"], x["kind"], x.get("recommendation", ""), x.get("alternatives", []), label,
            x.get("experiment_id"), x.get("policy_verdict"), x.get("project_id"), x.get("campaign_id"),
            x.get("owner"), x.get("rationale"))
        if x.get("decision") is not None:
            intelligence.resolve_decision(con, did, x["decision"], x.get("decided_by") or x.get("owner"),
                                           bool(x.get("outcome_known", False)))
        _out({"id": did, "resolved": x.get("decision") is not None})
        _refresh(con)
    elif a.cmd == "sync-inbox":
        con = db.connect(a.db)
        _out(work.sync_inbox(con, json.load(sys.stdin)))
        _refresh(con)
    elif a.cmd == "authorize":
        _out(governance.authorize(db.connect(a.db), json.load(sys.stdin)))
    elif a.cmd == "eval":
        con = db.connect(a.db)
        if not db.one(con, "select 1 as x from eval_cases limit 1"):
            evals.make_cases(con)
        if a.predictions:
            with open(a.predictions) as f:
                _out(evals.run(con, a.evaluator, json.load(f)))
        else:
            _out([evals.run(con, e) for e in evals.EVALUATORS])
        _refresh(con)
    elif a.cmd == "metrics":
        _out(metrics.compute(db.connect(a.db)))


if __name__ == "__main__":
    main()
