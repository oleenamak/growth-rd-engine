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

In Python: `lifecycle`, `learning`, `intelligence` and `governance` are the only write paths. Never write SQL against the database directly.

## Hard rules

1. **Never compute a statistic yourself.** Ask `stats.py`. Never restate a number the engine did not produce.
2. **Never bypass authorization.** Every side effect goes through `governance.execute` with an idempotency key. A hold is an answer, not an error to work around.
3. **Never edit a locked plan.** Changing the plan means a new experiment.
4. **Never call a result validated** unless `learning.record` says so. Invalid and inconclusive results are reported as such.
5. **Never invent** data, costs or outcomes. Unknown is "unknown". Label every record real, simulated or demo.
6. **No personal data** in this repo or its database.

## Before you finish

`make lint && make test` must pass. If you changed `stats.py`, add a check against statsmodels or SciPy in `tests/test_stats.py`.
