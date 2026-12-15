# Item schema

Every to-do, idea, project and decision is one item. Same fields on every platform.

| Field | Values |
| --- | --- |
| title | the item in the owner's words (Obsidian file names can't hold `? : # / \|`; the original wording goes on the note body's first line) |
| status | Captured, Agent on it, Needs you, Waiting on others, Done, Killed, Expired |
| kind | Task, Decision, Idea, Project |
| area | one of the areas in config.json (default: Work, Content, Life admin, R&D) |
| flags | any of: money, outside eyes, can't undo, speaks as me, my login or hands |
| owner | the agent doing it, or the owner |
| next_action | one concrete step and who does it |
| yes_does | the exact action a Yes triggers (Needs you items) |
| agent_call | what the agent would pick |
| if_no_answer | the default when the owner stays silent |
| due, asked, done_on | dates, YYYY-MM-DD |
| answer | Yes, Not now, No, Option A, Option B. **Only the owner sets this.** |
| answer_note | the owner's note on the answer |
| result | what was done, with a link |
| learning | what it taught, in one line |
| source | where it came from: "Daily/2026-12-15.md" or "chat, Dec 15" |

## Views

1. **Needs you**: status = Needs you, sorted by due. The only view the owner has to check.
2. **Agents on it**: status = Agent on it.
3. **Just captured**: status = Captured.
4. **Ideas**: kind = Idea.
5. **Done**: status = Done. Every row needs a learning and a next action.
6. **All**.
