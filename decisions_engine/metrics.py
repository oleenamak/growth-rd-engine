"""Versioned metric definitions. Each metric is SQL + a definition + a version; the dashboard shows n and the window.

North star: validated, decision-relevant learnings per week. Velocity is always shown next to quality
and failure rates, so more activity can't pass for more learning.
Time zone: UTC. Default window: the last 28 days, reported per week (count / 4).
"""
from __future__ import annotations

import datetime as dt
import json
import statistics
from dataclasses import dataclass

from . import db, stats

WINDOW_DAYS = 28


@dataclass(frozen=True)
class Metric:
    key: str
    name: str
    version: int
    definition: str
    sql: str
    kind: str  # rate_per_week | ratio | median_days | info
    better: str  # up | down | n/a


METRICS = [
    Metric("decision_throughput", "Decision throughput", 1,
           "Material decisions resolved per week (decisions table only: no tasks, no tool calls).",
           "select count(*) as k from decisions where decided_at >= :since and data_label in ({labels})",
           "rate_per_week", "up"),
    Metric("decision_latency", "Decision latency", 1,
           "Median and p90 days from a decision becoming ready (recommended) to resolved.",
           "select created_at as a, decided_at as b from decisions where decided_at >= :since and data_label in ({labels})",
           "median_days", "down"),
    Metric("idea_to_launch", "Idea to launch", 1,
           "Median days from hypothesis created to its experiment entering 'running'.",
           "select h.created_at as a, min(e.at) as b from hypotheses h join experiments x on x.hypothesis_id = h.id"
           " join events e on e.entity_id = x.id and e.to_state = 'running' where x.data_label in ({labels})"
           " and e.at >= :since group by x.id",
           "median_days", "down"),
    Metric("learning_velocity", "Learning velocity (north star)", 1,
           "Distinct validated, decision-relevant learnings per week. Invalid, inconclusive and directional results "
           "never count.",
           "select count(*) as k from learnings where validated = 1 and created_at >= :since and data_label in ({labels})",
           "rate_per_week", "up"),
    Metric("learning_rate", "Learning rate", 1,
           "Valid informative experiments (positive, negative or neutral) / all evaluated experiments.",
           "select sum(case when a.outcome_class in ('positive','negative','neutral') then 1 else 0 end) as k,"
           " count(*) as n from experiments x join analyses a on a.id = (select max(id) from analyses where"
           " experiment_id = x.id and decision_grade = 1) where x.state in ('evaluated','closed') and x.data_label in ({labels})",
           "ratio", "up"),
    Metric("decision_quality", "Decision quality pass rate", 1,
           "Decisions passing the pre-outcome rubric (every dimension >= 3) / decisions scored.",
           "select sum(quality_pass) as k, count(*) as n from decisions where quality_scored_at is not null"
           " and data_label in ({labels})",
           "ratio", "up"),
    Metric("autonomy", "Autonomy", 1,
           "Actions executed by agents without a human (tier 0) / all executed actions.",
           "select sum(case when json_extract(verdict_json, '$.tier') = 0 then 1 else 0 end) as k, count(*) as n"
           " from executions where status = 'done'",
           "ratio", "up"),
    Metric("reliability", "Errors per 100 actions", 1,
           "Failed executions + reversals per 100 executed actions. Paired with throughput.",
           "select (select count(*) from executions where status = 'failed') + (select count(*) from events where"
           " type = 'reversed') as k, (select count(*) from executions where status in ('done','failed')) as n",
           "ratio", "down"),
    Metric("cost_per_learning", "Cost per validated learning", 1,
           "Agent and tool cost / validated learnings. Shown as an estimate when any run's cost is estimated.",
           "select coalesce(sum(cost_usd), 0) as cost, max(cost_is_estimate) as est,"
           " (select count(*) from learnings where validated = 1 and data_label in ({labels})) as n"
           " from agent_runs where data_label in ({labels})",
           "info", "down"),
    Metric("commercial_impact", "Commercial impact", 1,
           "Measured incremental contribution margin from real experiments. Modeled estimates are kept separate.",
           "select count(*) as n from experiments where data_label = 'real' and state in ('evaluated','closed')",
           "info", "up"),
    Metric("human_time_saved", "Human time saved", 1,
           "Difference vs a measured manual baseline. Shown as unavailable until a baseline is measured.",
           "select 0 as n", "info", "up"),
]


def _days(a, b):
    return (dt.datetime.fromisoformat(b) - dt.datetime.fromisoformat(a)).total_seconds() / 86400


def compute(con, labels=("real", "simulated", "demo"), today: dt.datetime | None = None) -> dict:
    today = today or db.utcnow()
    since = (today - dt.timedelta(days=WINDOW_DAYS)).replace(microsecond=0).isoformat()
    lab = ",".join(f"'{x}'" for x in labels if x in ("real", "simulated", "demo"))
    out = {}
    for m in METRICS:
        q = m.sql.format(labels=lab)
        rows = [dict(r) for r in con.execute(q, {"since": since}).fetchall()]
        r = {"name": m.name, "version": m.version, "definition": m.definition, "better": m.better,
             "window": f"last {WINDOW_DAYS} days (UTC)", "labels": list(labels)}
        if m.kind == "rate_per_week":
            k = rows[0]["k"] or 0
            r.update(value=k / (WINDOW_DAYS / 7), display=f"{k / (WINDOW_DAYS / 7):.1f}/wk", n=k)
        elif m.kind == "ratio":
            k, n = rows[0]["k"] or 0, rows[0]["n"] or 0
            if n == 0:
                r.update(value=None, display="n/a (n = 0)", n=0)
            else:
                lo, hi = stats.wilson(min(k, n), n)
                r.update(value=k / n, display=f"{k / n:.0%}", n=n, k=k, ci95=[lo, hi])
        elif m.kind == "median_days":
            ds = [_days(x["a"], x["b"]) for x in rows if x["a"] and x["b"]]
            if not ds:
                r.update(value=None, display="n/a (n = 0)", n=0)
            else:
                p90 = sorted(ds)[max(0, int(round(0.9 * len(ds))) - 1)]
                r.update(value=statistics.median(ds), p90=p90, n=len(ds),
                         display=f"{statistics.median(ds):.1f} d (p90 {p90:.1f} d)")
        elif m.key == "cost_per_learning":
            x = rows[0]
            if not x["n"]:
                r.update(value=None, display="n/a (no validated learnings)", n=0)
            else:
                v = x["cost"] / x["n"]
                r.update(value=v, n=x["n"], estimate=bool(x["est"]),
                         display=f"${v:.2f}{' (estimate)' if x['est'] else ''}")
        elif m.key == "commercial_impact":
            r.update(value=None, n=rows[0]["n"], display="not measured: no real revenue experiment has closed yet")
        else:
            r.update(value=None, n=0, display="baseline unavailable")
        out[m.key] = r
    return out


def outcome_distribution(con, labels=("real", "simulated", "demo")) -> dict:
    lab = ",".join(f"'{x}'" for x in labels)
    rows = con.execute(f"select coalesce(a.outcome_class, 'interim') as c, count(*) as n from experiments x join analyses a"
                       f" on a.id = (select max(id) from analyses where experiment_id = x.id) where x.data_label in ({lab})"
                       " group by c").fetchall()
    return {r["c"]: r["n"] for r in rows}


def daily_decisions(con, labels=("real", "simulated", "demo"), days=371) -> dict:
    lab = ",".join(f"'{x}'" for x in labels)
    rows = con.execute(f"select substr(decided_at, 1, 10) as d, count(*) as n from decisions where decided_at is not null"
                       f" and data_label in ({lab}) group by d").fetchall()
    return {r["d"]: r["n"] for r in rows}


def weekly_throughput_vs_reliability(con, weeks=8) -> list[dict]:
    today = db.utcnow().date()
    out = []
    for w in range(weeks - 1, -1, -1):
        start = today - dt.timedelta(days=7 * (w + 1) - 1)
        end = today - dt.timedelta(days=7 * w)
        q = (start.isoformat(), (end + dt.timedelta(days=1)).isoformat())
        dec = con.execute("select count(*) from decisions where decided_at >= ? and decided_at < ?", q).fetchone()[0]
        ex = con.execute("select count(*) from executions where status in ('done','failed') and created_at >= ?"
                         " and created_at < ?", q).fetchone()[0]
        bad = con.execute("select count(*) from executions where status = 'failed' and created_at >= ? and created_at < ?",
                          q).fetchone()[0]
        out.append({"week_start": start.isoformat(), "decisions": dec, "actions": ex,
                    "errors_per_100": (100 * bad / ex) if ex else None})
    return out


def dictionary() -> list[dict]:
    return [{"key": m.key, "name": m.name, "version": m.version, "definition": m.definition, "better": m.better}
            for m in METRICS]


if __name__ == "__main__":  # pragma: no cover
    print(json.dumps(dictionary(), indent=1))
