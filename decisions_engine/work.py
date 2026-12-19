"""Project, campaign and operating-work capture for the local dashboard.

Heptabase remains the operator-facing backlog. These functions maintain an idempotent,
non-destructive mirror keyed by stable external IDs. No raw personal data belongs here.
"""
from __future__ import annotations

from . import db


def _required(record: dict, key: str) -> str:
    value = record.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} is required")
    return value.strip()


def ensure_campaign_project(con, project_id: str | None, campaign_id: str | None) -> str | None:
    if not campaign_id:
        return project_id
    campaign = db.one(con, "select project_id from campaigns where id = ?", campaign_id)
    if campaign is None:
        raise ValueError(f"unknown campaign: {campaign_id}")
    if project_id and campaign["project_id"] != project_id:
        raise ValueError(f"campaign {campaign_id} belongs to project {campaign['project_id']}, not {project_id}")
    return project_id or campaign["project_id"]


def upsert_project(con, record: dict) -> str:
    project_id = _required(record, "id")
    title = _required(record, "title")
    owner = _required(record, "owner")
    status = _required(record, "status")
    description = record.get("description")
    source_ref = record.get("source_ref")
    objective_id = record.get("objective_id")
    existing = db.one(con, "select * from projects where id = ?", project_id)
    if existing and (existing["title"], existing["description"], existing["owner"], existing["status"],
                     existing["source_ref"], existing["objective_id"]) == (title, description, owner, status,
                                                                              source_ref, objective_id):
        return project_id
    now = db.now()
    with con:
        con.execute(
            "insert into projects (id,title,description,owner,status,source_ref,objective_id,created_at,updated_at) "
            "values (?,?,?,?,?,?,?,?,?) on conflict(id) do update set title=excluded.title,"
            "description=excluded.description,owner=excluded.owner,status=excluded.status,"
            "source_ref=excluded.source_ref,objective_id=excluded.objective_id,updated_at=excluded.updated_at",
            (project_id, title, description, owner, status, source_ref, objective_id, now, now),
        )
        db.event(con, owner, "project", project_id, "created" if not existing else "updated", status=status)
    return project_id


def upsert_campaign(con, record: dict) -> str:
    campaign_id = _required(record, "id")
    project_id = _required(record, "project_id")
    title = _required(record, "title")
    owner = _required(record, "owner")
    status = _required(record, "status")
    source_ref = record.get("source_ref")
    existing = db.one(con, "select * from campaigns where id = ?", campaign_id)
    if existing and (existing["project_id"], existing["title"], existing["owner"], existing["status"],
                     existing["source_ref"]) == (project_id, title, owner, status, source_ref):
        return campaign_id
    now = db.now()
    with con:
        con.execute(
            "insert into campaigns (id,project_id,title,owner,status,source_ref,created_at,updated_at) "
            "values (?,?,?,?,?,?,?,?) on conflict(id) do update set project_id=excluded.project_id,"
            "title=excluded.title,owner=excluded.owner,status=excluded.status,source_ref=excluded.source_ref,"
            "updated_at=excluded.updated_at",
            (campaign_id, project_id, title, owner, status, source_ref, now, now),
        )
        db.event(con, owner, "campaign", campaign_id, "created" if not existing else "updated", status=status)
    return campaign_id


def upsert_work_item(con, record: dict) -> str:
    external_id = _required(record, "external_id")
    item_type = record.get("item_type", "task")
    if item_type not in ("task", "decision"):
        raise ValueError("item_type must be task or decision")
    project_id = _required(record, "project_id")
    title = _required(record, "title")
    owner = _required(record, "owner")
    status = _required(record, "status")
    data_label = record.get("data_label", "real")
    if data_label not in ("real", "simulated", "demo"):
        raise ValueError("data_label must be real, simulated or demo")
    campaign_id = record.get("campaign_id") or None
    ensure_campaign_project(con, project_id, campaign_id)
    now = db.now()
    existing = db.one(con, "select * from work_items where external_id = ?", external_id)
    item_id = existing["id"] if existing else db.new_id("work")
    values = (item_type, project_id, campaign_id, title, owner, record.get("ask"), status,
              record.get("next_action"), record.get("due_at"), record.get("source_ref"), data_label)
    if existing and (existing["item_type"], existing["project_id"], existing["campaign_id"], existing["title"],
                     existing["owner"], existing["ask"], existing["status"], existing["next_action"],
                     existing["due_at"], existing["source_ref"], existing["data_label"]) == values:
        return item_id
    with con:
        con.execute(
            "insert into work_items (id,external_id,item_type,project_id,campaign_id,title,owner,ask,status,"
            "next_action,due_at,source_ref,data_label,created_at,updated_at) values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
            "on conflict(external_id) do update set item_type=excluded.item_type,project_id=excluded.project_id,"
            "campaign_id=excluded.campaign_id,title=excluded.title,owner=excluded.owner,ask=excluded.ask,"
            "status=excluded.status,next_action=excluded.next_action,due_at=excluded.due_at,"
            "source_ref=excluded.source_ref,data_label=excluded.data_label,updated_at=excluded.updated_at",
            (item_id, external_id, item_type, project_id, campaign_id, title, owner, record.get("ask"), status,
             record.get("next_action"), record.get("due_at"), record.get("source_ref"), data_label, now, now),
        )
        db.event(con, owner, "work_item", item_id, "created" if not existing else "updated",
                 status=status, external_id=external_id)
    return item_id


def sync_inbox(con, payload: dict) -> dict:
    """Upsert one project/campaign and a batch of Heptabase Master Inbox records.

    Missing items are deliberately not deleted or marked complete: only explicit status
    updates from the source can close them.
    """
    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        raise ValueError("input must be an object with an items array")
    project = payload.get("project")
    campaign = payload.get("campaign")
    with con:
        if project:
            upsert_project(con, project)
        if campaign:
            if not project and not db.one(con, "select id from projects where id = ?", campaign.get("project_id")):
                raise ValueError("campaign project must already exist or be included in this input")
            upsert_campaign(con, campaign)
        ids = [upsert_work_item(con, item) for item in payload["items"]]
    return {"upserted": len(ids), "ids": ids}
