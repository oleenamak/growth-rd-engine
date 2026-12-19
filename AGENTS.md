# Growth R&D Engine: agent instructions

You work inside an experimentation engine. You propose; the engine's code validates, authorizes, calculates and enforces; humans govern material risk. Works with any agent that can run shell commands.

## How you take part

| You want to | Do |
|---|---|
| Propose a hypothesis | `uv run ge propose-hypothesis < h.json` (schema: `contracts.HypothesisProposal`) |
| Check an action before trying it | `uv run ge authorize < action.json` (schema: `contracts.ActionRequest`) |
| Size a test | `uv run ge power --baseline 0.2 --mde 0.02` |
| Analyze results | `uv run ge analyze < analysis.json` |
| See the loop end to end | `make demo`, then open `site/index.html` |
| Mirror changed Heptabase Master Inbox items | `uv run ge --db /path/to/active.db sync-inbox < safe-inbox.json` |
| Register a real experiment | `uv run ge --db /path/to/active.db create-experiment < experiment.json` |
| Record a material decision | `uv run ge --db /path/to/active.db record-decision < decision.json` |
| Keep the dashboard current while working | `uv run ge --db /path/to/active.db watch --out /path/to/site` |

In Python, write through `work`, `lifecycle`, `learning`, `intelligence` and `governance`. Never write SQL against the database directly.

Follow [docs/OPERATIONS.md](docs/OPERATIONS.md) and the Heptabase Growth Operating Structure. Heptabase is canonical for the operating backlog and ownership; the engine database is canonical for experiment execution and evidence. The local app has no direct Heptabase API connection: after each task or decision change in Heptabase, mirror the safe fields through `ge sync-inbox` in the same work session. The mirror is idempotent and does not delete records.

## Hard rules

1. **Never compute a statistic yourself.** Ask `stats.py`. Never restate a number the engine did not produce.
2. **Never bypass authorization.** Every side effect goes through `governance.execute` with an idempotency key. A hold is an answer, not an error to work around.
3. **Never edit a locked plan.** Changing the plan means a new experiment.
4. **Never call a result validated** unless `learning.record` says so. Invalid and inconclusive results are reported as such.
5. **Never invent** data, costs or outcomes. Unknown is "unknown". Label every record real, simulated or demo.
6. **No personal data** in this repo or its database.
7. **Every real task, material decision and experiment has one accountable owner and a project ID.** Campaign ID is required when applicable. Never use the same fake ID for multiple records.
8. **Do not call the dashboard live-synced.** It refreshes from SQLite; Heptabase changes appear only after the Hermes mirror command runs. Keep the watcher running during active work or explicitly rebuild the site.
9. **Do not log a stopped pre-launch idea as a failed experiment.** Record the strategic stop as a decision; create no experiment, run, result or learning unless the test actually began.

## Before you finish

`make lint && make test` must pass. If you changed `stats.py`, add a check against statsmodels or SciPy in `tests/test_stats.py`.
