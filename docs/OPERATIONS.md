# Growth R&D Engine operating workflow

This document implements the Heptabase **Growth Operating Structure — Projects, Campaigns & R&D Engine (V1)**. Keep one accountable owner on every real work item, decision and experiment. Do not create a second campaign or experiment just to make the dashboard look complete.

## Sources of truth

| Record | Canonical home | Dashboard representation |
|---|---|---|
| Project strategy, campaign brief, owner decisions, tasks and next actions | Heptabase | Project/campaign/work-item mirror |
| Hypotheses, preregistration, experiment state, results, analyses, learning and formal decision events | Growth R&D Engine SQLite database, written through lifecycle, learning, intelligence or governance | Engine records |
| Hermes instructions | Repository AGENTS.md and Heptabase Space Instructions | Not a dashboard metric |

The Heptabase connector does not run inside the local Python app. A Hermes agent with access to both Heptabase and this checkout must mirror changed Master Inbox records by calling ge sync-inbox in the same work session. The mirror is upsert-only: missing records are never deleted or silently marked done.

## Hermes capture contract

1. Before creating a task, experiment or decision, search Heptabase and the engine for an existing canonical record. Reuse its ID and update it; never invent an ID that looks canonical.
2. Create/update the Heptabase record first, with Owner, Ask, Status, Project / record ref and Next action populated. An item without one accountable owner is blocked; do not leave it unassigned.
3. Immediately pass the changed safe records to ge sync-inbox. Use the Heptabase card UUID as external_id (heptabase:<uuid>), so repeating the sync updates the same row.
4. Create a real experiment through ge create-experiment / lifecycle.create_experiment. Supply project_id and owner; include campaign_id when it belongs to a campaign. Real experiments without a project and owner are rejected by the lifecycle.
5. Record material project decisions with ge record-decision / intelligence.record_decision, including owner, project, choice, alternatives and rationale when known. Never invent rationale, results or dates.
6. Do not create an experiment or result for a strategic stop before launch. Record the stop as a decision and preserve the approval/stop history in Heptabase.
7. If the SQLite watcher is running, it rebuilds the dashboard after the transaction commits. Otherwise run ge site against the same database after any writes. The open generated page reloads every 15 seconds.
8. If a record cannot be synced, report the exact blocker in its Heptabase Next action and status. Do not say the dashboard is current until it has been rebuilt from the active DB.

Do not mirror personal, sensitive, prospect or customer data. Sync only the minimum operational fields below. Continue to honor AGENTS.md: no direct SQL, invented outcomes, unauthorized side effects, or claims of validated learning without learning.record.

## Master Inbox mirror JSON

Send one object to standard input. Include a project when it is new or changed; include a campaign when it is new or changed. Items can be tasks or owner decisions. IDs/references should point to the canonical Heptabase and project records.

~~~json
{
  "project": {
    "id": "PRJ-EXAMPLE",
    "title": "Example project",
    "owner": "Named owner",
    "status": "active",
    "description": "Short operating scope",
    "source_ref": "https://app.heptabase.com/..."
  },
  "campaign": {
    "id": "CAM-EXAMPLE",
    "project_id": "PRJ-EXAMPLE",
    "title": "Example campaign",
    "owner": "Named owner",
    "status": "planning",
    "source_ref": "https://app.heptabase.com/..."
  },
  "items": [
    {
      "external_id": "heptabase:<card-uuid>",
      "item_type": "task",
      "project_id": "PRJ-EXAMPLE",
      "campaign_id": "CAM-EXAMPLE",
      "title": "Prepare the first customer interview",
      "owner": "Named owner",
      "ask": "Do",
      "status": "Captured",
      "next_action": "Draft the interview guide",
      "due_at": null,
      "source_ref": "https://app.heptabase.com/...",
      "data_label": "real"
    }
  ]
}
~~~

Pipe the JSON directly; do not commit a raw inbox export:

~~~bash
uv run ge --db /path/to/the/active-engine.db sync-inbox < /path/to/safe-inbox-batch.json
~~~

The item must include a stable external_id, project_id, title, owner and status. item_type is task or decision. data_label defaults to real; use demo for examples and simulated only for generated records.

## Record a decision

~~~json
{
  "subject": "Whether to continue this validation path",
  "kind": "strategy",
  "recommendation": "The recorded owner choice",
  "alternatives": ["Alternative A", "Not now"],
  "project_id": "PRJ-EXAMPLE",
  "campaign_id": "CAM-EXAMPLE",
  "owner": "Named owner",
  "rationale": "Use only the rationale actually stated.",
  "decision": "Stop before launch",
  "decided_by": "Named owner",
  "data_label": "real"
}
~~~

~~~bash
uv run ge --db /path/to/the/active-engine.db record-decision < decision.json
~~~

Leave rationale empty or omit it if none was recorded. A stopped pre-launch idea is a strategic decision, not a failed experiment.

## Register a real experiment

Use create-experiment only after a valid hypothesis and complete Plan exist. The command accepts:

~~~json
{
  "hypothesis_id": "hyp_...",
  "title": "A short, falsifiable experiment name",
  "data_label": "real",
  "actor": "Hermes",
  "project_id": "PRJ-EXAMPLE",
  "campaign_id": "CAM-EXAMPLE",
  "owner": "Named owner",
  "plan": { "...": "all fields required by contracts.Plan" }
}
~~~

Then:

~~~bash
uv run ge --db /path/to/the/active-engine.db create-experiment < experiment.json
~~~

The engine rejects a real experiment that lacks a project or owner. Do not launch until lifecycle.validate_design and human authorization have both passed. Results must come from the real source and be recorded with lifecycle.record_results; the engine computes the analysis.

## Keep the local dashboard current

Use the exact SQLite file that contains the current workspace data. Do not point a real dashboard at var/demo.db. Back up the active DB before its first migration.

~~~bash
uv run ge --db /path/to/the/active-engine.db watch --out /Users/oleenamak/Builds/decisions-engine/var/site-real
~~~

Leave this process running while working. It watches SQLite commits from other processes, rebuilds all dashboard pages, and prints each refresh. Generated pages reload every 15 seconds. If you do not want a long-running watcher, run ge site --out ... after the write instead.

This watcher updates a local static dashboard only. It does not deploy to Vercel or provide an internet-facing live app; deployment automation is a separate system and must be configured against a safe, authorized data source.
