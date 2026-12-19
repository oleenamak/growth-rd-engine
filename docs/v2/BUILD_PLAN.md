# V2 build sequence

Build one reliable slice at a time. Each gate is reviewable before expanding scope.

## Gate 0 — Architecture baseline

- [x] State what v2 owns and what company systems own.
- [x] Select Ledgerly as a synthetic reference company.
- [x] Define the first workflow and simulated failure scenarios.
- [ ] Decide deployment and identity model with the first workflow in view.
- [ ] Turn open architecture decisions into explicit records before implementation choices become assumptions.

## Gate 1 — Canonical contracts and tenant scope

Implement versioned contracts for tenant/workspace, company context, source evidence, hypothesis, experiment, approval, action, result, learning, and audit event. Add tenant context to every persisted record and job. Make provenance and data labels required, not optional metadata.

**Acceptance:** missing tenant context is rejected; fixture imports are repeatable; retries do not duplicate source records; simulated and demo records cannot be mistaken for real evidence.

## Gate 2 — Synthetic company and adapters

Build a seeded Ledgerly fixture generator, a read-only source adapter, and a sandbox execution adapter. Add a second source mapping with different field/event names against the same canonical contract.

**Acceptance:** same seed produces same fixture and known truth; adapter contract failures are visible; execution simulation requires no real credentials and cannot reach a live destination.

## Gate 3 — End-to-end workflow

Persist the complete lifecycle from opportunity proposal through evaluation and the next decision. Add approval wait/resume, authorization recheck at execution, idempotency, retries, cancellation, and reconciliation for an ambiguous result.

**Acceptance:** the scenarios in [MOCK_COMPANY.md](MOCK_COMPANY.md) resolve to the expected durable states after injected failures and process restarts.

## Gate 4 — Operator surface and observability

Provide an authenticated review surface for pending approvals, active/held/failed runs, audit trails, connector health, and evidence provenance. Instrument the workflow with tenant-aware traces, logs, and operational metrics.

**Acceptance:** an operator can locate any run, see what happened and why, and safely retry or stop eligible work.

## Gate 5 — Production pilot readiness

Only after a real company and its systems are available: map their data, review scopes and retention, configure secrets, run read-only shadow mode, reconcile results, and enable a narrow approved action envelope.

**Acceptance:** explicitly defined by that company's data owner and operator; simulated behavior alone cannot pass this gate.

## Sequencing rule

Do not add more autonomous agents or channel integrations to compensate for missing contracts, state recovery, or operator visibility. Expand only after the prior gate is demonstrated.
