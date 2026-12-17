# Case study: guided setup for new workspaces

> **Data label: simulated.** This case runs on a fictional product with a seeded simulator whose true effect is known (+2.8 pp). It shows how the engine works; it is not a business result. A real case study replaces this page once a real experiment closes.

## Why

Objective: grow activated workspaces (a new workspace sends its first invoice within 7 days). Three signals pointed at setup: 62% of new workspaces never create a client record; the top support theme is "how do I send my first invoice". Baseline activation: 20%.

## What was prioritized, and why

| Opportunity | Score | Band |
|---|---|---|
| Guided setup for new workspaces | 82.0 | priority |
| Annual-plan nudge on pricing | 62.0 | strengthen evidence |
| Onboarding copy polish | 49.0 | deprioritize |

Weights are the spec's starting weights, labeled uncalibrated.

## Design (locked before data)

- Hypothesis: a 3-step setup checklist raises 7-day activation by at least 2 pp, because it removes the blank-page problem before the first invoice.
- Randomized by workspace, 50/50. Primary metric: activated within 7 days. Guardrail: support tickets per workspace, max +1 pp.
- 6,510 per arm (pooled two-proportion formula, α 5% two-sided, 80% power). 1,000 eligible a day + 7-day maturation → 21 days.
- Decision rule: ship if positive and at least +2 pp; otherwise keep control.
- Decision quality before launch: passed (weakest dimension: alternatives, 3/5).
- Pre-launch forecast by the research agent: 65% chance of a positive result.

## Governance

Launched inside an envelope the growth lead granted once (in-app experiments, 30 days, no spend). A retried launch with the same key was replayed, not repeated.

## Result

| Arm | Assigned | Activated | Rate |
|---|---|---|---|
| Control | 6,510 | 1,275 | 19.6% |
| Checklist | 6,510 | 1,503 | 23.1% |

Difference +3.50 pp, 95% CI [+2.10, +4.91] (Newcombe); relative lift +17.9% [+10.3%, +26.0%]; pooled z-test p = 1.1e-06. Sample ratio check passed. Guardrail held. Class: **positive**, practically significant.

The simulator's true effect was +2.8 pp; the interval covers it.

## Learning and what changed

- Validated learning: guided setup raises 7-day activation for new self-serve workspaces. Not tested on invited teammates; long-term retention unknown.
- Belief "guided setup lifts activation": 0.50 → 0.75.
- Decision: ship to 100% (quality passed before the outcome).
- Next experiment, generated from the learning and linked by ID: the checklist for invited teammates (proposed, 700 eligible a day).

## What didn't work, in the same eight weeks

- Annual-plan A/B was rejected at design: 800 per arm planned, 2,554 needed, 35% power. Re-scoped as a demand test, which cleared its bar (9.2%, CI [6.8%, 12.5%] vs 5%).
- The short welcome email test came back **invalid**: a logging bug dropped 10% of treatment assignments. The learning was operational: fix logging, add an SRM alert, rerun.
- Tooltip copy was **neutral**: 80,000 users ruled out anything beyond ±1 pp. Copy polish was stopped and the belief that copy moves activation fell to 0.25.
- An urgent trial-expiry email was stopped by its unsubscribe guardrail on day 3.

## Provenance

objective → opportunity → hypothesis → experiment → learning → next hypothesis → next experiment, every link stored in `evidence_links`. Run `make demo` to regenerate it.
