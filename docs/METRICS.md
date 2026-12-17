# Metric dictionary (v1)

Generated from `decisions_engine/metrics.py` (`python -m decisions_engine.metrics` prints the same list as JSON). Window: last 28 days, UTC. Every card on the dashboard shows its n; ratios show a 95% Wilson interval; zero denominators show "n/a (n = 0)".

North star: **validated, decision-relevant learnings per week.** Velocity is always shown next to quality and failure rates, so more activity can't pass for more learning.

| Metric | Version | Definition | Better |
|---|---|---|---|
| Decision throughput | v1 | Material decisions resolved per week (decisions table only: no tasks, no tool calls). | up |
| Decision latency | v1 | Median and p90 days from a decision becoming ready (recommended) to resolved. | down |
| Idea to launch | v1 | Median days from hypothesis created to its experiment entering 'running'. | down |
| Learning velocity (north star) | v1 | Distinct validated, decision-relevant learnings per week. Invalid, inconclusive and directional results never count. | up |
| Learning rate | v1 | Valid informative experiments (positive, negative or neutral) / all evaluated experiments. | up |
| Decision quality pass rate | v1 | Decisions passing the pre-outcome rubric (every dimension >= 3) / decisions scored. | up |
| Autonomy | v1 | Actions executed by agents without a human (tier 0) / all executed actions. | up |
| Errors per 100 actions | v1 | Failed executions + reversals per 100 executed actions. Paired with throughput. | down |
| Cost per validated learning | v1 | Agent and tool cost / validated learnings. Shown as an estimate when any run's cost is estimated. | down |
| Commercial impact | v1 | Measured incremental contribution margin from real experiments. Modeled estimates are kept separate. | up |
| Human time saved | v1 | Difference vs a measured manual baseline. Shown as unavailable until a baseline is measured. | up |

## Rules

- A to-do is not a decision. Only rows in `decisions` count toward throughput and the heatmap.
- Win rate is not reported. Learning rate counts neutral and negative results as learning, because they are.
- Commercial impact and human time saved are never estimated on the dashboard; they read "not measured" until real data exists.
- Changing a definition means a new version number, not an edit.
