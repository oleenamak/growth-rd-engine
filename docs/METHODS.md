# Methods

The statistical and decision choices, why they were made, and their limits. Version: `stats-1.0` (stored on every analysis).

## Evidence modes

Each experiment declares its mode before launch. The mode limits the claim the engine will make.

| Mode | Question | Claim allowed | Counts as validated learning |
|---|---|---|---|
| Discovery | What might matter? (interviews, logs) | directional | no |
| Validation | Is there enough demand? (single-arm rate vs a preset bar) | demand | yes, if the interval clears or misses the bar |
| Optimization | Does X cause a change in Y? (randomized two-arm test) | causal | yes, if valid and informative |

## Design and feasibility

- **Sample size**: two-sided test of two proportions. The method is stated on every plan: `pooled` (default, the textbook formula), `unpooled`, or `arcsine` (Cohen's h, what statsmodels uses). Spec fixture, baseline 20%, +2 pp, 80% power, α 5%: 6,510 / 6,507 / 6,508 per arm, rounded up. Unequal allocation is supported.
- **Duration** = total sample / daily eligible + outcome maturation (a 7-day activation metric can't be read on day 1).
- **Rejection**: a design is rejected when planned n is below required n (achieved power is reported) or duration exceeds the plan's maximum. The rejection suggests a validation test instead.

## Preregistration

At launch the plan (hypothesis, population, unit, arms, metric, baseline, MDE, α, power, method, stopping and decision rules, guardrails) is serialized and hashed with SHA-256. After that, `update_plan` raises `LockedPlanError`. Changing the plan means a new experiment.

## Analysis (two-arm, binary outcome)

| Quantity | Method | Why |
|---|---|---|
| Arm rates | Wilson score interval | good coverage near 0 and 1 |
| Difference | Newcombe hybrid score interval | better coverage than Wald at small n and extreme rates |
| Relative lift | log risk ratio interval, +0.5 correction on zero counts | lift is how stakeholders read results |
| Test | pooled z-test; Fisher's exact when any expected cell is under 5 | z is standard at scale; Fisher is exact for small counts |
| Equivalence | two one-sided tests via the 90% interval inside ±margin (margin preset; defaults to the MDE) | separates "no effect that matters" from "we can't tell" |

All of these are checked against statsmodels and SciPy in `tests/test_stats.py`, including 0/n and n/n arms.

## Validity before effect

Validity is checked first. A failed check makes the result **invalid**, never "inconclusive".

- **Sample-ratio mismatch**: chi-square goodness of fit to the planned split; p < 0.001 → invalid. The threshold is strict to keep false alarms near zero. Simulated detection at 6,510 per arm: 3% loss caught 5% of the time, 5% loss 39%, 10% loss 99.5%. A passing SRM check is not proof of clean assignment at small losses.
- **Tracking**: no negative counts; exposed ≤ assigned; conversions ≤ exposed.
- **Peeking**: under a fixed-horizon plan, any read before the planned n is stored as an interim look, not decision-grade, and does not move the state. Simulated: stopping at the first of 10 looks with p < 0.05 gives 22% false positives instead of 5%. Sequential designs are not implemented.

## Result classes

| Class | Rule |
|---|---|
| positive | valid, significant, in the hypothesized direction |
| negative | valid, significant, against it |
| neutral | valid, not significant, and the 90% interval sits inside ±margin: the effect is too small to matter |
| inconclusive | valid, not significant, interval too wide to rule out an effect that matters |
| invalid | a validity check failed |

A guardrail breach adds "do not ship" to any class. While running, a guardrail breach stops the experiment (stopping is always authorized).

## Learning and beliefs

- A learning needs a decision-grade analysis. Invalid results become **operational** learnings (fix the pipeline); discovery stays directional.
- Belief confidence moves by a documented rule: causal evidence moves it half of the remaining distance toward 1 (supports) or 0 (contradicts); demand evidence 0.3; directional 0. This is subjective confidence, not a Bayesian posterior.

## Decision intelligence

- **Opportunity score**: weighted 0-5 ratings (strategic alignment 20%, commercial upside 25%, evidence 15%, learning value 20%, speed to signal 10%, resource efficiency 10%), banded at 80 / 65 / 50. Starting weights, labeled uncalibrated until outcomes exist to fit them. Risk is scored separately (governance), so a valuable idea can still be held for risk.
- **Value of information**: investment at risk × P(failure) × P(test detects it) − test cost. It leaves out false positives, missed upside, delay and alternatives; the output says so.
- **Decision quality**: framing, alternatives, information, trade-offs, reasoning, commitment, each 1-5 with anchors. Weakest link: every dimension must reach 3. Scoring after the outcome is known is rejected, to keep hindsight out.

## Agent evaluation

Agreement with a human is not correctness. The engine evaluates on cases where the truth is known (simulated effects), reports accuracy with a Wilson interval, false ships, severe errors (shipping a harmful change) and Brier score on stated probabilities. Autonomy:

- **L1 recommend** after any severe error.
- **L2 shadow** until n ≥ 20 and the accuracy lower bound reaches 90%.
- **L3 bounded execution** above that, still inside envelopes.

## Limits

- Binary outcomes only. Continuous metrics (revenue per user), CUPED variance reduction, multiple-arm corrections and sequential testing are not implemented.
- Simulated data proves the engine's behavior, not any business effect.
- Real traffic on a personal project is small; most real results will be directional or inconclusive, and the dashboard will say so.
