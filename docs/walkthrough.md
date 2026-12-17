# Walkthrough script (3 to 5 minutes)

For a screen recording. Times are targets.

**0:00 Problem (20 s).** "Most teams measure experiment velocity by how many tests they launch. That rewards activity. This engine measures validated learning per week, and it lets agents move fast without letting them spend, ship or claim things they shouldn't."

**0:20 The loop (30 s).** README diagram. "Agents propose. Code validates, authorizes, calculates and enforces. Humans govern material risk."

**0:50 Run it (20 s).** Terminal: `make test`, `make demo`. Point at the printed log: feasibility, launch, replayed retry, results, belief update, next hypothesis.

**1:10 Overview page (40 s).** North star card next to quality and error rates. Heatmap counts decisions only, not tasks. Commercial impact says "not measured": it never invents numbers.

**1:50 One experiment (60 s).** Setup checklist page: locked plan with its hash, feasibility, the CI plot against the MDE, validity checks, the learning, the audit trail.

**2:50 Where it says no (40 s).** Experiments page: the underpowered design that was rejected, the invalid result from a sample-ratio mismatch, the neutral result that killed a line of work. Decisions page: held and denied actions with the policy version.

**3:30 Proof (40 s).** Statistical self-checks: A/A at 4.6%, power at 79.9%, the SRM detection curve, peeking at 22%. Agents page: naive evaluator 68% vs engine rules 91%, autonomy still L2 because the lower bound is under 90%.

**4:10 Close (20 s).** "Everything here is simulated and labeled so. The next step is a real experiment on my own public work, preregistered in this engine."
