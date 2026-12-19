# Growth R&D Engine: agent instructions

Use this engine for CBO and other personal projects. GitHub is the code and change-history home. The selected SQLite database is the operating system of record. Do not create parallel task/experiment trackers in Heptabase, Markdown, or GitHub issues unless an explicit sync has been built and its source of truth is documented.

## How you take part

| Need | Do |
|---|---|
| Open the browser workspace | `uv run ge --db /path/to/engine.db app` |
| Propose a hypothesis | `uv run ge --db /path/to/engine.db propose-hypothesis < hypothesis.json` |
| Check an action before proposing it | `uv run ge --db /path/to/engine.db authorize < action.json` |
| Size a test | `uv run ge power --baseline 0.2 --mde 0.02` |
| Analyze results | `uv run ge analyze < analysis.json` |
| See the seeded example | `make demo`, then open `site/index.html` |
| Register a real experiment | `uv run ge --db /path/to/engine.db create-experiment < experiment.json` |
| Record a material decision | `uv run ge --db /path/to/engine.db record-decision < decision.json` |
| Keep a standalone dashboard current | `uv run ge --db /path/to/engine.db watch --out /path/to/site` |

Read [docs/OPERATIONS.md](docs/OPERATIONS.md) before operating on real work. Use `work`, `lifecycle`, `learning`, `intelligence` and `governance` interfaces. Never write SQL against the database directly.

## Hard rules

1. Never compute a statistic yourself. Use `stats.py`; never restate a number the engine did not produce.
2. Never bypass authorization. Every side effect goes through `governance.execute` with a unique idempotency key. A hold is not an error to work around.
3. A routing `allow` is not proof of execution. Recheck authorization at execution and log the resulting side effect.
4. Never edit a locked plan. A material design change needs a new experiment.
5. Never call a result validated unless `learning.record` says so. Invalid and inconclusive results stay labeled as such.
6. Never invent data, costs, owners or outcomes. Unknown is “unknown”. Label records real, simulated or demo.
7. Every real task, material decision and experiment has one accountable owner and project ID. Include an initiative ID when applicable.
8. The browser form can create records and route checks; it cannot launch tests, spend money, publish, or send messages.
9. Do not call a pre-launch strategic stop a failed experiment. Record the choice as a decision and do not create run/results/learning for a test that never began.
10. Runtime databases and generated dashboards are local private data. Never commit them, credentials, customer/prospect records, or sensitive personal data to this public code repository.

## Before finishing code changes

Run `make lint && make test`. If you changed `stats.py`, add an independent statsmodels/SciPy check in `tests/test_stats.py`.
