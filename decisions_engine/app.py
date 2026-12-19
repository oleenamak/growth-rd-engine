"""Local browser workspace for the Growth R&D Engine.

The server deliberately binds to loopback only. Records remain in the selected SQLite
database; this is a personal workspace, not an internet-facing multi-user service.
"""
from __future__ import annotations

import html
import json
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from . import db, governance, intelligence, learning, lifecycle, site, work
from .contracts import Plan, ResearchDesign

E = html.escape

SHELL = """<!doctype html><html><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>
<title>Growth R&D Workspace</title><style>
*{box-sizing:border-box}body{margin:0;background:#f3f6f3;color:#172b25;font:15px/1.5 system-ui,-apple-system,sans-serif}
header{background:#173b31;color:white;padding:18px max(20px,calc((100vw - 1280px)/2))}header b{font-size:20px}
main{max-width:1280px;margin:auto;padding:22px}.layout{display:grid;grid-template-columns:340px 1fr;gap:20px;align-items:start}
section,.panel{background:white;border:1px solid #dce5df;border-radius:12px;padding:18px;margin-bottom:16px}
h1{font-size:24px;margin:0 0 4px}h2{font-size:17px;margin:0 0 12px}.muted{color:#59636e;font-size:13px}
label{display:block;font-size:13px;font-weight:600;margin:9px 0 3px}input,select,textarea{width:100%;font:inherit;padding:8px;border:1px solid #afb8c1;border-radius:6px;background:white}
textarea{min-height:64px}button{margin-top:12px;background:#d94b38;color:white;border:0;border-radius:6px;padding:9px 13px;font:600 14px system-ui;cursor:pointer}
button:hover{background:#b83c2c}.links{display:flex;gap:14px;flex-wrap:wrap;margin:10px 0}.links a{color:#0969da}
iframe{border:1px solid #d1d9e0;border-radius:8px;background:white;width:100%;height:80vh}.msg{padding:10px;border-radius:6px;background:#ddf4ff;margin:0 0 12px;display:none}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:12px}.small{font-size:12px}.route-result{font-weight:700}.divider{border:0;border-top:1px solid #d1d9e0;margin:18px 0}
@media(max-width:850px){.layout{grid-template-columns:1fr}iframe{height:65vh}}
</style></head><body><header><b>Growth R&amp;D Workspace</b> <span class=muted style='color:#c9d1d9'>· CBO + personal projects</span></header>
<main><h1>Your portfolio, in one place</h1><p class=muted>Capture the work here; every record is saved to the selected local engine database. The dashboard refreshes as records change.</p>
<div class=links><a href='/site/index.html' target='dash'>Overview</a><a href='/site/work.html' target='dash'>Projects &amp; initiatives</a><a href='/site/experiments.html' target='dash'>Experiments</a><a href='/site/decisions.html' target='dash'>Decisions &amp; routing</a></div>
<div id=msg class=msg></div><section id=capture><h2>Quick capture · idea or market signal</h2><form data-action=signal class=grid2><div><label>Project</label><select name=project_id class=projects required></select><label>Idea / observation</label><input name=title required placeholder='What did you notice or want to test?'></div><div><label>Source</label><input name=source required placeholder='Customer, analytics, competitor, intuition…'><label>Notes</label><input name=notes placeholder='Evidence or context so far'><input type=hidden name=owner value='Oleena Mak'></div><button>Save signal</button></form></section><div class=layout><div>
<section><h2>New project</h2><form data-action=project><label>Project name</label><input name=title required placeholder='Chief Bets Officer'><label>Owner</label><input name=owner required value='Oleena Mak'><label>Status</label><select name=status><option>active</option><option>planning</option><option>paused</option><option>completed</option></select><label>Project context</label><textarea name=description></textarea><label>North-star metric</label><input name=north_star_metric placeholder='What measurable outcome defines progress?'><button>Create project</button></form></section>
<section><h2>New initiative</h2><form data-action=initiative><label>Parent project</label><select name=project_id class=projects required></select><label>Initiative name</label><input name=title required placeholder='Weekend positioning sprint'><label>Owner</label><input name=owner required value='Oleena Mak'><label>Status</label><select name=status><option>planning</option><option>active</option><option>paused</option><option>completed</option></select><button>Create initiative</button></form></section>
<section><h2>Capture task</h2><form data-action=task><label>Project</label><select name=project_id class=projects required></select><label>Initiative (optional)</label><select name=campaign_id class=initiatives><option value=''>No initiative</option></select><label>Task</label><input name=title required><label>Owner</label><input name=owner required value='Oleena Mak'><div class=grid2><div><label>Status</label><select name=status><option>Captured</option><option>Todo</option><option>In Progress</option><option>Needs You</option><option>Waiting</option><option>Done</option></select></div><div><label>Due date</label><input name=due_at type=date></div></div><label>Next action</label><input name=next_action><button>Save task</button></form></section>
<section><h2>Update task status</h2><form data-action=task-update><label>Task</label><select name=task_id class=tasks required></select><label>Status</label><select name=status><option>Captured</option><option>Todo</option><option>In Progress</option><option>Needs You</option><option>Waiting</option><option>Done</option><option>Cancelled</option></select><label>Next action</label><input name=next_action><button>Update task</button></form></section>
<section id=decision><h2>Record a decision</h2><form data-action=decision><label>Project</label><select name=project_id class=projects required></select><label>Initiative (optional)</label><select name=campaign_id class=initiatives><option value=''>No initiative</option></select><label>Related experiment (optional)</label><select name=experiment_id class=experiments><option value=''>No related experiment</option></select><label>Decision to make</label><input name=subject required><label>Recommended choice</label><input name=recommendation><label>Alternatives considered</label><input name=alternatives placeholder='Option B; defer'><label>Owner</label><input name=owner required value='Oleena Mak'><label>Rationale</label><textarea name=rationale></textarea><label>Resolution (leave blank while open)</label><input name=decision><button>Record decision</button></form></section>
<section><h2>Resolve an open decision</h2><form data-action=decision-resolve><label>Decision</label><select name=decision_id class=open-decisions required></select><label>Choice</label><input name=decision required><label>Resolved by</label><input name=decided_by required value='Oleena Mak'><button>Save resolution</button></form></section>
<section><h2>Route an agent action</h2><p class=muted>Checks the existing policy and logs allow / hold / deny. An allow is permission for an agent to proceed; the agent must still use the governed execution API before any side effect.</p><form data-action=route><label>Action type</label><select name=action_type><option>propose_hypothesis</option><option>record_learning</option><option>update_belief</option><option>stop_experiment</option><option>launch_experiment</option><option>send_message</option><option>spend_budget</option><option>publish</option><option>unknown_action</option></select><div class=grid2><div><label>Spend amount ($)</label><input name=amount type=number min=0 step=.01 value=0></div><div><label>Channel (optional)</label><input name=channel></div></div><label>Context / reason</label><input name=context><button>Check routing policy</button></form><div id=route class=muted></div></section>

<section id=prioritize><h2>Qualify a signal</h2><form data-action=qualify><label>Signal</label><select name=signal_id class=signals required></select><label>Opportunity</label><input name=title required><label>Decision question</label><textarea name=decision_question required></textarea><label>Owner</label><input name=owner required value='Oleena Mak'><div class=grid2><div><label>Commercial upside (1–5)</label><input name=commercial_upside type=number min=1 max=5 value=3></div><div><label>Strategic alignment (1–5)</label><input name=strategic_alignment type=number min=1 max=5 value=3></div><div><label>Learning value (1–5)</label><input name=learning_value type=number min=1 max=5 value=4></div><div><label>Evidence strength (1–5)</label><input name=evidence type=number min=1 max=5 value=2></div><div><label>Speed (1–5)</label><input name=speed_to_signal type=number min=1 max=5 value=4></div><div><label>Efficiency (1–5)</label><input name=resource_efficiency type=number min=1 max=5 value=3></div></div><button>Qualify opportunity</button></form></section>
<section id=learn><h2>Move an experiment forward</h2><p class=muted>Validate → human-authorized launch → evidence → evaluation. Launch records a local state only; it does not deploy or contact customers.</p><form data-action=validate><label>Experiment</label><select name=experiment_id class=experiments required></select><button>Validate design</button></form><form data-action=launch><label>Experiment ID</label><select name=experiment_id class=experiments required></select><label>Approval owner</label><input name=approved_by required value='Oleena Mak'><button>Approve &amp; mark running</button></form><form data-action=evidence><label>Experiment ID</label><select name=experiment_id class=experiments required></select><label>Evidence summary / source</label><textarea name=summary placeholder='What did you observe? For optimization tests, use the counts below.'></textarea><div class=grid2><div><label>Sample size (discovery/validation)</label><input name=sample_size type=number min=0></div><div><label>Positive outcomes (validation)</label><input name=positive_count type=number min=0></div></div><div class=grid2><div><label>Control assigned</label><input name=control_n type=number min=0></div><div><label>Control conversions</label><input name=control_k type=number min=0></div><div><label>Treatment assigned</label><input name=treatment_n type=number min=0></div><div><label>Treatment conversions</label><input name=treatment_k type=number min=0></div></div><button>Save evidence</button></form><form data-action=evaluate><label>Experiment ID</label><select name=experiment_id class=experiments required></select><button>Complete &amp; evaluate</button></form><form data-action=learning><label>Experiment ID</label><select name=experiment_id class=experiments required></select><label>Expected vs actual</label><div class=grid2><input name=expected placeholder='Expected'><input name=actual placeholder='Actual'></div><label>Conclusion</label><textarea name=conclusion required></textarea><label>Where does this apply?</label><input name=applicability><label>What remains uncertain?</label><input name=remaining_uncertainty><label>Next action</label><input name=next_action required><button>Record learning</button></form></section>
<section id=design><h2>Propose an experiment</h2><p class=muted>Creates a typed hypothesis and preregistered experiment draft. No experiment launches until design validation and policy authorization pass.</p><form data-action=experiment><label>Project</label><select name=project_id class=projects required></select><label>Initiative (optional)</label><select name=campaign_id class=initiatives><option value=''>No initiative</option></select><label>Opportunity (optional)</label><select name=opportunity_id class=opportunities><option value=''>No linked opportunity</option></select><label>Experiment title</label><input name=title required><label>Owner</label><input name=owner required value='Oleena Mak'><label>Hypothesis</label><textarea name=statement required placeholder='If we change X for audience Y, then metric Z will improve because...'></textarea><label>Mechanism</label><textarea name=mechanism required></textarea><label>Research method (interviews, smoke test, A/B…)</label><input name=method placeholder='Defaults to interviews or smoke test; optimization uses A/B'><label>Primary metric</label><input name=primary_metric required><div class=grid2><div><label>Evidence mode</label><select name=evidence_mode><option>discovery</option><option>validation</option><option>optimization</option></select></div><div><label>Baseline conversion (optimization only)</label><input name=baseline data-mode=optimization type=number min=.001 max=.99 step=.001 value=.2 required></div></div><label>Population</label><input name=population required placeholder='Eligible site visitors during test window'><div class=grid2><div><label>Minimum detectable change (optimization only)</label><input name=mde data-mode=optimization type=number step=.001 value=.02 required></div><div><label>Target sample (discovery/validation) or per arm (optimization)</label><input name=sample_size_per_arm type=number min=1 value=500 required></div></div><div class=grid2><div><label>Eligible per day</label><input name=daily_eligible type=number min=1 value=100 required></div><div><label>Max duration (days)</label><input name=max_duration_days type=number min=1 value=30 required></div></div><label>Validation success threshold (validation only)</label><input name=success_threshold data-mode=validation type=number min=.001 max=.999 step=.001><label>Decision rule (what outcome changes what choice?)</label><textarea name=decision_rule required minlength=10></textarea><button>Create experiment draft</button></form></section>
</div><div><div class=panel><strong>Live dashboard</strong> <span class=muted>· refreshes every 15 seconds</span><iframe name=dash src='/site/index.html'></iframe></div></div></div></main>
<script>
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('\"','&quot;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const message=(s,bad=false)=>{let e=document.querySelector('#msg');e.textContent=s;e.style.display='block';e.style.background=bad?'#ffebe9':'#ddf4ff';setTimeout(()=>e.style.display='none',8000)};
async function refreshOptions(){try{let d=await(await fetch('/api/options')).json();document.querySelectorAll('select.projects').forEach(s=>{let v=s.value;s.innerHTML='<option value="">Choose a project</option>'+d.projects.map(x=>`<option value="${esc(x.id)}">${esc(x.title)}</option>`).join('');s.value=v});document.querySelectorAll('select.opportunities').forEach(s=>{let v=s.value;s.innerHTML='<option value="">No linked opportunity</option>'+d.opportunities.map(x=>`<option value="${esc(x.id)}">${esc(x.title)}</option>`).join('');s.value=v});document.querySelectorAll('select.experiments').forEach(s=>{let v=s.value;s.innerHTML='<option value="">Choose an experiment</option>'+d.experiments.map(x=>`<option value="${esc(x.id)}">${esc(x.title)} · ${esc(x.state)} · ${esc(x.evidence_mode)}</option>`).join('');s.value=v});document.querySelectorAll('select.signals').forEach(s=>{let v=s.value;s.innerHTML='<option value="">Choose an unqualified signal</option>'+d.signals.map(x=>`<option value="${esc(x.id)}">${esc(x.title)} · ${esc(x.project_title)}</option>`).join('');s.value=v});document.querySelectorAll('select.tasks').forEach(s=>{let v=s.value;s.innerHTML='<option value="">Choose a task</option>'+d.tasks.map(x=>`<option value="${esc(x.id)}">${esc(x.title)} · ${esc(x.status)}</option>`).join('');s.value=v});document.querySelectorAll('select.open-decisions').forEach(s=>{let v=s.value;s.innerHTML='<option value="">Choose a decision</option>'+d.decisions.map(x=>`<option value="${esc(x.id)}">${esc(x.subject)}</option>`).join('');s.value=v});document.querySelectorAll('select.initiatives').forEach(s=>{let f=s.closest('form'),pid=f.querySelector('select.projects')?.value||'',v=s.value;let rows=pid?d.initiatives.filter(x=>x.project_id===pid):[];s.innerHTML='<option value="">No initiative</option>'+rows.map(x=>`<option value="${esc(x.id)}">${esc(x.title)}</option>`).join('');s.value=rows.some(x=>x.id===v)?v:''});document.querySelectorAll('form[data-action="task"],form[data-action="decision"],form[data-action="experiment"]').forEach(f=>f.querySelector('select.projects').onchange=()=>refreshOptions());syncEvidence()}catch(e){message('Could not load projects: '+e,true)}}
document.querySelectorAll('form[data-action]').forEach(f=>f.addEventListener('submit',async e=>{e.preventDefault();let data=Object.fromEntries(new FormData(f));try{let r=await fetch('/api/'+f.dataset.action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});let out=await r.json();if(!r.ok)throw Error(out.error||'Request failed');if(f.dataset.action==='route'){document.querySelector('#route').innerHTML=`Routing result: <span class=route-result>${out.decision.toUpperCase()} · tier ${out.tier??'unclassified'}</span><br>${out.reasons.join('; ')}<br><span class=small>Logged route ${out.route_id}. No external action was taken.</span>`}else{message(out.message);f.reset();refreshOptions()}document.querySelector('iframe').contentWindow.location.reload()}catch(err){message(err.message,true)}}));
const expForm=document.querySelector('form[data-action=experiment]');const modeSelect=expForm.querySelector('[name=evidence_mode]');const syncMode=()=>{for(const el of expForm.querySelectorAll('[data-mode]'))el.required=el.dataset.mode===modeSelect.value};modeSelect.addEventListener('change',syncMode);syncMode();
const evidenceForm=document.querySelector('form[data-action=evidence]');const syncEvidence=()=>{let sel=evidenceForm.querySelector('[name=experiment_id]'),opt=sel.selectedOptions[0],mode=(opt?.textContent||'').split(' · ').at(-1);let optimization=mode==='optimization';for(const n of ['control_n','control_k','treatment_n','treatment_k'])evidenceForm.querySelector(`[name=${n}]`).required=optimization;evidenceForm.querySelector('[name=summary]').required=!optimization;evidenceForm.querySelector('[name=sample_size]').required=!optimization};evidenceForm.querySelector('[name=experiment_id]').addEventListener('change',syncEvidence);
refreshOptions();setInterval(()=>document.querySelector('iframe').contentWindow.location.reload(),15000);
</script></body></html>"""


def create_server(db_path: str, host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("The personal workspace server may only bind to loopback")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            print("[ge-app] " + fmt % args)

        def respond(self, status: int, body: bytes, kind: str = "application/json; charset=utf-8"):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def json(self, status: int, data: dict):
            self.respond(status, json.dumps(data).encode())

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/":
                self.respond(200, SHELL.encode(), "text/html; charset=utf-8")
            elif path.startswith("/site/"):
                import os
                root = os.path.abspath("var/ge-app-site")
                site.build(db.connect(db_path), root, labels=("real",))
                name = path[len("/site/"):]
                target = os.path.abspath(os.path.join(root, name))
                if os.path.commonpath((target, root)) != root:
                    return self.json(404, {"error": "not found"})
                if not os.path.isfile(target):
                    return self.json(404, {"error": "Dashboard not built"})
                kind = "text/html; charset=utf-8" if name.endswith(".html") else "application/octet-stream"
                return self.respond(200, open(target, "rb").read(), kind)
            elif path == "/api/options":
                con = db.connect(db_path)
                projects = db.rows(con, "select id,title from projects order by title")
                signals = db.rows(con, "select s.id,s.title,p.title as project_title from signals s join projects p on p.id=s.project_id where s.status='new' order by s.observed_at desc")
                experiments = db.rows(con, "select id,title,state,owner,evidence_mode from experiments where data_label='real' order by created_at desc")
                opportunities = db.rows(con, "select id,title,project_id from opportunities where data_label='real' order by created_at desc")
                tasks = db.rows(con, "select id,title,status from work_items order by title")
                decisions = db.rows(con, "select id,subject from decisions where decided_at is null order by created_at desc")
                initiatives = db.rows(con, "select c.id,c.title,c.project_id,p.title as project from campaigns c join projects p on p.id=c.project_id order by c.title")
                return self.json(200, {"projects": projects, "initiatives": initiatives, "tasks": tasks, "decisions": decisions,
                                       "signals": signals, "experiments": experiments, "opportunities": opportunities})
            else:
                return self.json(404, {"error": "not found"})

        def do_POST(self):
            path = urlparse(self.path).path
            if not path.startswith("/api/"):
                return self.json(404, {"error": "not found"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length > 100_000:
                    return self.json(413, {"error": "request too large"})
                payload = json.loads(self.rfile.read(length) or b"{}")
                con = db.connect(db_path)
                action = path.removeprefix("/api/")
                if action == "project":
                    pid = "project_" + uuid.uuid4().hex[:10]
                    work.upsert_project(con, {**payload, "id": pid, "source_ref": None})
                    oid = intelligence.create_objective(con, pid, payload.get("objective") or payload["title"],
                                                        payload.get("north_star_metric") or None, payload["owner"])
                    work.upsert_project(con, {**payload, "id": pid, "objective_id": oid, "source_ref": None})
                    result = {"message": f"Project created: {payload['title']}"}
                elif action == "initiative":
                    iid = "initiative_" + uuid.uuid4().hex[:10]
                    work.upsert_campaign(con, {**payload, "id": iid, "source_ref": None})
                    result = {"message": f"Initiative created: {payload['title']}"}
                elif action == "task":
                    external_id = "local:" + uuid.uuid4().hex
                    work.upsert_work_item(con, {**payload, "external_id": external_id, "item_type": "task",
                                                "data_label": "real", "source_ref": None})
                    result = {"message": f"Task captured with owner {payload['owner']}."}
                elif action == "task-update":
                    current = db.one(con, "select * from work_items where id = ?", payload["task_id"])
                    if not current:
                        raise ValueError("task not found")
                    work.upsert_work_item(con, {"external_id": current["external_id"], "item_type": current["item_type"],
                                                "project_id": current["project_id"], "campaign_id": current["campaign_id"],
                                                "title": current["title"], "owner": current["owner"], "ask": current["ask"],
                                                "status": payload["status"], "next_action": payload.get("next_action") or None,
                                                "due_at": current["due_at"], "source_ref": current["source_ref"],
                                                "data_label": current["data_label"]})
                    result = {"message": f"Task status updated to {payload['status']}."}
                elif action == "decision-resolve":
                    current = db.one(con, "select id from decisions where id = ? and decided_at is null", payload["decision_id"])
                    if not current:
                        raise ValueError("open decision not found")
                    intelligence.resolve_decision(con, payload["decision_id"], payload["decision"], payload["decided_by"])
                    result = {"message": "Decision resolved and recorded."}
                elif action == "decision":
                    alternatives = [x.strip() for x in payload.get("alternatives", "").split(";") if x.strip()]
                    did = intelligence.record_decision(con, payload["subject"], "strategy", payload.get("recommendation", ""),
                                                       alternatives, "real", project_id=payload["project_id"],
                                                       campaign_id=payload.get("campaign_id") or None, owner=payload["owner"],
                                                       rationale=payload.get("rationale") or None, experiment_id=payload.get("experiment_id") or None)
                    if payload.get("decision"):
                        intelligence.resolve_decision(con, did, payload["decision"], payload["owner"])
                    result = {"message": "Decision captured with owner and project."}
                elif action == "experiment":
                    statement = payload["statement"]
                    proposal = {"statement": statement, "mechanism": payload["mechanism"],
                                "primary_metric": payload["primary_metric"], "opportunity_id": payload.get("opportunity_id") or None}
                    hid = lifecycle.propose_hypothesis(con, proposal, payload["owner"], "real")
                    base = {"objective": payload["title"], "hypothesis": statement,
                            "mechanism": payload["mechanism"], "evidence_mode": payload["evidence_mode"],
                            "population": payload["population"], "primary_metric": payload["primary_metric"],
                            "daily_eligible": float(payload["daily_eligible"]),
                            "max_duration_days": int(payload["max_duration_days"]), "decision_rule": payload["decision_rule"]}
                    if base["evidence_mode"] == "optimization":
                        plan = {**base, "control": "Current experience", "treatment": "Proposed change",
                                "baseline": float(payload["baseline"]), "mde": float(payload["mde"]),
                                "sample_size_per_arm": int(payload["sample_size_per_arm"])}
                    else:
                        plan = {**base, "method": payload.get("method") or ("Customer interviews" if base["evidence_mode"] == "discovery" else "Smoke test"),
                                "target_sample": int(payload.get("target_sample") or payload["sample_size_per_arm"]),
                                "success_criteria": payload.get("success_criteria") or payload["decision_rule"]}
                        if base["evidence_mode"] == "validation":
                            if not payload.get("success_threshold"):
                                raise ValueError("validation mode requires a predeclared success threshold")
                            plan["success_threshold"] = float(payload["success_threshold"])
                    typed_plan = Plan(**plan) if plan["evidence_mode"] == "optimization" else ResearchDesign(**plan)
                    eid = lifecycle.create_experiment(con, hid, payload["title"], typed_plan, "real", "workspace",
                                                      payload["project_id"], payload.get("campaign_id") or None,
                                                      payload["owner"])
                    result = {"message": f"Experiment draft created ({eid}). Validate design and authorize before launch."}
                elif action == "signal":
                    sid = intelligence.capture_signal(con, payload["project_id"], payload["title"], payload.get("notes", ""),
                                                      payload["source"], payload["owner"])
                    result = {"message": f"Signal captured ({sid}). Qualify it when you are ready."}
                elif action == "qualify":
                    rubric = {key: int(payload[key]) for key in ("commercial_upside", "strategic_alignment", "learning_value",
                                                                  "evidence", "speed_to_signal", "resource_efficiency")}
                    out = intelligence.qualify_signal(con, payload["signal_id"], payload["title"], payload["decision_question"],
                                                      payload["owner"], rubric)
                    result = {"message": f"Opportunity prioritized ({out['id']}) · score {out['score']['score']}/100."}
                elif action == "validate":
                    f = lifecycle.validate_design(con, payload["experiment_id"], "workspace")
                    result = {"message": f"Design {'passed' if f['feasible'] else 'blocked'}: {f.get('recommendation') or f.get('reasons')}"}
                elif action == "launch":
                    eid = payload["experiment_id"]
                    env = governance.grant_envelope(con, {"action_types": ["launch_experiment"], "experiment_ids": [eid],
                                                          "channels": ["manual"]}, 0, 30, payload.get("approved_by") or "Oleena Mak")
                    out = lifecycle.launch(con, eid, "workspace-launch-" + eid, "manual", 0, "workspace")
                    if out["status"] != "done":
                        raise ValueError("Launch held: " + "; ".join(out["verdict"]["reasons"]))
                    result = {"message": f"Marked running under approval envelope {env}. No external channel was changed."}
                elif action == "evidence":
                    eid = payload["experiment_id"]
                    plan = lifecycle.plan_of(con, eid)
                    if plan["evidence_mode"] == "optimization":
                        lifecycle.record_results(con, eid, [{"arm": "control", "assigned": int(payload["control_n"]), "conversions": int(payload["control_k"])},
                                                            {"arm": "treatment", "assigned": int(payload["treatment_n"]), "conversions": int(payload["treatment_k"])}], "workspace")
                    else:
                        lifecycle.record_observation(con, eid, plan["method"], payload["summary"], payload.get("source") or "workspace",
                                                     int(payload["sample_size"]) if payload.get("sample_size") else None,
                                                     int(payload["positive_count"]) if payload.get("positive_count") else None)
                    result = {"message": "Evidence saved to the experiment record."}
                elif action == "evaluate":
                    eid = payload["experiment_id"]
                    lifecycle.complete(con, eid, "workspace")
                    out = lifecycle.evaluate(con, eid, actor="workspace")
                    result = {"message": f"Evaluated: {out['outcome_class']} — {out.get('reason', 'review evidence and decide next action')}"}
                elif action == "learning":
                    out = learning.record(con, payload["experiment_id"], {k: payload.get(k, "") for k in
                                     ("expected", "actual", "conclusion", "applicability", "remaining_uncertainty", "next_action")}, "workspace")
                    result = {"message": f"Learning recorded ({out['id']}); validated={out['validated']}. Decide whether to ship, iterate or stop."}
                elif action == "route":
                    req = {"action_type": payload["action_type"], "amount": float(payload.get("amount") or 0),
                           "channel": payload.get("channel") or None,
                           "payload": {"context": payload.get("context", "")}}
                    verdict = governance.authorize(con, req)
                    rid = "route_" + uuid.uuid4().hex[:10]
                    with con:
                        db.event(con, "workspace-router", "decision_route", rid, verdict["decision"],
                                 action_type=req["action_type"], tier=verdict.get("tier"),
                                 policy_version=verdict["policy_version"], reasons=verdict["reasons"],
                                 context=payload.get("context", ""))
                    result = {**verdict, "route_id": rid}
                else:
                    return self.json(404, {"error": "unknown action"})
                site.build(con, "var/ge-app-site", labels=("real",))
                return self.json(200, result)
            except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
                return self.json(400, {"error": str(exc)})

    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    return server


def serve(db_path: str, host: str = "127.0.0.1", port: int = 8765):
    con = db.connect(db_path)
    site.build(con, "var/ge-app-site", labels=("real",))
    server = create_server(db_path, host, port)
    print(f"Growth R&D Workspace running at http://{host}:{port} (database: {db_path})")
    print("Local-only server. Press Ctrl-C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nWorkspace stopped.")
    finally:
        server.server_close()
