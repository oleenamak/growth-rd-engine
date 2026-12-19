-- 0003: portfolio context, signal capture, and qualitative evidence support.

alter table objectives add column project_id text references projects(id);
alter table signals add column project_id text references projects(id);
alter table signals add column owner text;
alter table signals add column notes text;
alter table signals add column status text not null default 'new';
alter table opportunities add column signal_id text references signals(id);
alter table opportunities add column owner text;
alter table opportunities add column decision_question text;
alter table opportunities add column status text not null default 'proposed';
alter table projects add column objective_id text references objectives(id);

create table experiment_observations (
  id text primary key,
  experiment_id text not null references experiments(id),
  source text not null,
  method text not null,
  summary text not null,
  sample_size integer check (sample_size is null or sample_size >= 0),
  positive_count integer check (positive_count is null or positive_count >= 0),
  detail_json text,
  created_at text not null
);

create index signals_project_status on signals (project_id, status);
create index opportunities_project_status on opportunities (project_id, status);
create index experiment_observations_experiment on experiment_observations (experiment_id);
