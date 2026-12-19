# V2 mock company: Ledgerly

## Purpose

Ledgerly is a fictional B2B invoicing product used to develop v2 without access to a real company's systems or customer data. Reuse the existing demo's business scenario and seeded simulator, then extend them to exercise tenant boundaries, connector contracts, workflow recovery, and auditability.

Every fixture, event, result, and dashboard view generated from this company must be labeled `simulated` or `demo`. Never describe it as a real customer result or use it to claim commercial impact.

## Reference experiment

**Objective:** Increase the share of newly activated eligible accounts that reach the first-value event: sending a first invoice.

**Hypothesis:** Guided setup increases first-invoice activation by making the next useful action clearer.

**Design fixture:** 20% baseline, +2 percentage point minimum detectable effect, 80% power, 5% two-sided significance, equal allocation, and a 7-day maturation window. The existing demo estimates 6,510 accounts per arm and 21 days at 1,000 eligible accounts per day including maturation.

The simulation must distinguish at least these cases:

1. Positive effect with a known true effect.
2. No meaningful effect.
3. Harmful effect.
4. Invalid assignment or tracking (including sample-ratio mismatch).
5. Guardrail breach that stops the run.
6. Adapter timeout after a destination action, followed by safe retry/reconciliation.
7. Approval expires or is revoked before the action executes.
8. Duplicate event delivery and duplicate execution request.

These are engineering scenarios, not assumptions about actual market performance.

## Fixture data boundary

Generate records deterministically from a seed. Keep source facts, generated records, and known simulation truth separate:

- **Company profile:** product, business model, objective, measurement definitions, allowed markets, and fictional owners.
- **Product event stream:** pseudonymous account ID, event name, event time, market/cohort attributes, and schema version.
- **Experiment assignment:** experiment ID, unit ID, variant, assignment time, and assignment source.
- **Exposure and outcome:** exposure event, first-invoice event, observation window, and maturation status.
- **Guardrail metrics:** valid synthetic counts with explicit definitions and limits.
- **Execution history:** requested action, idempotency key, adapter result, simulated destination ID, and retry/reconciliation history.
- **Ground truth:** true simulated effect and injected failure mode; available to the evaluator, never to the decision agent during a run.

Do not generate realistic personal names, emails, addresses, or credentials. Pseudonymous IDs are sufficient to exercise the workflow.

## Portability check

Create a second fixture configuration for the same canonical events using different source event names and field names. The workflow should produce the same canonical evidence and decision behavior after mapping, with a visible record of the mapping version. This checks the adapter/configuration boundary without claiming support for a real vendor integration.
