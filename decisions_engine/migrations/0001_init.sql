-- 0001: Growth R&D Engine system of record.
-- Every record that can reach the dashboard carries data_label (real | simulated | demo).
-- Scope: growth experimentation only. No personal data belongs in this database.

create table policy_versions (
  id integer primary key,
  version text not null unique,
  rules_json text not null,
  created_at text not null
);

create table objectives (
  id text primary key,
  title text not null,
  north_star_metric text,
  data_label text not null check (data_label in ('real', 'simulated', 'demo')),
  created_at text not null
);

create table signals (
  id text primary key,
  objective_id text references objectives(id),
  title text not null,
  source text,
  strength real check (strength is null or (strength >= 0 and strength <= 1)),
  observed_at text,
  data_label text not null check (data_label in ('real', 'simulated', 'demo'))
);

create table opportunities (
  id text primary key,
  objective_id text references objectives(id),
  title text not null,
  rubric_json text,
  opportunity_score real,
  voi_json text,
  data_label text not null check (data_label in ('real', 'simulated', 'demo')),
  created_at text not null
);

create table agent_runs (
  id text primary key,
  agent text not null,
  model text,
  prompt_version text,
  purpose text,
  input_tokens integer,
  output_tokens integer,
  cost_usd real,
  cost_is_estimate integer not null default 1,
  status text not null check (status in ('ok', 'error', 'rejected')),
  error text,
  started_at text not null,
  finished_at text,
  data_label text not null check (data_label in ('real', 'simulated', 'demo'))
);

create table hypotheses (
  id text primary key,
  opportunity_id text references opportunities(id),
  parent_learning_id text references learnings(id),
  statement text not null,
  mechanism text,
  primary_metric text,
  created_by text not null,
  agent_run_id text references agent_runs(id),
  data_label text not null check (data_label in ('real', 'simulated', 'demo')),
  created_at text not null
);

create table experiments (
  id text primary key,
  hypothesis_id text not null references hypotheses(id),
  title text not null,
  evidence_mode text not null check (evidence_mode in ('discovery', 'validation', 'optimization')),
  state text not null check (state in ('proposed', 'validated', 'authorized', 'running', 'completed', 'stopped',
                                       'evaluated', 'closed', 'blocked', 'failed')),
  data_label text not null check (data_label in ('real', 'simulated', 'demo')),
  created_at text not null,
  updated_at text not null
);

create table preregistrations (
  experiment_id text primary key references experiments(id),
  plan_json text not null,
  feasibility_json text,
  plan_hash text,
  locked_at text
);

create table results (
  id integer primary key,
  experiment_id text not null references experiments(id),
  arm text not null,
  assigned integer not null check (assigned >= 0),
  exposed integer check (exposed is null or exposed >= 0),
  conversions integer not null check (conversions >= 0),
  source text,
  recorded_at text not null,
  unique (experiment_id, arm)
);

create table analyses (
  id integer primary key,
  experiment_id text not null references experiments(id),
  analysis_json text not null,
  outcome_class text check (outcome_class in ('positive', 'negative', 'neutral', 'inconclusive', 'invalid')),
  decision_grade integer not null,
  stats_version text not null,
  created_at text not null
);

create table decisions (
  id text primary key,
  experiment_id text references experiments(id),
  subject text not null,
  kind text not null,
  recommendation text,
  alternatives_json text,
  quality_json text,
  quality_pass integer,
  quality_scored_at text,
  outcome_known_at text,
  policy_verdict_json text,
  decided_by text,
  decision text,
  decided_at text,
  data_label text not null check (data_label in ('real', 'simulated', 'demo')),
  created_at text not null
);

create table envelopes (
  id text primary key,
  scope_json text not null,
  budget_cap real not null default 0 check (budget_cap >= 0),
  expires_at text not null,
  revoked_at text,
  approved_by text not null,
  policy_version text not null references policy_versions(version),
  created_at text not null
);

create table approvals (
  id integer primary key,
  action_key text not null,
  approved_by text not null,
  note text,
  created_at text not null
);

create table executions (
  id integer primary key,
  idempotency_key text not null unique,
  action_type text not null,
  experiment_id text references experiments(id),
  amount real not null default 0,
  payload_json text,
  verdict_json text not null,
  status text not null check (status in ('done', 'denied', 'held', 'failed')),
  result_json text,
  created_at text not null
);

create table spend_ledger (
  id integer primary key,
  envelope_id text not null references envelopes(id),
  execution_id integer not null references executions(id),
  amount real not null check (amount >= 0),
  created_at text not null
);

create table learnings (
  id text primary key,
  experiment_id text references experiments(id),
  kind text not null check (kind in ('evidence', 'operational')),
  claim_type text check (claim_type in ('causal', 'demand', 'directional')),
  expected text,
  actual text,
  outcome_class text,
  validity text,
  conclusion text not null,
  applicability text,
  remaining_uncertainty text,
  next_action text not null,
  validated integer not null default 0,
  data_label text not null check (data_label in ('real', 'simulated', 'demo')),
  created_at text not null
);

create table beliefs (
  id text primary key,
  claim text not null,
  segment text,
  confidence real not null check (confidence >= 0 and confidence <= 1),
  last_validated_at text,
  data_label text not null check (data_label in ('real', 'simulated', 'demo')),
  created_at text not null
);

create table belief_updates (
  id integer primary key,
  belief_id text not null references beliefs(id),
  learning_id text not null references learnings(id),
  before real not null,
  after real not null,
  reason text not null,
  created_at text not null
);

create table evidence_links (
  id integer primary key,
  from_type text not null,
  from_id text not null,
  relation text not null,
  to_type text not null,
  to_id text not null,
  created_at text not null
);

create table forecasts (
  id integer primary key,
  subject_type text not null,
  subject_id text not null,
  forecaster text not null,
  event text not null,
  probability real not null check (probability >= 0 and probability <= 1),
  created_at text not null,
  resolved_at text,
  outcome integer check (outcome in (0, 1)),
  data_label text not null check (data_label in ('real', 'simulated', 'demo'))
);

create table eval_cases (
  id text primary key,
  decision_type text not null,
  risk_class text,
  description text not null,
  label text not null,
  data_label text not null check (data_label in ('real', 'simulated', 'demo'))
);

create table eval_results (
  id integer primary key,
  case_id text not null references eval_cases(id),
  evaluator text not null,
  prediction text not null,
  confidence real,
  correct integer not null check (correct in (0, 1)),
  created_at text not null
);

create table sim_runs (
  id integer primary key,
  name text not null,
  seed integer not null,
  n_runs integer not null,
  params_json text not null,
  summary_json text not null,
  stats_version text not null,
  created_at text not null
);

create table events (
  id integer primary key,
  at text not null,
  actor text not null,
  entity_type text not null,
  entity_id text not null,
  type text not null,
  from_state text,
  to_state text,
  detail_json text
);

create index events_entity on events (entity_type, entity_id);
create index results_experiment on results (experiment_id);
