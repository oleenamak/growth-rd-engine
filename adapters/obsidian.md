# Obsidian adapter

Works with any folder of markdown files; the Obsidian app adds the table views. No login, no API, nothing leaves the machine except what your agent sends its model.

## Layout (created by `de.py init obsidian`)

```
<vault>/Make More Decisions Engine/
  Make More Decisions Engine.base   six table views (Obsidian 1.9+ Bases)
  Items/                  one note per item, fields in the note's properties
  config.json             platform, notes globs, areas
  state.md                last sweep time
  decision-log.md         the owner's answers vs the agent's calls
  stats.json, dashboard.html
```

## Commands for the sweep

Run from the repo folder. Never hand-edit item properties; the commands keep the YAML valid.

| Step | Command |
| --- | --- |
| Answered items | `python3 scripts/de.py list --answered --json` |
| New notes | `python3 scripts/de.py new-notes` (then read those files) |
| Create an item | `python3 scripts/de.py add "Title" --kind Decision --status "Needs you" --flags "money" --area Work --owner Owner --next-action "..." --yes-does "..." --agent-call "Not now" --if-no-answer "..." --due 2026-12-19 --source "Daily/2026-12-15.md"` |
| Duplicate? | `add` exits with code 3 and prints the existing item. Update it instead. |
| Update fields | `python3 scripts/de.py set "Title" status=Done result="..." learning="..." next_action="..."` (`body="..."` replaces the note body; `\n` for new lines) |
| Log an answer | `python3 scripts/de.py log-answer "Title"` |
| Check rules | `python3 scripts/de.py check` |
| Finish | `python3 scripts/de.py mark-swept` then `python3 scripts/de.py dashboard` |

Item note bodies are yours to write (`add --body "..."` or `set ... body="..."`): two to five lines on what it is, where it came from, and what the agent will do. If the title had characters a file name can't hold (`? : # / |`), `add` keeps the original wording on the body's first line.

A no-flag task finished in the same sweep: `add ... --status Done`, then `set "Title" result=... learning=... next_action=...`.

## How the owner answers

Open `Make More Decisions Engine.base`, tab **Needs you**, and set **answer** on the row (or in the note's properties) to Yes, Not now, No, Option A or Option B. Optionally write `answer_note`. The next sweep acts on it.
