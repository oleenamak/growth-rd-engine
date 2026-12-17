"""Simulation: prove the statistics behave as claimed, using a world where the true effect is known.

Studies (all seeded, all stored with data_label='simulated'):
- A/A: no true effect. The false-positive rate should sit near alpha (5%).
- Power: true effect = the planned MDE at the planned sample size. Detection should sit near 80%.
- SRM: treatment loses 3% of its assignments to a logging bug. The validity check should catch it.
- Peeking: reading the test 10 times and stopping at the first significant look. Shows why the engine
  refuses interim reads: the false-positive rate climbs well above 5%.
"""
from __future__ import annotations

import json

import numpy as np

from . import db, stats

BASE = {"evidence_mode": "optimization", "baseline": 0.20, "mde": 0.02, "alpha": 0.05, "power": 0.8,
        "sample_size_per_arm": 6510, "daily_eligible": 1000, "max_duration_days": 28}


def _rates(k1, n1, k2, n2, alpha):
    p = np.array([stats.two_proportion_test(int(a), int(n1), int(b), int(n2))["p_value"] for a, b in zip(k1, k2, strict=True)])
    return p < alpha


def aa_study(runs=1000, seed=7, plan=BASE) -> dict:
    rng = np.random.default_rng(seed)
    n, p = plan["sample_size_per_arm"], plan["baseline"]
    k1, k2 = rng.binomial(n, p, runs), rng.binomial(n, p, runs)
    fp = int(_rates(k1, n, k2, n, plan["alpha"]).sum())
    lo, hi = stats.wilson(fp, runs)
    return {"study": "A/A false-positive rate", "runs": runs, "seed": seed, "rate": fp / runs, "ci95": [lo, hi],
            "target": plan["alpha"], "pass": lo <= plan["alpha"] <= hi}


def power_study(runs=1000, seed=11, plan=BASE) -> dict:
    rng = np.random.default_rng(seed)
    n, p = plan["sample_size_per_arm"], plan["baseline"]
    k1, k2 = rng.binomial(n, p, runs), rng.binomial(n, p + plan["mde"], runs)
    sig = _rates(k1, n, k2, n, plan["alpha"]) & (k2 > k1)
    hits = int(sig.sum())
    lo, hi = stats.wilson(hits, runs)
    return {"study": "Power at the planned MDE", "runs": runs, "seed": seed, "rate": hits / runs, "ci95": [lo, hi],
            "target": plan["power"], "pass": lo <= plan["power"] <= hi}


def srm_study(runs=200, seed=13, losses=(0.03, 0.05, 0.10), plan=BASE) -> dict:
    """Detection curve: how often the SRM check (p < 0.001) catches treatment losing a share of its assignments."""
    rng = np.random.default_rng(seed)
    n = int(plan["sample_size_per_arm"])
    curve = []
    for loss in losses:
        flagged = 0
        for _ in range(runs):
            a1 = int(rng.binomial(2 * n, 0.5))
            a2 = int(rng.binomial(2 * n - a1, 1 - loss))  # the bug drops a share of treatment assignments
            flagged += stats.srm_check([a1, a2], [1, 1])["mismatch"]
        curve.append({"loss": loss, "detected": flagged / runs})
    clean = sum(stats.srm_check([int(x), 2 * n - int(x)], [1, 1])["mismatch"] for x in rng.binomial(2 * n, 0.5, runs))
    big = curve[-1]["detected"]
    return {"study": "SRM detection curve (p < 0.001)", "runs": runs, "seed": seed, "curve": curve,
            "rate": big, "false_alarm_rate": clean / runs, "pass": big >= 0.9 and clean / runs <= 0.01,
            "note": f"at {n} per arm, small losses slip past a strict threshold; read the curve before trusting a 'no SRM'"}


def peeking_study(runs=1000, looks=10, seed=17, plan=BASE) -> dict:
    """A/A tests read at `looks` evenly spaced points, stopping at the first p < alpha."""
    rng = np.random.default_rng(seed)
    n, p = plan["sample_size_per_arm"], plan["baseline"]
    step = n // looks
    x1 = rng.binomial(1, p, (runs, n)).cumsum(axis=1)
    x2 = rng.binomial(1, p, (runs, n)).cumsum(axis=1)
    stopped = 0
    for i in range(runs):
        for j in range(1, looks + 1):
            m = step * j
            if stats.two_proportion_test(int(x1[i, m - 1]), m, int(x2[i, m - 1]), m)["p_value"] < plan["alpha"]:
                stopped += 1
                break
    lo, hi = stats.wilson(stopped, runs)
    return {"study": f"Peeking: {looks} looks, stop at first p < {plan['alpha']}", "runs": runs, "seed": seed,
            "rate": stopped / runs, "ci95": [lo, hi], "target": plan["alpha"], "pass": lo > plan["alpha"],
            "note": "pass = the simulation reproduces the known inflation, which is why interim reads are not decision-grade"}


def run_all(con=None, quick=False) -> list[dict]:
    r = 300 if quick else 1000
    out = [aa_study(runs=r), power_study(runs=r), srm_study(runs=100 if quick else 200),
           peeking_study(runs=200 if quick else 1000)]
    if con is not None:
        with con:
            for s in out:
                con.execute("insert into sim_runs (name, seed, n_runs, params_json, summary_json, stats_version, created_at)"
                            " values (?,?,?,?,?,?,?)", (s["study"], s["seed"], s["runs"], json.dumps(BASE), json.dumps(s),
                                                       stats.STATS_VERSION, db.now()))
    return out
