# Learn the owner

The engine gets better by comparing what you would have picked with what the owner picked.

## Every answer

`de.py log-answer "<title>"` appends a row to `decision-log.md`: date, item, kind, area, flags, your call, their answer, match.

## Weekly review (when asked, or Fridays)

1. Run `de.py stats`. Report: decisions made (owner vs agents), % of items that never needed them, shipped, learning → next action rate, and match rate overall and by flag.
2. Name the patterns, each backed by at least 3 answers: what they always approve, what they always park, which flags you misjudge, which asks sit untouched (wrong ask, or not really theirs).
3. Write the durable patterns at the bottom of this file under "Patterns" so every future sweep uses them.

## Earning a call

When your call matched theirs **5 times in a row** for one kind of decision that has **no money and no can't-undo flag**, create a Needs you item: "Let agents decide <kind> from now on?" with yes_does = "add this rule to engine/learn.md Patterns". Only after a Yes do you stop asking for that kind. Never widen your permissions any other way.

## Patterns

(none yet)
