# Growth R&D Engine v2

V2 turns the current decision-and-learning prototype into a dependable, reusable operating system for growth work. The first build uses a fictional company and simulated integrations. It must exercise the complete workflow without presenting simulated outcomes as business evidence.

## Product outcome

A founder or growth operator can move from company context to a decision-ready experiment, authorize bounded work, execute it through a company-specific connector, evaluate the collected evidence, and carry the resulting learning into the next decision.

`observe → hypothesize → prioritize → design → authorize → execute → evaluate → learn → repeat`

## First test company

Use **Ledgerly**, the fictional B2B invoicing app already used by the repository's demo. Its initial activation experiment is the reference scenario:

- Baseline activation: 20% of eligible accounts send their first invoice within the measurement window.
- Planned detectable effect: +2 percentage points, with 80% power and 5% two-sided significance.
- Existing demo's planning assumptions: 6,510 accounts per arm, 1,000 eligible accounts per day, and a 7-day outcome maturation period.
- The demo simulator also has known-effect, null, invalid-tracking, and guardrail scenarios.

These values are fixtures for engineering. They are not observations from a real company and must always carry a `simulated` or `demo` label.

## Build rule

Build and operate one complete vertical slice before adding more channels or agents. Every step must have a persisted state, an owner, a tenant/workspace scope, provenance, and an observable outcome. LLMs propose and interpret; validated contracts and deterministic domain code control state, statistics, authorization, and side effects.

## Read next

- [Architecture](ARCHITECTURE.md)
- [Mock company and fixture contract](MOCK_COMPANY.md)
- [Build sequence and acceptance gates](BUILD_PLAN.md)
