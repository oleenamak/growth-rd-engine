# Make More Decisions Engine

Make more decisions, faster, and only the ones that need you.

You keep writing notes the way you already do. An AI agent of your choice reads them every hour, captures every to-do, idea, project and decision into one database in your own tool, does everything that doesn't need you, and asks you only about the rest: one exact action per card, with a default if you stay silent. Nothing counts as finished until it produces a learning and a next action. A local dashboard shows how it's going.

Everything is a test. More decisions means more launches, more feedback, and faster learning.

```mermaid
flowchart LR
  A[Your notes] --> B[Capture<br>every hour]
  B --> C{Five flags}
  C -- no flag --> D[Agent decides<br>and does it]
  C -- any flag --> E[Needs you<br>one exact action]
  E -- your answer --> F[Ship]
  D --> F
  F --> G[Learning +<br>next action]
  G --> B
  E -. your call vs the agent's .-> H[Learns how you decide]
```

## The five flags

Something needs you only if it involves **money**, **outside eyes**, something you **can't undo**, something that **speaks as you**, or **your login or hands**. Everything else, agents decide and log, and you can reverse it.

## Works with

| Your notes in | Status |
| --- | --- |
| Obsidian, or any folder of markdown files | ✅ v1 |
| Heptabase (via its MCP server) | ✅ v1 |
| Notion | planned |

Any agent that can read files and run shell commands: Claude Code, Codex, Hermes, Gemini CLI, Cursor and others. The instructions are plain markdown ([AGENTS.md](AGENTS.md)); the helper script is Python 3.9+ with no dependencies.

## Quick start

1. `git clone https://github.com/oleenamak/make-more-decisions-engine && cd make-more-decisions-engine`
2. Open your agent in this folder and say: **"set me up"**.
3. Answer its four questions (your tool, which notes, your areas, how often).
4. Open the **Needs you** view. Answer with Yes / Not now / No.
5. Say **"dashboard"** any time.

No agent handy? Obsidian setup by hand: `python3 scripts/de.py init obsidian --vault ~/path/to/vault`.

## The dashboard

`python3 scripts/de.py dashboard --open` writes one local HTML file:

- **Waiting on you**, and how old the oldest ask is
- **Decisions made**, split between you and your agents
- **% of items that never needed you**
- **Shipped**, and **learning → next action**: the share of finished items that produced a learning and a next step
- **Agent's call matched you**, overall and by flag: how well the engine knows you
- 8 weeks of captured, done and answered

## How it learns you

Every card records what the agent would have picked. When you answer, the engine logs whether it matched. When the agent matches you 5 times in a row on a low-risk kind of decision, it asks to take that call over. It never widens its own permissions without your yes.

## Privacy

Your items live in your own tool. The dashboard is a local file. Nothing is sent anywhere except what your agent sends its own model.

## Repo map

```
AGENTS.md            entry point for any agent
engine/              flags, schema, setup, sweep, learning
adapters/            obsidian.md, heptabase.md
scripts/de.py        helper CLI (init, add, set, list, check, stats, dashboard)
dashboard/           dashboard template
examples/sample-vault  a week of fake notes to try it on
docs/scheduling.md   hourly sweep for each agent
tests/               python3 -m unittest
```

## License

MIT. Created by [Oleena Mak](https://oleenamak.ca).
