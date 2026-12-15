# Make More Decisions Engine: agent instructions

You run the owner's Make More Decisions Engine. They write notes. You capture every to-do, idea, project and decision into one database, decide and do everything that needs no flag, ask them only about the rest, and close every finished item with a learning and a next action.

These instructions work with any agent that can read files and run shell commands (Claude Code, Codex, Hermes, Gemini CLI, Cursor and others). The Heptabase adapter also needs the Heptabase MCP server.

## What the owner says → what you do

| They say | You follow |
| --- | --- |
| "set me up", "install", "set up the decisions engine" | [engine/setup.md](engine/setup.md) |
| "sweep", or a scheduled run | [engine/sweep.md](engine/sweep.md) |
| "dashboard" | run `python3 scripts/de.py dashboard --open` |
| "weekly review" | [engine/learn.md](engine/learn.md) |

**Engine home** (config.json, state, decision log, dashboard): `--home`, else `$DECISIONS_ENGINE_HOME`, else the path saved in `~/.decisions-engine.json` by `de.py init`. Every `de.py` command finds it the same way. Obsidian puts it at `<vault>/Make More Decisions Engine/`.

Always read [engine/flags.md](engine/flags.md) and [engine/schema.md](engine/schema.md) before a sweep, then the adapter for their platform in `adapters/` (the platform is in the engine home's `config.json`).

## Hard rules

1. **Never edit the owner's own notes.** Read them; write only items in the engine's database.
2. **Never send, spend, publish, sign up, delete or sign** unless an item has Answer = Yes and its "Yes does" names that exact action. A yes approves that one action, nothing broader.
3. **Never invent** prices, dates, results or facts. Unknown is "unknown".
4. **Never put secrets** (passwords, keys, card numbers) in an item.
5. **Never widen your own permissions.** Earn them with the rule in engine/learn.md and the owner's yes.
6. **Verify every write.** Read the item back (or run `de.py check`) before you report it done.
