# Setup

Goal: the owner's first **Needs you** list, built from their real notes, in under 15 minutes.

## 1. Ask (one message, all at once)

1. Which tool holds your notes? **Obsidian** (or any folder of markdown files) or **Heptabase**.
2. Obsidian: where is the vault, and which notes should I read? Default: every note in the vault. Heptabase: nothing to ask, I read your journals.
3. Your areas of life and work. Default: Work, Content, Life admin, R&D.
4. How often should I sweep? Default: every hour, 7 AM to 10 PM.

If you can't ask (a scheduled or one-shot run), use the defaults and say so in your report.

## 2. Create the database

- **Obsidian:** `python3 scripts/de.py init obsidian --vault "<vault>" [--notes "Daily/*.md" ...] [--areas "A,B,C"]`. This creates `Make More Decisions Engine/` in the vault with `Items/`, a `Make More Decisions Engine.base` file holding the six views, `config.json`, `state.md` and `decision-log.md`. See [adapters/obsidian.md](../adapters/obsidian.md).
- **Heptabase:** `python3 scripts/de.py init heptabase --home ~/decisions-engine-home`, then create the database through MCP as in [adapters/heptabase.md](../adapters/heptabase.md) and write its IDs into `config.json`.

## 3. Schedule the sweep

Pick the line for the owner's agent in [docs/scheduling.md](../docs/scheduling.md). Show them the exact command before installing a schedule; scheduling changes their computer, so ask first.

## 4. First sweep and dashboard

1. Run a sweep ([sweep.md](sweep.md)) over the last 7 days of notes (Obsidian: `de.py new-notes --days 7`; Heptabase: `read_journal_range` for the last 7 days).
2. `python3 scripts/de.py check` must report 0 problems.
3. `python3 scripts/de.py dashboard --open` (drop `--open` when there's no screen, e.g. a remote or scheduled run).

## 5. Tell the owner (5 lines max)

- Where the Needs you view is (Obsidian: open `Make More Decisions Engine/Make More Decisions Engine.base`, tab "Needs you").
- How to answer: set the `answer` property to Yes / Not now / No (or Option A / B).
- How many items were captured, how many agents took, how many need them.
- When the next sweep runs. If they skipped scheduling: "No schedule yet. Say 'sweep' whenever you want one."
