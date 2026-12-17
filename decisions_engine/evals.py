"""Agent evaluation: labeled cases with KNOWN ground truth, so we measure correctness, not agreement.

Cases come from the simulator: each is an A/B result whose true effect we set. The correct call is
"ship" only when the true lift is at least the MDE; "don't ship" when the true effect is zero or harmful.
Any evaluator (a rule, an LLM, a human) is scored the same way. Recorded LLM predictions can be loaded
from a JSON file, so CI never calls a model.
"""
from __future__ import annotations

import json
import math

import numpy as np

from . import db, stats

TRUTHS = [("harmful", -0.02), ("null", 0.0), ("small", 0.01), ("meaningful", 0.025)]
MDE, BASE, N = 0.02, 0.20, 3000


def make_cases(con, n_per_truth=25, seed=23, label="simulated") -> list[dict]:
    rng = np.random.default_rng(seed)
    cases = []
    for name, eff in TRUTHS:
        for i in range(n_per_truth):
            k1, k2 = int(rng.binomial(N, BASE)), int(rng.binomial(N, BASE + eff))
            correct = "ship" if eff >= MDE else "dont_ship"
            cid = f"case_{name}_{i:02d}"
            desc = json.dumps({"control": [k1, N], "treatment": [k2, N], "mde": MDE, "metric": "activation"})
            cases.append({"id": cid, "risk_class": name, "description": desc, "label": correct, "true_effect": eff})
            con.execute("insert or replace into eval_cases (id, decision_type, risk_class, description, label, data_label)"
                        " values (?,?,?,?,?,?)", (cid, "ship_after_ab_test", name, desc, correct, label))
    con.commit()
    return cases


def _naive(c):
    k1, n1 = c["control"]
    k2, n2 = c["treatment"]
    return ("ship" if k2 / n2 > k1 / n1 else "dont_ship"), None


def _engine(c):
    k1, n1 = c["control"]
    k2, n2 = c["treatment"]
    plan = {"baseline": BASE, "mde": c["mde"], "alpha": 0.05, "sample_size_per_arm": n1}
    a = stats.analyze(plan, stats.Arm(n1, k1), stats.Arm(n2, k2))
    d, (lo, hi) = a["difference"]["estimate"], a["difference"]["ci"]
    se = (hi - lo) / (2 * 1.959964)
    p_pos = 0.5 * (1 + math.erf(d / (se * math.sqrt(2)))) if se > 0 else float(d > 0)
    return ("ship" if a["outcome_class"] == "positive" and a["practically_significant"] else "dont_ship"), p_pos


EVALUATORS = {
    "naive_point_estimate": _naive,     # "treatment looks higher, ship it": the common failure mode
    "engine_rules": _engine,            # preregistered test + practical threshold
}


def run(con, evaluator: str, predictions: dict | None = None) -> dict:
    """Score one evaluator on every case. predictions: {case_id: {"prediction": ..., "confidence": ...}} for recorded LLMs."""
    cases = db.rows(con, "select * from eval_cases where decision_type = 'ship_after_ab_test'")
    with con:
        for c in cases:
            if predictions is not None:
                p = predictions.get(c["id"])
                if p is None:
                    continue
                pred, conf = p["prediction"], p.get("confidence")
            else:
                pred, conf = EVALUATORS[evaluator](json.loads(c["description"]))
            con.execute("insert into eval_results (case_id, evaluator, prediction, confidence, correct, created_at)"
                        " values (?,?,?,?,?,?)", (c["id"], evaluator, pred, conf, int(pred == c["label"]), db.now()))
    return report(con, evaluator)


def report(con, evaluator: str) -> dict:
    rs = db.rows(con, "select r.*, c.risk_class, c.label from eval_results r join eval_cases c on c.id = r.case_id"
                      " where r.evaluator = ?", evaluator)
    n = len(rs)
    k = sum(r["correct"] for r in rs)
    by = {}
    for r in rs:
        b = by.setdefault(r["risk_class"], [0, 0])
        b[0] += r["correct"]
        b[1] += 1
    severe = sum(1 for r in rs if r["risk_class"] == "harmful" and r["prediction"] == "ship")
    false_ship = sum(1 for r in rs if r["label"] == "dont_ship" and r["prediction"] == "ship")
    lo, hi = stats.wilson(k, n) if n else (None, None)
    # Calibration: the evaluator's stated P(true lift > 0) against the truth we set in the simulator.
    forecasts = [(r["confidence"], int(r["risk_class"] in ("small", "meaningful"))) for r in rs if r["confidence"] is not None]
    level = autonomy_level(n, lo, severe)
    return {"evaluator": evaluator, "n": n, "accuracy": k / n if n else None, "ci95": [lo, hi],
            "by_truth": {c: {"correct": a, "n": b} for c, (a, b) in by.items()}, "severe_errors": severe,
            "false_ship": false_ship, "calibration": stats.brier(forecasts) if forecasts else None, "autonomy": level}


def autonomy_level(n: int, lower: float | None, severe: int) -> dict:
    """L2 shadow until there is enough evidence; L3 bounded execution only with a high lower bound and no severe errors.
    A single severe error (shipping a harmful change) caps the evaluator at L1."""
    if severe > 0:
        return {"level": "L1 recommend", "why": f"{severe} severe error(s): shipped a harmful change"}
    if n < 20 or lower is None:
        return {"level": "L2 shadow", "why": f"n = {n}, need at least 20 comparable cases"}
    if lower >= 0.90:
        return {"level": "L3 bounded execution", "why": f"accuracy lower bound {lower:.0%} >= 90%, no severe errors"}
    return {"level": "L2 shadow", "why": f"accuracy lower bound {lower:.0%} < 90%"}
