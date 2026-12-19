# Growth R&D Engine: agent instructions

Use this engine for CBO and other personal projects. GitHub is the code and change-history home. Heptabase is an approved capture and research surface; AI agents can also originate initiatives, hypotheses and experiment plans. The selected SQLite database is the engine's execution and measurement record. Whenever an agent creates or updates a structured record in Heptabase, it must sync that record into SQLite through the CLI before considering the work logged.

## How you take part

| Need | Do |
|---|---|
| Open the live, read-only dashboard | `uv run ge --db /path/to/engine.db app` |
| Sync a Heptabase initiative/project | `uv run ge --db /path/to/engine.db sync-inbox < initiative.json` |
| Propose a hypothesis | `uv run ge --db /path/to/engine.db propose-hypothesis < hypothesis.json` |
| Check an action before proposing it | `uv run ge --db /path/to/engine.db authorize < action.json` |
| Size a test | `uv run ge power --baseline 0.2 --mde 0.02` |
| Analyze results | `uv run ge analyze < analysis.json` |
| See the seeded example | `make demo`, then open `site/index.html` |
| Register a real experiment | `uv run ge --db /path/to/engine.db create-experiment < experiment.json` |
| Record a material decision | `uv run ge --db /path/to/engine.db record-decision < decision.json` |
| Keep a standalone dashboard current | `uv run ge --db /path/to/engine.db watch --out /path/to/site` |

Read [docs/OPERATIONS.md](docs/OPERATIONS.md) before operating on real work. Use `work`, `lifecycle`, `learning`, `intelligence` and `governance` interfaces. Never write SQL against the database directly. The dashboard is read-only; do not add manual experiment or initiative capture forms to it.

## Capture and sync protocol

1. Capture ideas, initiatives, evidence notes and draft hypotheses in Heptabase, or originate them as the Growth R&D agent.
2. Promote a hypothesis with `ge propose-hypothesis`; promote its preregistered test with `ge create-experiment`. Use `data_label: "real"`, the owning project, an initiative/campaign ID when applicable, and the accountable owner. A `create-experiment` payload may include `project` and `campaign` objects for idempotent upsert.
3. For a Heptabase initiative, sync its project and campaign using `ge sync-inbox` with a stable campaign ID and an empty `items` array. Keep the Heptabase card URL in `source_ref`.
4. Copy each returned engine ID back onto the originating Heptabase card. Before creating anything, check that card for an engine ID; update the linked engine record instead of creating a duplicate.
5. The dashboard refreshes from the shared SQLite database. Never mark a proposed test running or fabricate results just to make it appear active.

## Hard rules

1. Never compute a statistic yourself. Use `stats.py`; never restate a number the engine did not produce.
2. Never bypass authorization. Every side effect goes through `governance.execute` with a unique idempotency key. A hold is not an error to work around.
3. A routing `allow` is not proof of execution. Recheck authorization at execution and log the resulting side effect.
4. Never edit a locked plan. A material design change needs a new experiment.
5. Never call a result validated unless `learning.record` says so. Invalid and inconclusive results stay labeled as such.
6. Never invent data, costs, owners or outcomes. Unknown is “unknown”. Label records real, simulated or demo.
7. Every real task, material decision and experiment has one accountable owner and project ID. Include an initiative ID when applicable.
8. The browser app is a read-only dashboard. Capture records through Heptabase/agent workflows and the typed CLI. It cannot launch tests, spend money, publish, or send messages.
9. Do not call a pre-launch strategic stop a failed experiment. Record the choice as a decision and do not create run/results/learning for a test that never began.
10. Runtime databases and generated dashboards are local private data. Never commit them, credentials, customer/prospect records, or sensitive personal data to this public code repository.

## Before finishing code changes

Run `make lint && make test`. If you changed `stats.py`, add an independent statsmodels/SciPy check in `tests/test_stats.py`.
