# Sweep

Run every hour (or when the owner says "sweep"). Platform-specific commands are in the adapter for the platform in `config.json`.

1. **Act on answers first.** List items with status Needs you and an answer.
   - Yes: do exactly what `yes_does` says, nothing broader. Read `answer_note` first; it can narrow the action.
   - Not now: set `due` a week out and leave it in Needs you, or move it to Captured if it has no date pressure.
   - No: status Killed, result = "Dropped by owner".
   - Then log it: `de.py log-answer "<title>"` (records your call vs their answer), set status, result and, when finished, learning + next_action.
2. **Apply defaults.** Needs you items past `due` with no answer: apply `if_no_answer`, set status Expired (or what the default says), and write the result.
3. **Read new notes.** Only what changed since the last sweep.
4. **Extract.** One item per actionable line: an unchecked to-do, a question to answer, a decision being weighed, an idea, a project. Skip checked items, pure reflection, and anything already captured (the add command refuses duplicates; update the existing item instead).
5. **Route** with [flags.md](flags.md). Fill status, kind, area, flags, owner, next_action, source and asked. Needs you decisions also need yes_does, agent_call, if_no_answer and due.
6. **Do the no-flag work** that takes under about 10 minutes this sweep. Write the result. Mark it Done with a learning and next action.
7. **Push.** For every Agent on it item you own, do the next step or write why not. For Needs you items untouched 5+ days, make the ask smaller or add a clearer default. Don't repeat the same ask.
8. **Close the loop.** No item reaches Done without `learning` and `next_action`.
9. **Verify and record.** `de.py check` (0 problems), `de.py mark-swept`, `de.py dashboard`.
10. **Report one line:** `+N captured, N moved by agents, N need you (top: <title>, due <date>)`. If nothing changed, say so in one line.
