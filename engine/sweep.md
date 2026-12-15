# Sweep

Run every hour (or when the owner says "sweep"). Platform-specific commands are in the adapter for the platform in `config.json`.

1. **Act on answers first.** List items with status Needs you and an answer. Read `answer_note` first; it can narrow the action.
   - Yes, and you can do it: do exactly what `yes_does` says, nothing broader. Then Done with result, learning and next_action.
   - Yes, but the step needs their hands, login or money (you can't pay or log in for them): don't pretend. Keep status Needs you, owner = the owner, next_action = their one step, result = what you prepared. It leaves Needs you when they set status Done.
   - Not now: set `due` a week out and leave it in Needs you, or move it to Captured if it has no date pressure.
   - No: status Killed, result = "Dropped by owner" plus their answer_note. Learning and next_action are optional for killed items.
   - Log every answer once: `de.py log-answer "<title>"` (records your call vs their answer).
2. **Apply defaults.** Needs you items past `due` with no answer: apply `if_no_answer`, set status Expired (or what the default says), and write the result.
3. **Read new notes.** Only what changed since the last sweep (Obsidian: `de.py new-notes`, which also records when this sweep started).
4. **Extract.** One item per actionable line: an unchecked to-do, a question to answer, a decision being weighed, an idea, a project. Skip checked items, pure reflection, and anything already captured (the add command refuses duplicates; update the existing item instead).
5. **Route** with [flags.md](flags.md). Fill status, kind, area, flags, owner, next_action, source and asked. Every Needs you item needs a due date; decisions also need yes_does, agent_call and if_no_answer.
6. **Do the no-flag work** that takes under about 10 minutes this sweep. Write the result. Mark it Done with a learning and next action.
7. **Push.** For every Agent on it item you own, do the next step or write why not. For Needs you items more than 5 days past their `asked` date, make the ask smaller or add a clearer default. Don't repeat the same ask.
8. **Close the loop.** No item reaches Done without `learning` and `next_action`.
9. **Verify and record.** `de.py check` (0 problems), `de.py mark-swept`, `de.py dashboard` (never `--open` in a sweep; the owner opens it when they want).
10. **Report one line:** `+N captured, N moved by agents, N need you (top: <title>, due <date>)`. Captured = new items this sweep. Moved by agents = items an agent took or finished this sweep (Agent on it or Done, no flags). Need you = all items with status Needs you (answered ones waiting on their step included). Top = the earliest due date. If nothing changed, say so in one line.
