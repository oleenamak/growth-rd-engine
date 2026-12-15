# Scheduling the hourly sweep

Any agent with a non-interactive mode can run the sweep. The prompt is always the same:

```
Run a Make More Decisions Engine sweep. Follow AGENTS.md in this folder.
```

Run it from the repo folder so the agent finds AGENTS.md. Check your agent's docs for the exact non-interactive flag and for how it grants file and shell permissions to unattended runs.

| Agent | One-off command | Schedule |
| --- | --- | --- |
| Claude Code | `claude -p "Run a Make More Decisions Engine sweep. Follow AGENTS.md in this folder."` | cron or launchd (below) |
| Hermes | `hermes chat -q "Run a Make More Decisions Engine sweep. Follow AGENTS.md in this folder." --oneshot` | `hermes cron create` with that prompt and `--workdir` set to the repo |
| Codex, Gemini CLI, others | their non-interactive mode with the same prompt | cron or launchd |

## cron (macOS and Linux)

`crontab -e`, then one line (every hour, 7 AM to 10 PM):

```
0 7-22 * * * cd /path/to/make-more-decisions-engine && <your agent's one-off command> >> sweep.log 2>&1
```

The computer has to be awake for a sweep to run. Sweeps cost whatever your agent's model usage costs.
