# Growth R&D Engine

An experimentation engine optimized for decision and learning velocity. It grew out of the Make More Decisions Engine, whose original version is tagged [`v0.1-make-more-decisions`](../../tree/v0.1-make-more-decisions).

Agents propose and synthesize. Deterministic code validates, authorizes, calculates and enforces. Humans govern material risk.

```
signals → hypothesis → prioritize → validate design → authorize → execute → evaluate
        → record learning → update belief → propose the next experiment
```

![Overview](docs/img/overview.png)

## Run it (2 minutes)

Needs Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
make setup   # uv sync
make test    # 52 tests; the statistics are checked against statsmodels and SciPy
make demo    # one full loop on a fictional product, then the dashboard in site/
open site/index.html
```

`make demo` replays eight weeks of a fictional B2B invoicing app ("Ledgerly"). Outcome data comes from a seeded simulator with a known true effect, so you can check the engine's calls against the truth. Every record is labeled `real`, `simulated` or `demo`; nothing in the demo is a real business result.

For an ongoing local workspace, run the browser app from the repository root:

```bash
uv run ge app
# open http://127.0.0.1:8765
```

The app binds to loopback only and uses `var/engine.db` by default. Capture a signal, score it into an opportunity, create a discovery/validation/optimization experiment, validate the preregistration, authorize a local run, enter evidence, evaluate it and record the learning and decision. A real-only portfolio dashboard is rebuilt from SQLite as it is viewed and after every saved record. Launch marks a record running; it does not publish, spend, contact customers, or integrate with a channel. Stop the app with Ctrl-C. For a separate database, use `uv run ge --db /absolute/path/engine.db app`. Runtime databases and generated pages are git-ignored; never commit them.

GitHub is the code and change-history home for this engine. SQLite is the operating record for projects, initiatives, tasks, decisions, experiment plans, results and learnings in this personal deployment. Heptabase can remain a reference library, but it is no longer required for day-to-day capture. See [docs/OPERATIONS.md](docs/OPERATIONS.md) for the workflow and agent rules. The dashboard is local to the machine running `ge app`; remote access or Vercel deployment needs a separate authenticated backend and is not enabled by this app.

## What the demo shows

| Step | What happens | Where the code decides |
|---|---|---|
| Prioritize | Three opportunities scored 82 / 62 / 49 on a transparent, uncalibrated rubric; value of information stated with its assumptions | `intelligence.py` |
| Validate design | Setup checklist: 6,510 per arm (pooled method, stated), 21 days at 1,000 eligible a day incl. 7-day maturation. Annual-plan A/B rejected: 800 per arm planned, 2,554 needed, 35% power; re-scoped as a demand test | `stats.feasibility` |
| Authorize | Launch allowed inside a human-approved envelope (scope, budget cap, expiry); the same launch retried with the same key is replayed, not repeated. Day 43: the envelope has expired, so the engine holds a launch until a human renews it | `governance.authorize`, `execute` |
| Lock | The plan is hashed at launch; edits after that raise an error | `lifecycle._lock` |
| Evaluate | Positive: +3.50 pp, 95% CI [+2.10, +4.91], p = 1.1e-06. Invalid: a logging bug dropped 10% of treatment; the sample-ratio check (p = 5.1e-09) classifies it invalid, not inconclusive. Neutral: 80,000 users rule out anything beyond ±1 pp | `stats.analyze` |
| Stop | An urgent email raises unsubscribes by 1.29 pp against a 0.5 pp limit; the engine stops it and rolls back to control | `lifecycle.check_guardrails` |
| Learn | Only valid, informative results from causal or demand tests count as validated learning. Discovery interviews stay directional | `learning.record` |
| Update belief | "Guided setup lifts activation" 0.50 → 0.75; "copy changes move activation" 0.50 → 0.25 | `learning.update_belief` |
| Next experiment | The validated learning seeds the next hypothesis (invited teammates); the trail is linked by IDs from objective to next experiment | `learning.next_hypothesis`, `provenance` |
| Govern | Spend without an envelope: held. Personal data: denied. Unknown action: held. $200 of a $300 cap spent, a $150 request denied, revoked envelope: held | `governance.py` |

## Proof the statistics behave

Seeded simulations where the true effect is known (`make sim`):

| Study | Runs | Result | Expected |
|---|---|---|---|
| A/A false-positive rate | 1,000 | 4.6% [3.5%, 6.1%] | 5% |
| Power at the planned MDE (+2 pp at 6,510 per arm) | 1,000 | 79.9% [77.3%, 82.3%] | 80% |
| Sample-ratio mismatch caught (p < 0.001) | 200 each | 3% loss: 5%; 5% loss: 39%; 10% loss: 99.5%; false alarms 0% | a curve, not a promise |
| Peeking: 10 looks, stop at first p < 0.05 | 1,000 | 22.2% false positives | well above 5%: why interim reads are not decision-grade |

The SRM curve is the honest finding: at this sample size a strict threshold misses small assignment losses. See [docs/METHODS.md](docs/METHODS.md).

## Agent evaluation

100 simulated "ship after an A/B test?" cases with true effects of −2, 0, +1 and +2.5 points (MDE 2). Scored against the truth, not against agreement:

| Evaluator | Accuracy [95% CI] | False ships | Autonomy earned |
|---|---|---|---|
| Naive ("treatment looks higher, ship it") | 68% [58%, 76%] | 31 | L2 shadow |
| Engine rules (preregistered test + practical threshold) | 91% [84%, 95%] | 4 | L2 shadow: lower bound 84% < 90% |

Autonomy is earned from the lower bound of accuracy, per decision type. One severe error (shipping a harmful change) caps an evaluator at L1. LLM predictions can be recorded to a file and scored the same way, so CI never calls a model (`ge eval --predictions`).

## What's built, tested, simulated, planned

| Capability | Status |
|---|---|
| SQLite system of record, versioned migration, foreign keys | built, tested |
| Typed contracts at every agent → engine boundary (Pydantic) | built, tested |
| Experiment state machine (proposed → … → closed, blocked, failed) | built, tested |
| Authorization at execution: policy version, tiers, envelopes, budget ledger, expiry, revocation, deny-unknown | built, tested |
| Idempotent execution log (completed actions replay; held actions re-authorize) | built, tested |
| Preregistration locked by content hash | built, tested |
| Power, feasibility, duration, maturation; underpowered designs rejected | built, tested vs statsmodels |
| Two-arm binary analysis: Newcombe CI, z or Fisher, relative lift, TOST equivalence, five result classes | built, tested vs statsmodels/SciPy |
| Evidence modes: discovery, validation, optimization | built, tested |
| Opportunity score, value of information, pre-outcome decision quality | built, tested; weights uncalibrated |
| Learning records, belief registry, adaptive next hypothesis, provenance | built, tested |
| Agent eval with ground truth, autonomy gating | built, tested on simulated cases |
| Versioned metric dictionary, 6-page dashboard, SQLite watcher and local capture app | built |
| Project/initiative registry, owned tasks, decisions, experiment drafts and policy routing | built; local SQLite system of record |
| GitHub issue/Project synchronization | not built; GitHub currently versions engine code, not runtime work records |
| Real experiments | **planned**: none closed yet. Commercial impact shows "not measured" until one does |
| Human time saved | **planned**: needs a measured manual baseline |
| CI (GitHub Actions) | config written, not yet run |

## Layout

```
decisions_engine/
  contracts.py     typed agent proposals (Pydantic)
  db.py            SQLite, migrations, events, evidence links, clock
  governance.py    policy, tiers, envelopes, ledger, authorize(), execute()
  lifecycle.py     state machine, feasibility gate, plan lock, evaluation, guardrails
  stats.py         power, intervals, tests, validity, result classes, Brier
  learning.py      learnings, beliefs, next hypothesis, provenance
  intelligence.py  opportunity score, VOI, decision quality
  evals.py         ground-truth agent evaluation, autonomy levels
  metrics.py       versioned metric dictionary
  work.py          projects, campaigns, owned inbox-work mirror
  sim.py           A/A, power, SRM and peeking simulations
  site.py          static dashboard
  demo.py          the end-to-end run
  cli.py           `ge` command
docs/              ARCHITECTURE, OPERATIONS, METHODS, METRICS, case study, walkthrough
```

Deliberately not built: multi-tenancy, a warehouse, Kubernetes, microservices, a feature-flag platform. SQLite keeps it one command to run; the SQL is portable to Postgres.

## License

MIT. Created by [Oleena Mak](https://oleenamak.ca).
