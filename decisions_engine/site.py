"""Static, project-first portfolio dashboard generated from the database. Five pages + one per experiment.

Every number is computed from records (metrics.py); every aggregate links to the records behind it.
Data labels (real / simulated / demo) are shown on every record and filterable.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import time
from pathlib import Path

from . import db, evals, metrics

E = html.escape
PAGES = [("index.html", "Overview"), ("work.html", "Work"), ("experiments.html", "Experiments"),
         ("decisions.html", "Decisions"), ("learnings.html", "Learnings"), ("agents.html", "Agents")]

CSS = """
:root{--fg:#172b25;--muted:#64736d;--border:#dce5df;--bg:#f3f6f3;--panel:#fff;--subtle:#e9efeb;--accent:#d94b38;--green:#247553;--red:#b93838;--amber:#a96820;--purple:#6655a4}
*{box-sizing:border-box}body{margin:0;font:15px/1.55 Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:var(--fg);background:var(--bg)}a{color:var(--green);text-decoration:none}a:hover{text-decoration:underline}
header{border-bottom:1px solid var(--border);background:#173b31;color:#f8faf7}.wrap{max-width:1180px;margin:0 auto;padding:0 24px}.title{display:flex;align-items:center;gap:8px;padding:16px 0 8px;font-size:18px}.title b{font-weight:700}.title .repo{color:#ffb25b}.title .muted{color:#c4d4ca!important}.pill{border:1px solid #6e8b7e;border-radius:2em;padding:0 9px;font-size:12px;color:#e4eee8;background:#244c40}nav{display:flex;gap:4px}nav a{padding:8px 14px;color:#e4eee8;border-bottom:2px solid transparent;font-size:14px}nav a.on{border-color:#ff765d;font-weight:700}nav a:hover{text-decoration:none;background:#244c40;border-radius:6px 6px 0 0}
main{padding:28px 0 64px}h2{font-size:17px;margin:30px 0 12px;font-weight:700;letter-spacing:-.01em}h1{font-size:30px;letter-spacing:-.03em;margin:0 0 6px}.sub{color:var(--muted);margin:0 0 18px}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}@media(max-width:900px){.grid{grid-template-columns:repeat(2,1fr)}}
.card{border:1px solid var(--border);border-radius:12px;padding:15px 17px;background:var(--panel);box-shadow:0 2px 6px #173b3109}.card .k{color:var(--muted);font-size:12px}.card .v{font-size:24px;font-weight:700;margin:3px 0;color:var(--fg)}.card .n{color:var(--muted);font-size:12px}.card.north{border-color:#72a58c;box-shadow:inset 4px 0 0 var(--green),0 2px 6px #173b3109}
table{width:100%;border-collapse:collapse;border:1px solid var(--border);border-radius:10px;overflow:hidden;background:#fff}th,td{text-align:left;padding:10px 12px;border-top:1px solid var(--border);vertical-align:top;font-size:13px}th{background:var(--subtle);font-weight:700;border-top:0;color:#445a50}
.lbl{display:inline-block;font-size:11px;font-weight:700;border-radius:2em;padding:1px 8px;border:1px solid}.lbl.real{color:var(--green);border-color:#78b797;background:#e7f4ec}.lbl.simulated{color:var(--purple);border-color:#b4a7de;background:#f1edfa}.lbl.demo{color:var(--muted);border-color:var(--border);background:var(--subtle)}.st{font-size:12px;border-radius:2em;padding:2px 9px;background:#edf2ee;border:1px solid var(--border)}
.c-positive{color:var(--green);font-weight:700}.c-negative{color:var(--red);font-weight:700}.c-neutral{color:var(--accent);font-weight:700}.c-inconclusive{color:var(--amber);font-weight:700}.c-invalid{color:var(--red);font-weight:700;text-decoration:underline dotted}.muted{color:var(--muted)}.mono{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12px}.filters{display:flex;gap:8px;margin:0 0 10px}.filters select{font:inherit;padding:6px 8px;border:1px solid var(--border);border-radius:6px;background:#fff}.note{border:1px solid #dfb26f;border-left:4px solid #d88935;background:#fff5e8;padding:12px 15px;border-radius:8px;margin:12px 0}.two{display:grid;grid-template-columns:1fr 1fr;gap:16px}@media(max-width:900px){.two{grid-template-columns:1fr}}footer{border-top:1px solid var(--border);color:var(--muted);font-size:12px;padding:16px 0}
.hero{background:#173b31;color:#f7faf6;border-radius:18px;padding:28px 32px;margin-bottom:20px;display:flex;justify-content:space-between;gap:24px;align-items:end}.hero h1{font:500 38px/1.08 Georgia,serif;max-width:650px;margin:10px 0}.hero p{color:#c8d7ce;max-width:600px;margin:0}.eyebrow{text-transform:uppercase;letter-spacing:.13em;font-size:11px;color:#ffb25b;font-weight:700}.action{display:inline-block;border-radius:999px;padding:11px 17px;background:#e25a43;color:#fff;font-weight:700;white-space:nowrap}.action:hover{background:#c64b38;text-decoration:none}.workflow{display:grid;grid-template-columns:repeat(4,1fr);gap:0;border:1px solid var(--border);border-radius:12px;overflow:hidden;background:white}.workflow a{padding:13px 16px;color:var(--fg);font-size:13px;border-right:1px solid var(--border)}.workflow a:last-child{border-right:0}.workflow b{display:block;color:var(--green);font-size:11px;letter-spacing:.07em;text-transform:uppercase}.metrics-row{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:18px 0}.metric-tile{padding:16px 18px;background:#fff;border:1px solid var(--border);border-radius:12px}.metric-tile strong{font-size:27px;display:block}.metric-tile span{font-size:12px;color:var(--muted)}.section-head{display:flex;align-items:baseline;justify-content:space-between;margin:26px 0 10px}.section-head h2{margin:0}.section-head a{font-size:13px;font-weight:650}.project-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}.project-card{padding:16px;background:white;border:1px solid var(--border);border-radius:12px}.project-card h3{margin:0 0 4px;font-size:16px}.project-card p{font-size:13px;color:var(--muted);margin:0 0 12px}.project-card .project-meta{display:flex;gap:8px;flex-wrap:wrap}.feed{display:grid;gap:8px}.feed-item{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;padding:12px 14px;border:1px solid var(--border);background:#fff;border-radius:10px}.feed-item p{margin:3px 0 0;font-size:12px;color:var(--muted)}.empty{padding:20px;border:1px dashed #a9bbb0;border-radius:12px;background:#fbfdfb;color:var(--muted);font-size:13px}.attention{border-left:3px solid var(--accent)}@media(max-width:800px){.hero{display:block}.hero .action{margin-top:18px}.workflow{grid-template-columns:repeat(2,1fr)}.workflow a:nth-child(2){border-right:0}.metrics-row{grid-template-columns:repeat(2,1fr)}.project-grid{grid-template-columns:1fr}}
"""

LEVELS = ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"]


def lbl(x):
    return f'<span class="lbl {E(x)}">{E(x)}</span>'


def cls(c):
    return f'<span class="c-{E(c)}">{E(c)}</span>' if c else '<span class="muted">no result</span>'


def pct(x, d=1):
    return "n/a" if x is None else f"{100 * x:.{d}f}%"


def page(title, active, body, generated):
    tabs = "".join(f'<a href="{f}" class="{"on" if f == active else ""}">{n}</a>' for f, n in PAGES)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)} · Growth R&amp;D Engine</title><meta http-equiv="refresh" content="15"><style>{CSS}</style></head><body>
<header><div class="wrap"><div class="title"><b class="repo">Growth R&amp;D</b>
<span class="pill">Personal project engine</span></div><nav>{tabs}</nav></div></header>
<main><div class="wrap">{body}</div></main>
<footer><div class="wrap">Generated {E(generated)} from the engine database. Every number is computed from records; labels:
{lbl('real')} measured, {lbl('simulated')} seeded simulator with a known true effect, {lbl('demo')} fictional narrative
records. Methods: docs/METHODS.md.</div></footer></body></html>"""


# ---------------------------------------------------------------- charts (inline SVG, no JS)

def heatmap(days: dict, today: dt.date) -> str:
    start = today - dt.timedelta(days=(today.weekday() + 1) % 7 + 52 * 7)  # a Sunday, 53 columns back
    cells, x = [], 0
    d = start
    total = 0
    while d <= today:
        col = (d - start).days // 7
        row = (d.weekday() + 1) % 7
        n = days.get(d.isoformat(), 0)
        total += n
        lvl = 0 if n == 0 else 1 if n == 1 else 2 if n == 2 else 3 if n <= 4 else 4  # fixed bins, comparable across weeks
        cells.append(f'<rect x="{col * 13}" y="{row * 13 + 14}" width="10" height="10" rx="2" fill="{LEVELS[lvl]}">'
                     f'<title>{n} decision{"s" if n != 1 else ""} on {d.isoformat()}</title></rect>')
        x = col
        d += dt.timedelta(days=1)
    months = []
    m = start.replace(day=1)
    while m <= today:
        if m >= start:
            months.append(f'<text x="{((m - start).days // 7) * 13}" y="9" font-size="9" fill="#59636e">{m.strftime("%b")}</text>')
        m = (m + dt.timedelta(days=32)).replace(day=1)
    W = (x + 1) * 13
    lx = W - 5 * 13 - 26
    legend = "".join(f'<rect x="{lx + i * 13}" y="{7 * 13 + 20}" width="10" height="10" rx="2" fill="{c}"/>'
                     for i, c in enumerate(LEVELS))
    return (f'<div class="card"><div class="k">{total} resolved decisions in the last year · meaningful decisions only'
            f' (no tasks, no tool calls) · UTC</div><svg viewBox="0 0 {(x + 1) * 13} {7 * 13 + 34}" width="100%">'
            f'{"".join(months)}{"".join(cells)}<text x="{lx - 4}" y="{7 * 13 + 29}" font-size="9" fill="#59636e" text-anchor="end">'
            f'Less</text>{legend}<text x="{lx + 5 * 13 + 1}" y="{7 * 13 + 29}" font-size="9" fill="#59636e">More</text>'
            f'</svg></div>')


def throughput_chart(weeks: list[dict]) -> str:
    w, h, pad = 640, 170, 28
    mx = max([x["decisions"] for x in weeks] + [1])
    bw = (w - 2 * pad) / len(weeks)
    bars, pts = [], []
    for i, x in enumerate(weeks):
        bh = (h - 2 * pad) * x["decisions"] / mx
        bx = pad + i * bw + 6
        bars.append(f'<rect x="{bx:.0f}" y="{h - pad - bh:.0f}" width="{bw - 12:.0f}" height="{bh:.0f}" fill="#40c463">'
                    f'<title>week of {x["week_start"]}: {x["decisions"]} decisions, {x["actions"]} actions</title></rect>'
                    f'<text x="{bx + (bw - 12) / 2:.0f}" y="{h - 10}" font-size="9" text-anchor="middle" fill="#59636e">'
                    f'{x["week_start"][5:]}</text>')
        if x["errors_per_100"] is not None:
            pts.append((bx + (bw - 12) / 2, h - pad - (h - 2 * pad) * min(x["errors_per_100"], 20) / 20, x["errors_per_100"]))
    line = ""
    if pts:
        line = '<polyline fill="none" stroke="#d1242f" stroke-width="2" points="' + " ".join(f"{a:.0f},{b:.0f}" for a, b, _ in pts)
        line += '"/>' + "".join(f'<circle cx="{a:.0f}" cy="{b:.0f}" r="3" fill="#d1242f"><title>{v:.1f} errors per 100 '
                                f'actions</title></circle>' for a, b, v in pts)
    return (f'<div class="card"><div class="k">Weekly decisions (bars) vs errors per 100 actions (red line, 0-20 scale)'
            f'</div><svg viewBox="0 0 {w} {h}" width="100%">{"".join(bars)}{line}</svg></div>')


def ci_plot(lo, hi, est, mde, width=360):
    span = max(abs(lo), abs(hi), abs(mde)) * 1.3 or 0.01
    x = lambda v: width / 2 + (width / 2 - 10) * v / span
    return (f'<svg viewBox="0 0 {width} 44" width="{width}"><line x1="{x(0):.0f}" y1="4" x2="{x(0):.0f}" y2="34" stroke="#59636e"/>'
            f'<line x1="{x(mde):.0f}" y1="4" x2="{x(mde):.0f}" y2="34" stroke="#1a7f37" stroke-dasharray="3,3"/>'
            f'<line x1="{x(lo):.0f}" y1="20" x2="{x(hi):.0f}" y2="20" stroke="#0969da" stroke-width="3"/>'
            f'<circle cx="{x(est):.0f}" cy="20" r="5" fill="#0969da"/><text x="{x(0):.0f}" y="43" font-size="9" '
            f'text-anchor="middle" fill="#59636e">0</text><text x="{x(mde):.0f}" y="43" font-size="9" text-anchor="middle" '
            f'fill="#1a7f37">MDE</text></svg>')


# ---------------------------------------------------------------- pages

def build(con, out_dir="site", labels=("real", "simulated", "demo")) -> list[str]:
    out = Path(out_dir)
    (out / "exp").mkdir(parents=True, exist_ok=True)
    gen = db.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    portfolio_metrics = metrics.compute(con, labels)
    written = []

    def write(name, html_):
        (out / name).write_text(html_)
        written.append(str(out / name))

    exps = db.rows(con, "select x.*, h.statement, p.title as project_title, c.title as campaign_title,"
                        " (select outcome_class from analyses a where a.experiment_id = x.id order by"
                        " a.id desc limit 1) as outcome from experiments x join hypotheses h on h.id = x.hypothesis_id"
                        " left join projects p on p.id = x.project_id left join campaigns c on c.id = x.campaign_id"
                        " order by x.created_at")
    label_sql = ",".join(f"'{x}'" for x in labels if x in ("real", "simulated", "demo")) or "'real'"
    signals = db.rows(con, "select s.*, p.title as project_title from signals s left join projects p on p.id=s.project_id"
                           f" where s.data_label in ({label_sql}) order by s.observed_at desc limit 12")
    opportunities = db.rows(con, "select o.*, p.title as project_title from opportunities o left join projects p on p.id=o.project_id"
                                 f" where o.data_label in ({label_sql}) order by o.created_at desc limit 12")

    # Portfolio overview: orient around the user's work and the next move, not legacy decision analytics.
    project_rows = db.rows(con, f"select p.*, (select count(*) from experiments x where x.project_id=p.id and x.data_label in ({label_sql})) as experiment_count,"
                           f" (select count(*) from signals s where s.project_id=p.id and s.status='new' and s.data_label in ({label_sql})) as signal_count,"
                           f" (select count(*) from opportunities o where o.project_id=p.id and o.status='prioritized' and o.data_label in ({label_sql})) as opportunity_count"
                           f" from projects p where p.status not in ('completed','archived') order by p.updated_at desc")
    visible_experiments = [x for x in exps if x["data_label"] in labels]
    real_decisions = db.rows(con, f"select * from decisions where data_label in ({label_sql}) order by case when decided_at is null then 0 else 1 end, created_at desc limit 8")
    real_learnings = db.rows(con, f"select l.*,x.title as experiment_title from learnings l left join experiments x on x.id=l.experiment_id where l.data_label in ({label_sql}) order by l.created_at desc limit 5")
    open_decisions = sum(1 for d in real_decisions if not d["decided_at"])
    live_experiments = [x for x in visible_experiments if x["state"] in ("running", "blocked", "proposed", "validated", "completed")]
    metric_tiles = f"""<div class="metrics-row">
<div class="metric-tile"><strong>{len(project_rows)}</strong><span>Active projects</span></div>
<div class="metric-tile"><strong>{sum(1 for s in signals if s['status']=='new')}</strong><span>Signals to review</span></div>
<div class="metric-tile"><strong>{sum(1 for o in opportunities if o['status']=='prioritized')}</strong><span>Prioritized opportunities</span></div>
<div class="metric-tile"><strong>{E(portfolio_metrics['learning_velocity']['display'])}</strong><span>Learning velocity · validated learnings per week</span></div>
</div>"""
    project_cards = "".join(f'''<article class="project-card"><h3>{E(p["title"])}</h3><p>{E(p["description"] or "Personal project")}</p>
<div class="project-meta"><span class="st">{E(p["status"])}</span><span class="st">{p["signal_count"]} signals</span><span class="st">{p["opportunity_count"]} opportunities</span><span class="st">{p["experiment_count"]} experiments</span></div>
<p>Owner · {E(p["owner"])}</p></article>''' for p in project_rows)
    signal_feed = "".join(f'<div class="feed-item"><div><b>{E(s["title"])}</b><p>{E(s["source"] or "No source noted")} · {E(s["project_title"] or "Unassigned project")} · {E(s["owner"] or "Unassigned")}</p></div><span class="st">{E(s["status"])}</span></div>' for s in signals[:6])
    opportunity_feed = "".join(f'<div class="feed-item"><div><b>{E(o["title"])}</b><p>{E(o["decision_question"] or "Decision question not recorded")} · {E(o["project_title"] or "Unassigned project")}</p></div><span class="st">{o["opportunity_score"]:.0f} / 100</span></div>' for o in opportunities[:6])
    experiment_feed = "".join(f'<div class="feed-item"><div><b><a href="exp/{E(x["id"])}.html">{E(x["title"])}</a></b><p>{E(x["project_title"] or "No project")} · {E(x["owner"] or "Unassigned")} · {E(x["evidence_mode"])}</p></div><span class="st">{E(x["state"])}</span></div>' for x in live_experiments[:8])
    decision_feed = "".join(f'<div class="feed-item attention"><div><b>{E(d["subject"])}</b><p>{E(d["project_id"] or "Project not linked")} · {E(d["owner"] or "Unassigned")}</p></div><span class="st">{"Open" if not d["decided_at"] else E(d["decision"] or "Resolved")}</span></div>' for d in real_decisions[:6])
    learning_feed = "".join(f'<div class="feed-item"><div><b>{E(l["conclusion"])}</b><p>{E(l["experiment_title"] or "Experiment")} · {E(l["outcome_class"] or "unclassified")}</p></div><span class="st">{"Validated" if l["validated"] else "Directional"}</span></div>' for l in real_learnings)
    body = f"""<section class="hero"><div><div class="eyebrow">Your growth R&amp;D portfolio</div><h1>Make the next bet easier to see.</h1>
<p>Signals become opportunities. Opportunities become experiments. Experiments create evidence for the next decision.</p></div>
<a class="action" href="../#capture">＋ Capture a signal</a></section>
<div class="workflow"><a href="../#capture"><b>01 · Observe</b>Capture signal</a><a href="../#prioritize"><b>02 · Prioritize</b>Score opportunity</a><a href="../#design"><b>03 · Test</b>Design &amp; authorize</a><a href="../#learn"><b>04 · Learn</b>Evaluate &amp; decide</a></div>
{metric_tiles}
<div class="section-head"><h2>Projects</h2><a href="work.html">All project records →</a></div>
<div class="project-grid">{project_cards or '<div class="empty">No active projects yet. Start by creating a project in the workspace, then capture its first signal.</div>'}</div>
<div class="section-head"><h2>Experiments in motion</h2><a href="experiments.html">Experiment registry →</a></div>
<div class="feed">{experiment_feed or '<div class="empty">No experiments yet. Qualify an opportunity, then create a discovery, validation, or optimization test.</div>'}</div>
<div class="two"><div><div class="section-head"><h2>Signals to look at</h2><a href="../#capture">Capture another →</a></div><div class="feed">{signal_feed or '<div class="empty">No captured signals. Start with a customer observation, market change, or idea.</div>'}</div>
<div class="section-head"><h2>Prioritized opportunities</h2></div><div class="feed">{opportunity_feed or '<div class="empty">No qualified opportunities yet. Score signals against upside, alignment, learning, evidence, speed, and effort.</div>'}</div></div>
<div><div class="section-head"><h2>Decisions needing an owner</h2><a href="decisions.html">Decision log →</a></div><div class="feed">{decision_feed or '<div class="empty">No decisions have been logged yet.</div>'}</div>
<div class="section-head"><h2>Latest learnings</h2><a href="learnings.html">Learning log →</a></div><div class="feed">{learning_feed or '<div class="empty">No experiment learnings yet. Record what the evidence changed and what remains uncertain.</div>'}</div></div></div>
<p class="sub">{open_decisions} open decisions in the records shown above · local SQLite source of truth · dashboard refreshes from current records.</p>"""
    write("index.html", page("Overview", "index.html", body, gen))

    # Experiments + detail pages
    rows = []
    for x in exps:
        rows.append(f'<tr data-mode="{x["evidence_mode"]}" data-state="{x["state"]}" data-label="{x["data_label"]}">'
                    f'<td><a href="exp/{x["id"]}.html">{E(x["title"])}</a><div class="muted">{E(x["statement"])}</div></td>'
                    f'<td>{E(x["evidence_mode"])}</td><td><span class="st">{E(x["state"])}</span></td>'
                    f'<td>{E(x["owner"] or "unassigned")}<div class="muted">{E(x["project_title"] or "")}'
                    f' · {E(x["campaign_title"] or "")}</div></td><td>{cls(x["outcome"])}</td>'
                    f'<td>{lbl(x["data_label"])}</td></tr>')
        write(f'exp/{x["id"]}.html', experiment_page(con, x, gen))
    sims = db.rows(con, "select * from sim_runs order by id")
    def observed(j):
        if "curve" in j:
            return "<br>".join(f'{c["loss"]:.0%} lost: {pct(c["detected"], 0)} caught' for c in j["curve"]) + \
                f'<br><span class="muted">false alarms {pct(j["false_alarm_rate"], 0)}</span>'
        return pct(j["rate"])

    sim_rows = "".join(f'<tr><td>{E(s["name"])}</td><td>{s["n_runs"]}</td><td>{observed(json.loads(s["summary_json"]))}</td>'
                       f'<td>{E(str(json.loads(s["summary_json"]).get("target", "")))}</td><td>{"pass" if json.loads(s["summary_json"])["pass"] else "FAIL"}</td>'
                       f'<td class="muted">{E(json.loads(s["summary_json"]).get("note", ""))}</td><td>{lbl("simulated")}</td></tr>'
                       for s in sims)
    body = f"""<h1>Experiment portfolio</h1><p class="sub">Backlog, running and completed experiments. Each links to its
locked preregistration, feasibility, result with intervals, validity checks, learning and audit trail.</p>
<div class="filters"><select id="fm"><option value="">All modes</option><option>discovery</option><option>validation</option>
<option>optimization</option></select><select id="fl"><option value="">All labels</option><option>real</option><option>simulated</option>
<option>demo</option></select></div>
<table id="t"><tr><th>Experiment</th><th>Evidence mode</th><th>State</th><th>Owner / project</th><th>Outcome</th><th>Data</th></tr>{"".join(rows)}</table>
<h2>Statistical self-checks</h2><p class="sub">The simulator knows the true effect, so these check the engine itself.</p>
<table><tr><th>Study</th><th>Runs</th><th>Observed</th><th>Target</th><th>Check</th><th>Note</th><th>Data</th></tr>{sim_rows}</table>
<script>const f=()=>{{const m=fm.value,l=fl.value;for(const r of t.querySelectorAll('tr[data-mode]'))r.style.display=
(!m||r.dataset.mode==m)&&(!l||r.dataset.label==l)?'':'none'}};fm.onchange=fl.onchange=f</script>"""
    write("experiments.html", page("Experiments", "experiments.html", body, gen))

    # Decisions
    decs = db.rows(con, "select * from decisions order by created_at")
    drows = []
    for d in decs:
        q = json.loads(d["quality_json"]) if d["quality_json"] else None
        qcell = (f'{"pass" if q["pass"] else "fail"} · weakest: {E(q["weakest"])} ({q["scores"][q["weakest"]]})<div class="muted">'
                 + " ".join(f"{k[:4]} {v}" for k, v in q["scores"].items()) + "</div>") if q else '<span class="muted">not scored</span>'
        alts = ", ".join(json.loads(d["alternatives_json"] or "[]"))
        link = f'<a href="exp/{d["experiment_id"]}.html">experiment</a>' if d["experiment_id"] else ""
        drows.append(f'<tr><td>{E(d["subject"])}<div class="muted">{link}</div></td>'
                     f'<td>{E(d["owner"] or d["decided_by"] or "unassigned")}<div class="muted">{E(d["project_id"] or "")}'
                     f' · {E(d["campaign_id"] or "")}</div></td><td>{E(d["recommendation"] or "")}'
                     f'<div class="muted">{E(d["rationale"] or "")}</div>'
                     f'<div class="muted">alternatives: {E(alts)}</div></td><td>{qcell}</td><td>{E(d["decision"] or "open")}'
                     f'<div class="muted">{E(d["decided_by"] or "")}</div></td><td>{lbl(d["data_label"])}</td></tr>')
    ex = db.rows(con, "select * from executions order by id")
    xrows = "".join(f'<tr><td class="mono">{E(e["idempotency_key"])}</td><td>{E(e["action_type"])}</td><td>{e["amount"]:.0f}</td>'
                    f'<td><span class="st">{E(e["status"])}</span></td><td class="muted">{E("; ".join(json.loads(e["verdict_json"])["reasons"]))}'
                    f' · {E(json.loads(e["verdict_json"])["policy_version"])}</td></tr>' for e in ex)
    envs = db.rows(con, "select e.*, (select coalesce(sum(amount),0) from spend_ledger s where s.envelope_id = e.id) as spent"
                        " from envelopes e order by created_at")
    erows = "".join(f'<tr><td class="mono">{E(e["id"])}</td><td class="mono">{E(e["scope_json"])}</td><td>${e["spent"]:.0f} / '
                    f'${e["budget_cap"]:.0f}</td><td>{E(e["expires_at"][:10])}</td><td>{"revoked" if e["revoked_at"] else "active"}</td>'
                    f'<td>{E(e["approved_by"])}</td></tr>' for e in envs)
    body = f"""<h1>Decision registry</h1><p class="sub">Recommendations, alternatives, pre-outcome quality rubric (weakest link,
minimum 3 on every dimension), resolution and the policy record of every action agents attempted.</p>
<table><tr><th>Decision</th><th>Owner / project</th><th>Recommendation</th><th>Quality (before outcome)</th><th>Resolution</th><th>Data</th></tr>{"".join(drows)}</table>
<h2>Approval envelopes</h2><p class="sub">A human approves a frame once (scope, budget cap, expiry); the engine enforces it at
execution time and can revoke it.</p><table><tr><th>Envelope</th><th>Scope</th><th>Spent / cap</th><th>Expires</th><th>Status</th>
<th>Approved by</th></tr>{erows}</table>
<h2>Execution log</h2><p class="sub">Every attempted action, authorized at execution with its policy version. Retries with the same
key replay the first outcome: no duplicate actions.</p><table><tr><th>Idempotency key</th><th>Action</th><th>$</th><th>Status</th>
<th>Why</th></tr>{xrows}</table>"""
    write("decisions.html", page("Decisions", "decisions.html", body, gen))

    # Learnings
    lrn = db.rows(con, "select l.*, x.title from learnings l left join experiments x on x.id = l.experiment_id order by l.created_at")
    lrows = "".join(f'<tr><td>{E(r["conclusion"])}<div class="muted">{E(r["applicability"] or "")}</div></td><td>{cls(r["outcome_class"])}'
                    f'<div class="muted">{E(r["claim_type"] or "")}</div></td><td>{"validated" if r["validated"] else E(r["kind"])}</td>'
                    f'<td>{E(r["next_action"])}</td><td><a href="exp/{r["experiment_id"]}.html">{E(r["title"])}</a></td>'
                    f'<td>{lbl(r["data_label"])}</td></tr>' for r in lrn)
    bel = db.rows(con, "select * from beliefs order by created_at")
    brows = []
    for b in bel:
        ups = db.rows(con, "select * from belief_updates where belief_id = ? order by id", b["id"])
        hist = " → ".join([f'{ups[0]["before"]:.2f}'] + [f'{u["after"]:.2f}' for u in ups]) if ups else f'{b["confidence"]:.2f}'
        why = "; ".join(u["reason"] for u in ups)
        brows.append(f'<tr><td>{E(b["claim"])}</td><td class="mono">{hist}</td><td class="muted">{E(why)}</td><td>{lbl(b["data_label"])}</td></tr>')
    follow = db.rows(con, "select h.id, h.statement, h.parent_learning_id, l.conclusion from hypotheses h join learnings l on"
                          " l.id = h.parent_learning_id")
    frows = "".join(f'<tr><td>{E(f["conclusion"])}</td><td>→</td><td>{E(f["statement"])}</td></tr>' for f in follow)
    body = f"""<h1>Learning repository</h1><p class="sub">Only valid, informative results from causal or demand tests count as
validated learning. Invalid results become operational learnings; discovery stays directional.</p>
<table><tr><th>Learning</th><th>Outcome</th><th>Status</th><th>Next action</th><th>Source</th><th>Data</th></tr>{lrows}</table>
<h2>Beliefs</h2><p class="sub">Confidence moves by a documented rule (causal evidence 0.5 of the way, demand 0.3, directional 0).
Subjective confidence, not a statistical posterior.</p><table><tr><th>Claim</th><th>Confidence</th><th>Why it moved</th><th>Data</th></tr>{"".join(brows)}</table>
<h2>Follow-up experiments</h2><p class="sub">The adaptive loop: evidence that changed a belief seeds the next hypothesis.</p>
<table><tr><th>Learning</th><th></th><th>Next hypothesis</th></tr>{frows}</table>"""
    write("learnings.html", page("Learnings", "learnings.html", body, gen))

    # Agents
    reps = [evals.report(con, e) for e in evals.EVALUATORS if db.one(con, "select 1 as x from eval_results where evaluator = ?", e)]
    def brier_cell(r):
        return "n/a" if not r["calibration"] else f'{r["calibration"]["brier"]:.3f} <span class="muted">(n={r["calibration"]["n"]})</span>'

    arows = "".join(f'<tr><td>{E(r["evaluator"])}</td><td>{r["n"]}</td><td>{pct(r["accuracy"], 0)} <span class="muted">'
                    f'[{pct(r["ci95"][0], 0)}, {pct(r["ci95"][1], 0)}]</span></td><td>{r["false_ship"]}</td><td>{r["severe_errors"]}</td>'
                    f'<td>{brier_cell(r)}</td>'
                    f'<td>{E(r["autonomy"]["level"])}<div class="muted">{E(r["autonomy"]["why"])}</div></td></tr>' for r in reps)
    fc = db.rows(con, "select * from forecasts where resolved_at is not null")
    runs = db.rows(con, "select agent, model, prompt_version, count(*) as n, sum(input_tokens) as i, sum(output_tokens) as o,"
                        " sum(cost_usd) as c, max(cost_is_estimate) as est, data_label from agent_runs group by agent, model,"
                        " prompt_version, data_label")
    rrows = "".join(f'<tr><td>{E(r["agent"])}</td><td class="mono">{E(r["model"] or "")} · {E(r["prompt_version"] or "")}</td>'
                    f'<td>{r["n"]}</td><td>{(r["i"] or 0) + (r["o"] or 0):,}</td><td>${(r["c"] or 0):.2f}{" est." if r["est"] else ""}</td>'
                    f'<td>{lbl(r["data_label"])}</td></tr>' for r in runs)
    mrows = "".join(f'<tr><td>{E(d["name"])}</td><td>v{d["version"]}</td><td>{E(d["definition"])}</td><td>{E(d["better"])}</td></tr>'
                    for d in metrics.dictionary())
    body = f"""<h1>Agent performance</h1><p class="sub">Correctness against known ground truth, not agreement. Autonomy is earned
per evaluator and decision type from the lower bound of accuracy; one severe error (shipping a harmful change) caps it.</p>
<table><tr><th>Evaluator</th><th>n</th><th>Accuracy [95% CI]</th><th>False ships</th><th>Severe</th><th>Brier</th><th>Autonomy</th></tr>{arows}</table>
<p class="muted">Decision type: ship after an A/B test. 100 simulated cases with true effects of −2, 0, +1 and +2.5 points
(MDE 2 points). Brier: the evaluator's stated probability that the true lift is above zero.</p>
<h2>Forecasts</h2><p class="sub">Probabilities stated before launch, scored when resolved. n = {len(fc)}: too few to judge calibration;
shown for transparency.</p>
<h2>Runs and cost</h2><table><tr><th>Agent</th><th>Model · prompt</th><th>Runs</th><th>Tokens</th><th>Cost</th><th>Data</th></tr>{rrows}</table>
<h2 id="metrics">Metric dictionary</h2><table><tr><th>Metric</th><th>Version</th><th>Definition</th><th>Better</th></tr>{mrows}</table>"""
    write("agents.html", page("Agents", "agents.html", body, gen))

    # Operating work: the Heptabase backlog mirror plus engine-owned records.
    projects = db.rows(con, "select * from projects order by status, title")
    campaigns = db.rows(con, "select c.*, p.title as project_title from campaigns c join projects p on p.id=c.project_id"
                            " order by c.status, c.title")
    work = db.rows(con, "select w.*, p.title as project_title, c.title as campaign_title from work_items w"
                        " join projects p on p.id=w.project_id left join campaigns c on c.id=w.campaign_id"
                        " order by case when lower(w.status) in ('done','complete','completed','cancelled','canceled')"
                        " then 1 else 0 end, w.updated_at desc")
    formal_decisions = db.rows(con, "select * from decisions order by case when decided_at is null then 0 else 1 end,"
                                    " created_at desc")
    project_rows = "".join(
        f'<tr><td>{E(r["title"])}<div class="muted mono">{E(r["id"])}</div></td><td>{E(r["owner"])}</td>'
        f'<td><span class="st">{E(r["status"])}</span></td><td>{E(r["description"] or "")}</td></tr>' for r in projects)
    campaign_rows = "".join(
        f'<tr><td>{E(r["title"])}<div class="muted mono">{E(r["id"])}</div></td><td>{E(r["project_title"])}</td>'
        f'<td>{E(r["owner"])}</td><td><span class="st">{E(r["status"])}</span></td></tr>' for r in campaigns)
    item_rows = []
    for r in work:
        campaign = f' · {E(r["campaign_title"])}' if r["campaign_title"] else ""
        source = f' · <a href="{E(r["source_ref"])}">source</a>' if (
            r["source_ref"] and r["source_ref"].startswith("https://")) else ""
        item_rows.append(
            f'<tr><td>{E(r["title"])}<div class="muted">{E(r["item_type"])} · {E(r["project_title"])}'
            f'{campaign}</div></td><td>{E(r["owner"])}</td><td><span class="st">{E(r["status"])}</span>'
            f'<div class="muted">{E(r["ask"] or "")}</div></td><td>{E(r["next_action"] or "")}</td>'
            f'<td>{E(r["due_at"] or "")}</td><td>{lbl(r["data_label"])}{source}</td></tr>')
    item_rows = "".join(item_rows)
    formal_rows = "".join(
        f'<tr><td>{E(r["subject"])}<div class="muted">{E(r["kind"])}</div></td>'
        f'<td>{E(r["owner"] or r["decided_by"] or "unassigned")}</td>'
        f'<td><span class="st">{"resolved" if r["decided_at"] else "open"}</span></td>'
        f'<td>{E(r["decision"] or r["recommendation"] or "")}</td>'
        f'<td>{E(r["project_id"] or "")} · {E(r["campaign_id"] or "")}</td>{"<td>" + lbl(r["data_label"]) + "</td>"}</tr>'
        for r in formal_decisions)
    experiment_rows = "".join(
        f'<tr><td><a href="exp/{E(r["id"])}.html">{E(r["title"])}</a><div class="muted mono">{E(r["id"])}</div></td>'
        f'<td>{E(r["owner"] or "unassigned")}</td><td><span class="st">{E(r["state"])}</span></td>'
        f'<td>{E(r["project_title"] or "")} · {E(r["campaign_title"] or "")}</td><td>{lbl(r["data_label"])}</td></tr>'
        for r in exps)
    body = f"""<h1>Work registry</h1><p class="sub">Projects, campaigns and the current operating queue. Heptabase remains the
backlog source; this page is its dashboard mirror alongside engine decisions and experiment records. Updated from the
SQLite record each time the site rebuilds.</p>
<h2>Projects</h2><table><tr><th>Project</th><th>Owner</th><th>Status</th><th>Description</th></tr>
{project_rows or '<tr><td colspan="4" class="muted">No projects synced yet.</td></tr>'}</table>
<h2>Campaigns</h2><table><tr><th>Campaign</th><th>Project</th><th>Owner</th><th>Status</th></tr>
{campaign_rows or '<tr><td colspan="4" class="muted">No campaigns registered yet.</td></tr>'}</table>
<h2>Inbox work items</h2><table><tr><th>Task / decision</th><th>Owner</th><th>Status / ask</th><th>Next action</th><th>Due</th><th>Data</th></tr>
{item_rows or '<tr><td colspan="6" class="muted">No inbox items synced yet.</td></tr>'}</table>
<h2>Engine decisions</h2><table><tr><th>Decision</th><th>Owner</th><th>Status</th><th>Choice / recommendation</th><th>Project / campaign</th><th>Data</th></tr>
{formal_rows or '<tr><td colspan="6" class="muted">No decisions recorded yet.</td></tr>'}</table>
<h2>Experiments and tests</h2><table><tr><th>Experiment</th><th>Owner</th><th>State</th><th>Project / campaign</th><th>Data</th></tr>
{experiment_rows or '<tr><td colspan="5" class="muted">No experiments registered yet.</td></tr>'}</table>"""
    write("work.html", page("Work", "work.html", body, gen))
    return written


def watch(con, out_dir="site", interval=1.0) -> None:
    """Rebuild the dashboard whenever another SQLite connection commits a change."""
    if interval < 0.25:
        raise ValueError("watch interval must be at least 0.25 seconds")
    files = build(con, out_dir)
    previous = con.execute("pragma data_version").fetchone()[0]
    print(f"Watching SQLite for changes; dashboard: {files[0]} (+{len(files) - 1} pages)", flush=True)
    try:
        while True:
            time.sleep(interval)
            current = con.execute("pragma data_version").fetchone()[0]
            if current != previous:
                files = build(con, out_dir)
                previous = current
                print(f"Dashboard refreshed: {files[0]} (+{len(files) - 1} pages)", flush=True)
    except KeyboardInterrupt:
        print("Dashboard watcher stopped.", flush=True)


def experiment_page(con, x, gen) -> str:
    p = db.one(con, "select * from preregistrations where experiment_id = ?", x["id"])
    plan = json.loads(p["plan_json"])
    feas = json.loads(p["feasibility_json"]) if p["feasibility_json"] else None
    an = db.one(con, "select * from analyses where experiment_id = ? order by id desc limit 1", x["id"])
    a = json.loads(an["analysis_json"]) if an else None
    res = db.rows(con, "select * from results where experiment_id = ? order by arm", x["id"])
    lrn = db.rows(con, "select * from learnings where experiment_id = ?", x["id"])
    ev = db.rows(con, "select * from events where entity_id = ? order by id", x["id"])
    keys = ["hypothesis", "mechanism", "population", "assignment_unit", "control", "treatment", "primary_metric", "baseline",
            "mde", "alpha", "power", "sample_size_method", "sample_size_per_arm", "daily_eligible", "maturation_days",
            "max_duration_days", "stopping_rule", "decision_rule", "equivalence_margin", "success_threshold"]
    prow = "".join(f'<tr><th style="width:200px">{E(k)}</th><td>{E(str(plan.get(k)))}</td></tr>' for k in keys if plan.get(k) is not None)
    lock = (f'<span class="mono">sha256 {E(p["plan_hash"][:16])}… locked {E(p["locked_at"])}</span>' if p["plan_hash"]
            else '<span class="muted">not locked (not launched)</span>')
    fhtml = ""
    if feas:
        fhtml = f'<div class="note"><b>Feasibility: {"feasible" if feas["feasible"] else "rejected"}.</b> ' + E(
            "; ".join(feas.get("reasons") or []) or (feas.get("reason") or "")) + (
            f'<br>{E(feas["recommendation"])}' if feas.get("recommendation") else "") + "</div>"
    ahtml = '<p class="muted">No analysis yet.</p>'
    if a:
        parts = [f'<p>{cls(a.get("outcome_class"))} · {E(a.get("reason", ""))} · decision-grade: {a["decision_grade"]} · '
                 f'<span class="mono">{E(a["stats_version"])}</span></p>']
        if "difference" in a:
            dd = a["difference"]
            parts.append(f'<p>Difference (treatment − control): <b>{dd["estimate"]:+.2%}</b>, {int(dd["ci_level"] * 100)}% CI '
                         f'[{dd["ci"][0]:+.2%}, {dd["ci"][1]:+.2%}] ({E(dd["method"])}); relative lift {a["relative"]["lift"]:+.1%} '
                         f'[{a["relative"]["lo"]:+.1%}, {a["relative"]["hi"]:+.1%}]; {E(a["test"]["method"])} p = {a["test"]["p_value"]:.3g}'
                         f'; practically significant: {a["practically_significant"]}</p>'
                         + ci_plot(dd["ci"][0], dd["ci"][1], dd["estimate"], plan["mde"]))
        if "rate" in a and "ci" in a:
            parts.append(f'<p>Rate {a["rate"]:.1%}, CI [{a["ci"][0]:.1%}, {a["ci"][1]:.1%}] vs bar {a["bar"]:.1%} (claim: demand, not causal)</p>')
        if a.get("validity"):
            parts.append("<table><tr><th>Validity check</th><th>OK</th><th>Detail</th></tr>" + "".join(
                f'<tr><td>{E(c["check"])}</td><td>{"✓" if c["ok"] else "✗"}</td><td>{E(c["detail"])}</td></tr>' for c in a["validity"])
                + "</table>")
        ahtml = "".join(parts)
    rrows = "".join(f'<tr><td>{E(r["arm"])}</td><td>{r["assigned"]:,}</td><td>{r["conversions"]:,}</td><td class="muted">{E(r["source"] or "")}</td></tr>' for r in res)
    lhtml = "".join(f'<div class="note"><b>{"Validated" if l["validated"] else E(l["kind"]).capitalize()} learning:</b> {E(l["conclusion"])}'
                    f'<br><span class="muted">Expected {E(l["expected"] or "")} · actual {E(l["actual"] or "")} · uncertainty: '
                    f'{E(l["remaining_uncertainty"] or "")}</span><br>Next: {E(l["next_action"])}</div>' for l in lrn)
    erows = "".join(f'<tr><td class="mono">{E(e["at"])}</td><td>{E(e["actor"])}</td><td>{E(e["type"])}</td><td>{E(e["from_state"] or "")}'
                    f'{" → " + E(e["to_state"]) if e["to_state"] else ""}</td><td class="mono muted">{E((e["detail_json"] or "")[:160])}</td></tr>' for e in ev)
    body = f"""<p><a href="../experiments.html">← Experiments</a></p><h1>{E(x["title"])}</h1>
<p class="sub">{lbl(x["data_label"])} <span class="st">{E(x["state"])}</span> <span class="st">{E(x["evidence_mode"])}</span>
<span class="mono">{E(x["id"])}</span> · owner {E(x["owner"] or "unassigned")} · {E(x["project_title"] or "no project")}
{(" · " + E(x["campaign_title"])) if x["campaign_title"] else ""}</p>
<h2>Preregistration</h2><p>{lock}</p><table>{prow}</table>{fhtml}
<h2>Results</h2><table><tr><th>Arm</th><th>Assigned</th><th>Conversions</th><th>Source</th></tr>{rrows or '<tr><td colspan=4 class="muted">none</td></tr>'}</table>
<h2>Analysis</h2>{ahtml}<h2>Learning</h2>{lhtml or '<p class="muted">none yet</p>'}
<h2>Audit trail</h2><table><tr><th>At (UTC)</th><th>Actor</th><th>Event</th><th>State</th><th>Detail</th></tr>{erows}</table>"""
    return page(x["title"], "experiments.html", body, gen).replace('href="index.html"', 'href="../index.html"').replace(
        'href="work.html"', 'href="../work.html"').replace(
        'href="experiments.html"', 'href="../experiments.html"').replace('href="decisions.html"', 'href="../decisions.html"').replace(
        'href="learnings.html"', 'href="../learnings.html"').replace('href="agents.html"', 'href="../agents.html"')


if __name__ == "__main__":  # pragma: no cover
    c = db.connect(os.environ.get("GE_DB", "var/demo.db"))
    print("\n".join(build(c)))
