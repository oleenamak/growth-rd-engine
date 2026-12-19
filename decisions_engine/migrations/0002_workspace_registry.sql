-- 0002: project, campaign, ownership and operating-work registry.
-- Heptabase remains the operator-facing backlog; this database stores a safe mirror
-- so the local dashboard can show owners, status and next actions beside engine records.

create table projects (
  id text primary key,
  title text not null,
  description text,
  owner text not null,
  status text not null,
  source_ref text,
  created_at text not null,
  updated_at text not null
);

create table campaigns (
  id text primary key,
  project_id text not null references projects(id),
  title text not null,
  owner text not null,
  status text not null,
  source_ref text,
  created_at text not null,
  updated_at text not null
);

alter table opportunities add column project_id text references projects(id);
alter table experiments add column project_id text references projects(id);
alter table experiments add column campaign_id text references campaigns(id);
alter table experiments add column owner text;
alter table decisions add column project_id text references projects(id);
alter table decisions add column campaign_id text references campaigns(id);
alter table decisions add column owner text;
alter table decisions add column rationale text;

create table work_items (
  id text primary key,
  external_id text not null unique,
  item_type text not null check (item_type in ('task', 'decision')),
  project_id text not null references projects(id),
  campaign_id text references campaigns(id),
  title text not null,
  owner text not null,
  ask text,
  status text not null,
  next_action text,
  due_at text,
  source_ref text,
  data_label text not null check (data_label in ('real', 'simulated', 'demo')),
  created_at text not null,
  updated_at text not null
);

create index work_items_project_status on work_items (project_id, status);
create index experiments_project_campaign on experiments (project_id, campaign_id);
create index decisions_project_campaign on decisions (project_id, campaign_id);
