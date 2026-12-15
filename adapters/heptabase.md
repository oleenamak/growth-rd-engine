# Heptabase adapter

Uses the Heptabase MCP server (connect it in your agent first; the Heptabase desktop app must be open for most tools). Local files (config, state, decision log, dashboard) live in the engine home from `de.py init heptabase`.

## Setup: create the database

1. `create_database` with name "Make More Decisions Engine". Save `id` and `tagId` into `config.json` (`database_id`, `tag_id`).
2. `edit_database` with one batch of `createProperty` edits (new property IDs must start with `CREATE-`):
   - select **status**: Captured, Agent on it, Needs you, Waiting on others, Done, Killed, Expired
   - select **kind**: Task, Decision, Idea, Project
   - select **area**: the areas in config.json
   - multiSelect **flags**: money, outside eyes, can't undo, speaks as me, my login or hands
   - select **owner**: each agent's name, plus the owner's name
   - select **answer**: Yes, Not now, No, Option A, Option B
   - text: **next_action, yes_does, agent_call, if_no_answer, answer_note, result, learning, source**
   - date: **due, asked, done_on**
3. In the same call, `createView` (type table) for Needs you (status = Needs you, sort due ascending), Agents on it, Just captured, Ideas (kind = Idea), Done, then `reorderViews` with Needs you first. The default view can be renamed "All".
4. `read_database` and copy every property ID into `config.json` under `property_ids`.

## Sweep

| Step | Tool |
| --- | --- |
| New notes | `read_journal_range` for today and yesterday; plus cards edited since the last sweep (`list_cards` by edit time) |
| Duplicates | `search_by_keyword` or `query_database` before creating |
| Create an item | `create_object` (card, H1 = title, 2 to 5 body lines), then `add_tag_to_objects` with the tag, then `edit_object_properties` |
| Answered items | `query_database` with status = Needs you and answer isNotEmpty |
| Update | `edit_object_properties` (select values by option name; dates as `{"start":"YYYY-MM-DD"}`) |
| Log an answer | `python3 scripts/de.py log-answer "Title" --kind Decision --area Work --flags "money" --call "Not now" --answer "Yes"` |
| Dashboard data | `query_database` with every field, convert rows to a JSON list of items (same field names as engine/schema.md, plus `title`), pipe into `python3 scripts/de.py snapshot`, then `de.py dashboard` |

Never edit the owner's own cards or journals. Create new cards that mention theirs.
