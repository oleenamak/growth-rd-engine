# Architecture

One Python package, one SQLite file, one generated static site. No server is needed to run or review it.

```mermaid
flowchart LR
  subgraph Agents [Agents: propose and synthesize]
    A1[Research agent] -->|HypothesisProposal JSON| C
    A2[Analyst agent] -->|LearningProposal JSON| C
  end
  C[contracts.py<br>Pydantic validation] --> L
  subgraph Engine [Deterministic code: validate, authorize, calculate, enforce]
    L[lifecycle.py<br>state machine] --> S[stats.py<br>power, analysis, validity]
    L --> G[governance.py<br>authorize at execution]
    G --> X[(executions<br>idempotency keys)]
    L --> LR[learning.py<br>learnings, beliefs, next hypothesis]
    I[intelligence.py<br>opportunity, VOI, quality] --> L
  end
  H[Human] -->|envelopes, approvals, revocation| G
  Engine --> DB[(SQLite<br>27 tables)]
  DB --> M[metrics.py<br>versioned definitions] --> W[site.py<br>6-page dashboard]
  DB --> E[evals.py<br>ground-truth evals] --> W
```

## Division of labor

| Who | Does | Never does |
|---|---|---|
| Agents | propose hypotheses, designs, learnings and forecasts as JSON | write to the database directly, compute statistics, authorize actions |
| Code | validates contracts, checks feasibility, locks plans, authorizes at execution, runs the statistics, classifies results, enforces state transitions, computes metrics | decide strategy |
| Humans | grant and revoke envelopes, approve held actions, resolve material decisions | need to re-approve inside an envelope |

## Lifecycle

```
proposed → validated → authorized → running → completed | stopped → evaluated → closed
any non-terminal state → blocked (waiting on a human or a fix) or failed
```

Transitions are enforced in `lifecycle.TRANSITIONS`; every transition writes an event with its actor. Results can only be recorded for a launched experiment.

## Authorization at execution time

`governance.execute(key, action, fn)`:

1. A completed action (`done` or `failed`) with the same key is replayed, never repeated.
2. Otherwise `authorize()` decides now, against the current policy version: prohibited → deny; unknown → hold; spend without a covering envelope → hold; over the envelope's remaining budget → deny; tier 0 → allow; explicit approval or a covering, unexpired, unrevoked envelope → allow; else hold.
3. A held or denied action can be retried with the same key once a human acts; it is authorized again.
4. Spend is written to a ledger tied to the envelope, so caps hold across many actions.

Risk tiers score each action 0-2 on reversibility, exposure, money and impact, non-compensatory:

| Tier | Rule | Who acts |
|---|---|---|
| 0 | sum under 2 | agent, logged |
| 1 | sum 2-3, no 2s | agent (policy v1 allows only tier 0 without an envelope) |
| 2 | any 2 on exposure or money, or sum 4+ | agent inside a covering envelope, else a human approves |
| 3 | a 2 on reversibility or impact | a human, always |

An envelope caps exposure and money at 1 for actions inside its scope, which is how one human approval covers many small actions.

## Data model (SQLite, `migrations/0001_init.sql` and `0002_workspace_registry.sql`)

Projects → campaigns → opportunities, experiments, decisions and work items. The work-item table is an idempotent mirror of safe Heptabase Master Inbox fields (stable source ID, owner, status, ask and next action). The experiment lifecycle remains hypotheses → experiments → preregistrations, results and analyses → learnings → beliefs and belief_updates. Cross-cutting records include decisions, envelopes, approvals, executions, spend_ledger, policy_versions, agent_runs, forecasts, eval_cases, eval_results, sim_runs, evidence_links and events. Foreign keys are on. Engine outcomes remain labeled real / simulated / demo.

GitHub versions engine code. Heptabase is the human capture/research surface; the AI agent uses typed CLI commands to import approved initiative, hypothesis and experiment records into the selected private SQLite file. SQLite is the source of truth for executable experiment state, evidence, analyses, decisions and learning. The dashboard is read-only and does not sync runtime records to GitHub.

`evidence_links` connect any two records; `learning.provenance()` walks them back from any record to the objective.

## Time

`db.utcnow()` is the single clock. The demo sets it to replay an eight-week timeline, which is why latency and the heatmap show real durations; in normal use it is wall time (UTC).

## Dashboard refresh

`ge app` runs a standard-library HTTP server bound to loopback and serves the read-only dashboard in the repository's established overview design. The dashboard reloads every 15 seconds and is rebuilt from SQLite whenever a page is requested, so CLI/agent imports appear automatically. Heptabase is a capture surface; the AI agent uses typed CLI commands to sync initiatives, hypotheses and experiments into SQLite. `ge watch` remains available for standalone static pages. This local service does not deploy to Vercel or expose a remote API. A hosted version would need an authenticated backend and private persistent database; a static frontend cannot safely contain credentials or private records.

## Why not more infrastructure

| Spec suggestion | Here | Reason |
|---|---|---|
| Postgres / Supabase | SQLite, portable SQL | a reviewer runs it with no account |
| Workflow engine | idempotency keys + execution log | the requirement is "no duplicate action on retry" |
| Tracing service | `agent_runs` table | same fields, no extra service |
| Next.js | static HTML generated from the database | opens from a file; nothing to build |
| Feature-flag platform | none | out of scope for the MVP |
