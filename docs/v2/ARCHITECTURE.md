# V2 architecture

Status: initial architecture baseline. This document is a working design; deployment and vendor choices remain open until the first vertical slice demonstrates the requirements.

## System boundary

The engine owns the decision workflow, canonical records, policy checks, experiment plans, evidence provenance, evaluation, and learning history. A company owns its source systems, customer data, channel accounts, and business-specific operating permissions.

The v2 interface between them is a set of explicit adapters. The experiment lifecycle and domain rules must not depend on a specific CRM, analytics warehouse, messaging platform, or ad network.

## Runtime shape for the first release

Start with a modular application and a separate background worker, backed by PostgreSQL:

- **API and operator surface:** authenticated company/workspace context, review and approval actions, run status, and audit history.
- **Domain modules:** retain clear boundaries for context, intelligence, experiment design, governance, execution, evaluation, learning, and measurement.
- **Worker:** runs long-lived and retryable workflow steps; human approval is a persisted wait state, not a process held open in memory.
- **PostgreSQL:** canonical operational record for tenant-scoped objects, workflow state, audit events, connector metadata, and an outbox.
- **Adapters:** read data or execute an approved action through a capability-checked contract.
- **Model providers:** interchangeable proposal/synthesis clients behind a narrow interface. Model output is untrusted input and must pass typed validation.

Keep this as a modular monolith until a measured operational need justifies splitting a boundary into a service. The current local SQLite implementation remains a prototype and demo mode; it is not the hosted production data boundary.

## Workflow and reliability

Persist each lifecycle transition and the actor or system rule that caused it. A worker may retry transient failures, but a retry must not create a duplicate external action. Every execution request carries a stable idempotency key and a correlation ID. The adapter records the destination's operation ID when available and supports reconciliation after ambiguous timeouts.

Write a domain change and its outbox event in the same database transaction. A dispatcher delivers committed events to workers and downstream consumers; consumers are idempotent. If a channel does not support idempotency, the adapter must define a safe reconciliation procedure before that capability can be enabled.

Use bounded retries with backoff for transient errors, classify permanent failures, expose held/failed runs to an operator, and support cancellation or compensating actions where the destination permits them. Never represent an attempted action as successful until its result is confirmed.

A dedicated durable workflow service such as Temporal is a candidate, not an assumption. Revisit it after measuring pause/resume, retry, cancellation, replay, and operations needs in the first workflow.

## Company portability

Represent connector behavior as capabilities, not vendor names. An adapter declares the operations it supports (for example, read aggregate events, create a draft campaign, launch an approved campaign, pause a campaign, or fetch results). The engine checks the capability and the tenant's granted scope before proposing or executing that operation.

Use a canonical, versioned event and metric contract. Each company maps source fields and event names to that contract in a versioned configuration. Preserve source references and transformation versions so a decision can be reconstructed from the evidence available at the time.

First implement deterministic fixture adapters. Then add one real-world adapter only when a company system and its permissions are available. A second fixture adapter with different source naming should prove that mappings, not core logic, vary by company.

## Tenant and data isolation

Every company-owned record and background job is scoped to a tenant/workspace. Tenant context comes from authenticated identity and is passed explicitly into repositories, workers, adapters, audit events, and telemetry. Reject missing context; do not infer a default tenant.

For a shared database, use tenant-scoped repository methods and PostgreSQL row-level security as defense in depth. Test isolation for reads, writes, jobs, exports, and evidence links. Keep connector credentials outside ordinary business tables, encrypted and accessed through a secrets manager. Give each connector only the scopes needed for declared capabilities.

Store only the data needed to make and audit growth decisions. Prefer aggregates and pseudonymous experiment identifiers; keep raw customer-level PII in the company's source systems unless a specific approved use requires it.

## AI and control boundaries

- Models may retrieve approved context, propose hypotheses/designs, and summarize already-computed results.
- Contracts validate every model proposal; model output cannot write directly to the database.
- Deterministic code owns state transitions, feasibility, statistical calculations, policy decisions, budgets, and action verification.
- Human review is required by policy for material or irreversible actions.
- Authorization is checked immediately before execution, against current policy, scopes, budget, and approval envelope.
- Simulation mode has no live credentials and cannot call real execution adapters.

## Observability and audit

Each workflow run has a durable run ID, tenant ID, workflow/version ID, initiating actor, trace/correlation ID, and links to its source evidence and external operations. Record structured logs, traces, and metrics without secrets or raw personal data.

Minimum operational views: runs by state and age; retry and failure counts by adapter; approval wait time; duplicate-action prevention; connector health; policy holds/denials; and full audit history for a decision or experiment. Product measures such as decision velocity and validated learning rate must be derived from persisted records and shown with denominators and time windows.

## Open decisions to resolve with the first vertical slice

1. Hosted shared control plane versus customer-hosted deployment.
2. Identity provider and tenant membership model.
3. Workflow service versus PostgreSQL-backed worker/outbox.
4. Initial deployment platform and secrets manager.
5. Data retention and deletion/export requirements.
6. First real connector pair after a design partner exists.
