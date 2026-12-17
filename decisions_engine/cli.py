"""`ge`: the Growth R&D Engine command line. Agents call it with JSON; humans call it to approve and to look.

  ge demo                      rebuild var/demo.db with the end-to-end run, then the dashboard
  ge site [--db PATH]          write the static dashboard to site/
  ge sim                       run the statistical self-checks (A/A, power, SRM curve, peeking)
  ge power --baseline 0.2 --mde 0.02 [--method pooled]
  ge analyze < analysis.json   {"plan": {...}, "control": [k, n], "treatment": [k, n]}
  ge propose-hypothesis < h.json     (agents) validated against contracts.HypothesisProposal
  ge authorize < action.json   policy verdict for one action, now (does not execute)
  ge eval [--predictions file.json --evaluator NAME]
  ge metrics [--db PATH]
"""
from __future__ import annotations

import argparse
import json
import sys

from . import db, demo, evals, governance, lifecycle, metrics, sim, site, stats


def _out(x):
    print(json.dumps(x, indent=1, default=str))


def main(argv=None):
    p = argparse.ArgumentParser(prog="ge", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--db", default=db.DEFAULT_DB)
    sp = p.add_subparsers(dest="cmd", required=True)
    sp.add_parser("demo")
    s = sp.add_parser("site")
    s.add_argument("--out", default="site")
    sp.add_parser("sim")
    s = sp.add_parser("power")
    s.add_argument("--baseline", type=float, required=True)
    s.add_argument("--mde", type=float, required=True)
    s.add_argument("--alpha", type=float, default=0.05)
    s.add_argument("--power", type=float, default=0.8)
    s.add_argument("--method", default="pooled", choices=["pooled", "unpooled", "arcsine"])
    sp.add_parser("analyze")
    sp.add_parser("propose-hypothesis")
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
    elif a.cmd == "sim":
        _out(sim.run_all(db.connect(a.db)))
    elif a.cmd == "power":
        _out(stats.sample_size(a.baseline, a.mde, a.alpha, a.power, method=a.method))
    elif a.cmd == "analyze":
        x = json.load(sys.stdin)
        (k1, n1), (k2, n2) = x["control"], x["treatment"]
        _out(stats.analyze(x["plan"], stats.Arm(n1, k1), stats.Arm(n2, k2), x.get("guardrails")))
    elif a.cmd == "propose-hypothesis":
        x = json.load(sys.stdin)
        _out({"id": lifecycle.propose_hypothesis(db.connect(a.db), x, x.get("run", {}).get("agent", "agent"),
                                                 x.pop("data_label", "demo"))})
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
    elif a.cmd == "metrics":
        _out(metrics.compute(db.connect(a.db)))


if __name__ == "__main__":
    main()
