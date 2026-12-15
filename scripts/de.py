#!/usr/bin/env python3
"""Make More Decisions Engine CLI (Python 3.9+, standard library only).

Deterministic helpers any agent can call, so no agent has to hand-edit YAML:

  de.py init obsidian --vault PATH [--notes GLOB ...] [--areas A,B,C]
  de.py init heptabase [--home PATH] [--areas A,B,C]
  de.py new-notes                      list notes changed since the last sweep
  de.py add "Title" --kind Task --status "Agent on it" [--flags money,...] [--field value ...]
  de.py set "Title" key=value [key=value ...]
  de.py list [--status S] [--answered] [--json]
  de.py log-answer "Title"             record her answer vs the agent's call
  de.py mark-swept                     save the sweep time
  de.py snapshot < items.json          (Heptabase) save the items an agent read through MCP
  de.py check                          lint: rules the engine must keep
  de.py stats                          print the numbers
  de.py dashboard [--open]             write dashboard.html and optionally open it

The engine home is found from --home, $DECISIONS_ENGINE_HOME, or ~/.decisions-engine.json.
"""
import argparse, datetime as dt, fnmatch, glob, json, os, re, sys, webbrowser

VERSION = "0.1.0"
STATUSES = ["Captured", "Agent on it", "Needs you", "Waiting on others", "Done", "Killed", "Expired"]
KINDS = ["Task", "Decision", "Idea", "Project"]
FLAGS = ["money", "outside eyes", "can't undo", "speaks as me", "my login or hands"]
ANSWERS = ["Yes", "Not now", "No", "Option A", "Option B"]
DEFAULT_AREAS = ["Work", "Content", "Life admin", "R&D"]
FIELDS = ["status", "kind", "area", "flags", "owner", "next_action", "yes_does", "agent_call",
          "if_no_answer", "due", "asked", "answer", "answer_note", "result", "learning", "done_on", "source"]
DATE_FIELDS = {"due", "asked", "done_on"}
POINTER = os.path.expanduser(os.environ.get("DECISIONS_ENGINE_POINTER", "~/.decisions-engine.json"))
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAX_OPEN_DECISIONS = 7


def today():
    return dt.date.today().isoformat()


def die(msg, code=1):
    print(msg, file=sys.stderr)
    sys.exit(code)


# ---------------------------------------------------------------- frontmatter

def _scalar(v):
    v = v.strip()
    if v == "" or v in ("null", "~"):
        return None
    if v[0] == '"':
        try:
            return json.loads(v)
        except ValueError:
            return v.strip('"')
    if v[0] == "'" and v[-1] == "'":
        return v[1:-1].replace("''", "'")
    if v[0] == "[" and v[-1] == "]":
        inner = v[1:-1].strip()
        if not inner:
            return []
        try:
            return json.loads(v)
        except ValueError:
            return [_scalar(x) for x in inner.split(",")]
    return v


def parse_note(text):
    """Return (frontmatter dict, body). Handles the YAML subset Obsidian writes for flat properties."""
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    block, body = text[3:end].strip("\n"), text[end + 4:].lstrip("\n")
    data, key = {}, None
    for line in block.splitlines():
        if not line.strip():
            continue
        m = re.match(r"^\s+-\s*(.*)$", line)
        if m and key is not None:
            if not isinstance(data.get(key), list):
                data[key] = []
            item = _scalar(m.group(1))
            if item is not None:
                data[key].append(item)
            continue
        m = re.match(r"^([A-Za-z_][\w ]*):\s*(.*)$", line)
        if m:
            key = m.group(1).strip()
            data[key] = _scalar(m.group(2))
    return data, body


def dump_note(data, body):
    lines = ["---"]
    for k in FIELDS:
        v = data.get(k)
        if k == "flags":
            v = v or []
            lines.append("flags:" if v else "flags: []")
            lines += [f"  - {json.dumps(f)}" for f in v]
        elif v in (None, ""):
            lines.append(f"{k}:")
        elif k in DATE_FIELDS and re.match(r"^\d{4}-\d{2}-\d{2}$", str(v)):
            lines.append(f"{k}: {v}")
        else:
            lines.append(f"{k}: {json.dumps(str(v), ensure_ascii=False)}")
    lines.append("---")
    return "\n".join(lines) + "\n\n" + (body or "").strip() + "\n"


# ---------------------------------------------------------------- config

def find_home(arg=None):
    if arg:
        return os.path.abspath(os.path.expanduser(arg))
    if os.environ.get("DECISIONS_ENGINE_HOME"):
        return os.path.abspath(os.path.expanduser(os.environ["DECISIONS_ENGINE_HOME"]))
    if os.path.exists(POINTER):
        return json.load(open(POINTER))["home"]
    die("No engine home found. Run `de.py init ...` first, or pass --home.")


def load_config(home):
    p = os.path.join(home, "config.json")
    if not os.path.exists(p):
        die(f"No config.json in {home}. Run `de.py init ...` first.")
    return json.load(open(p))


def save_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")


def write_if_missing(path, content):
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return True
    return False


LOG_HEADER = ("# Decision log\n\nOne row per answered item. The agent's call vs your answer is how the engine learns you.\n\n"
              "| Date | Item | Kind | Area | Flags | Agent's call | Answer | Match |\n| --- | --- | --- | --- | --- | --- | --- | --- |\n")
STATE = "# Sweep state\n\nlast_sweep: never\n"


def base_file(items_folder):
    """Obsidian Bases views (Obsidian 1.9+). Syntax: help.obsidian.md/bases/syntax"""
    order = ["file.name", "kind", "area", "flags", "next_action", "due"]
    def view(name, flt, cols=order, sort=None):
        out = [f"  - type: table", f'    name: "{name}"']
        if flt:
            out += ["    filters:", "      and:"] + [f"        - '{x}'" for x in flt]
        out += ["    order:"] + [f"      - {c}" for c in cols]
        return out
    lines = ["filters:", "  and:", f'    - file.inFolder("{items_folder}")',
             "properties:", "  next_action:", "    displayName: Next action", "  yes_does:", "    displayName: Yes does",
             "  agent_call:", "    displayName: Agent's call", "  if_no_answer:", "    displayName: If no answer",
             "views:"]
    lines += view("Needs you", ['status == "Needs you"'], ["file.name", "answer", "yes_does", "agent_call", "if_no_answer", "flags", "due"])
    lines += view("Agents on it", ['status == "Agent on it"'], ["file.name", "owner", "next_action", "area", "due"])
    lines += view("Just captured", ['status == "Captured"'], ["file.name", "kind", "area", "next_action", "asked"])
    lines += view("Ideas", ['kind == "Idea"'], ["file.name", "status", "area", "next_action"])
    lines += view("Done", ['status == "Done"'], ["file.name", "result", "learning", "next_action", "done_on"])
    lines += view("All", [], ["file.name", "status", "kind", "area", "flags", "owner", "due"])
    return "\n".join(lines) + "\n"


def cmd_init(a):
    areas = [x.strip() for x in (a.areas or ",".join(DEFAULT_AREAS)).split(",") if x.strip()]
    if a.platform == "obsidian":
        if not a.vault:
            die("obsidian needs --vault PATH (the vault folder).")
        vault = os.path.abspath(os.path.expanduser(a.vault))
        if not os.path.isdir(vault):
            die(f"Vault folder not found: {vault}")
        home = os.path.join(vault, a.folder)
        items_rel = f"{a.folder}/Items"
        os.makedirs(os.path.join(home, "Items"), exist_ok=True)
        cfg = {"version": VERSION, "platform": "obsidian", "vault": vault, "items_folder": items_rel,
               "notes": a.notes or ["**/*.md"], "exclude": [f"{a.folder}/**"], "areas": areas,
               "sweep_hours": "07-22", "created": today()}
        write_if_missing(os.path.join(home, f"{a.folder}.base"), base_file(items_rel))
    else:
        home = os.path.abspath(os.path.expanduser(a.home or "~/decisions-engine-home"))
        os.makedirs(home, exist_ok=True)
        cfg = {"version": VERSION, "platform": "heptabase", "database_id": None, "tag_id": None,
               "property_ids": {}, "areas": areas, "sweep_hours": "07-22", "created": today(),
               "note": "database_id, tag_id and property_ids are filled in by the agent during setup (adapters/heptabase.md)."}
    cfg_path = os.path.join(home, "config.json")
    if os.path.exists(cfg_path):
        print(f"Config already exists, left as is: {cfg_path}")
    else:
        save_json(cfg_path, cfg)
    write_if_missing(os.path.join(home, "decision-log.md"), LOG_HEADER)
    write_if_missing(os.path.join(home, "state.md"), STATE)
    save_json(POINTER, {"home": home})
    print(json.dumps({"home": home, "platform": cfg["platform"], "pointer": POINTER}, indent=1))
    if cfg["platform"] == "heptabase":
        print("Next: the agent creates the Heptabase database (adapters/heptabase.md) and writes its IDs into config.json.")
    else:
        print(f"Next: open the vault in Obsidian and open '{a.folder}/{a.folder}.base'. The Needs you view is the one you check.")


# ---------------------------------------------------------------- items (Obsidian)

SAFE = re.compile(r'[\\/:*?"<>|#^\[\]]')


def norm(t):
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def items_dir(home, cfg):
    return os.path.join(cfg["vault"], cfg["items_folder"]) if cfg["platform"] == "obsidian" else None


def load_items(home, cfg):
    if cfg["platform"] == "obsidian":
        out = []
        for p in sorted(glob.glob(os.path.join(items_dir(home, cfg), "*.md"))):
            data, body = parse_note(open(p, encoding="utf-8").read())
            data["title"] = os.path.splitext(os.path.basename(p))[0]
            data["_path"] = p
            data["_body"] = body
            out.append(data)
        return out
    snap = os.path.join(home, "snapshot.json")
    return json.load(open(snap)) if os.path.exists(snap) else []


def find_item(home, cfg, title):
    want = norm(title)
    for it in load_items(home, cfg):
        if norm(it["title"]) == want:
            return it
    return None


def validate(field, value):
    if field == "status" and value not in STATUSES:
        die(f"status must be one of {STATUSES}")
    if field == "kind" and value not in KINDS:
        die(f"kind must be one of {KINDS}")
    if field == "answer" and value not in ANSWERS + [""]:
        die(f"answer must be one of {ANSWERS}")
    if field in DATE_FIELDS and value and not re.match(r"^\d{4}-\d{2}-\d{2}$", value):
        die(f"{field} must be YYYY-MM-DD")


def parse_flags(s):
    if s is None or s == "":
        return []
    flags = [f.strip() for f in s.split(",") if f.strip()]
    bad = [f for f in flags if f not in FLAGS]
    if bad:
        die(f"Unknown flag(s) {bad}. Use: {FLAGS}")
    return flags


def need_obsidian(cfg, what):
    if cfg["platform"] != "obsidian":
        die(f"`{what}` edits local item files (Obsidian). On Heptabase the agent edits the database through MCP; see adapters/heptabase.md.")


def cmd_add(a):
    home = find_home(a.home); cfg = load_config(home); need_obsidian(cfg, "add")
    title = re.sub(r"\s+", " ", SAFE.sub("", a.title)).strip()[:120]
    if not title:
        die("Empty title.")
    existing = find_item(home, cfg, title)
    if existing:
        print(json.dumps({"exists": True, "title": existing["title"], "path": existing["_path"]}))
        sys.exit(3)
    data = {k: None for k in FIELDS}
    data.update({"status": a.status, "kind": a.kind, "flags": parse_flags(a.flags), "asked": a.asked or today()})
    for k in ["area", "owner", "next_action", "yes_does", "agent_call", "if_no_answer", "due", "source"]:
        v = getattr(a, k)
        if v:
            data[k] = v
    if data["status"] == "Done":
        data["done_on"] = today()
    if data["status"] == "Needs you" and not data.get("due"):
        die("Needs you items need --due (the date the default applies, or a check-in date).")
    if data["kind"] == "Idea" and data["flags"]:
        die("Ideas carry no flags. Flag the action once the idea becomes a task or decision.")
    for k, v in data.items():
        if isinstance(v, str):
            validate(k, v)
    body = a.body or ""
    if title != a.title.strip():
        body = f"Original wording: {a.title.strip()}\n\n" + body  # file names can't hold ? : # etc.
    if data["status"] == "Needs you" and data["kind"] == "Decision":
        open_dec = [i for i in load_items(home, cfg) if i.get("status") == "Needs you" and i.get("kind") == "Decision" and not i.get("answer")]
        if len(open_dec) >= MAX_OPEN_DECISIONS:
            print(f"warning: {len(open_dec)} decisions already wait on the owner (max {MAX_OPEN_DECISIONS}). Combine or drop one.", file=sys.stderr)
    path = os.path.join(items_dir(home, cfg), title + ".md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(dump_note(data, body))
    print(json.dumps({"created": True, "title": title, "path": path}))


def cmd_set(a):
    home = find_home(a.home); cfg = load_config(home); need_obsidian(cfg, "set")
    it = find_item(home, cfg, a.title)
    if not it:
        die(f"No item titled '{a.title}'.", 2)
    data = {k: it.get(k) for k in FIELDS}
    body = it["_body"]
    for pair in a.pairs:
        if "=" not in pair:
            die(f"Use key=value, got '{pair}'.")
        k, v = pair.split("=", 1)
        k = k.strip()
        if k == "body":
            body = v.replace("\\n", "\n")
            continue
        if k not in FIELDS:
            die(f"Unknown field '{k}'. Fields: {FIELDS}")
        v = v.strip()
        if k == "flags":
            data[k] = parse_flags(v)
            continue
        validate(k, v)
        data[k] = v or None
    if data.get("status") == "Done" and not data.get("done_on"):
        data["done_on"] = today()
    with open(it["_path"], "w", encoding="utf-8") as f:
        f.write(dump_note(data, body))
    print(json.dumps({"updated": it["title"]}))


def public(it):
    return {k: v for k, v in it.items() if not k.startswith("_")}


def cmd_list(a):
    home = find_home(a.home); cfg = load_config(home)
    rows = load_items(home, cfg)
    if a.status:
        rows = [r for r in rows if r.get("status") == a.status]
    if a.answered:
        rows = [r for r in rows if r.get("status") == "Needs you" and r.get("answer")]
    if a.json:
        print(json.dumps([public(r) for r in rows], ensure_ascii=False, indent=1))
    else:
        for r in rows:
            print(f"[{r.get('status')}] {r['title']}  ({r.get('kind')}; flags: {', '.join(r.get('flags') or []) or 'none'}; answer: {r.get('answer') or '-'})")
        print(f"{len(rows)} item(s)")


def read_log(home):
    p = os.path.join(home, "decision-log.md")
    rows = []
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            if line.startswith("| 20"):
                c = [x.strip() for x in line.strip().strip("|").split("|")]
                if len(c) >= 8:
                    rows.append({"date": c[0], "item": c[1], "kind": c[2], "area": c[3], "flags": c[4], "call": c[5], "answer": c[6], "match": c[7] == "yes"})
    return rows


def answers_match(call, answer):
    call, answer = (call or "").strip().lower(), (answer or "").strip().lower()
    return bool(call) and (call == answer or call.startswith(answer + " ") or call.startswith(answer + ":") or call.startswith(answer + ","))


def cmd_log_answer(a):
    home = find_home(a.home); cfg = load_config(home)
    if cfg["platform"] == "obsidian":
        it = find_item(home, cfg, a.title)
        if not it:
            die(f"No item titled '{a.title}'.", 2)
    else:
        it = {"title": a.title, "kind": a.kind, "area": a.area, "flags": parse_flags(a.flags), "agent_call": a.call, "answer": a.answer}
    if not it.get("answer"):
        die("That item has no answer yet.")
    if any(r["item"] == it["title"] and r["answer"] == it["answer"] for r in read_log(home)):
        print(json.dumps({"logged": False, "reason": "already logged"}))
        return
    m = answers_match(it.get("agent_call"), it.get("answer"))
    clean = lambda s: str(s or "").replace("|", "/")
    row = f"| {today()} | {clean(it['title'])} | {clean(it.get('kind'))} | {clean(it.get('area'))} | {clean(', '.join(it.get('flags') or []))} | {clean(it.get('agent_call'))} | {clean(it['answer'])} | {'yes' if m else 'no'} |\n"
    with open(os.path.join(home, "decision-log.md"), "a", encoding="utf-8") as f:
        f.write(row)
    print(json.dumps({"logged": True, "match": m}))


# ---------------------------------------------------------------- sweep helpers

def read_state(home):
    p = os.path.join(home, "state.md")
    s = open(p, encoding="utf-8").read() if os.path.exists(p) else STATE
    m = re.search(r"last_sweep:\s*(\S+)", s)
    return None if not m or m.group(1) == "never" else m.group(1)


def cmd_new_notes(a):
    home = find_home(a.home); cfg = load_config(home)
    if cfg["platform"] != "obsidian":
        die("On Heptabase, read journals with the MCP tool read_journal_range (adapters/heptabase.md).")
    last = read_state(home)
    since = dt.datetime.fromisoformat(last).timestamp() if last else 0
    if a.days:
        since = max(since, (dt.datetime.now() - dt.timedelta(days=a.days)).timestamp())
    set_state(home, "sweep_started", dt.datetime.now().isoformat())
    vault, seen, out = cfg["vault"], set(), []
    excl = [os.path.join(vault, e) for e in cfg.get("exclude", [])]
    for pattern in cfg["notes"]:
        for p in glob.glob(os.path.join(vault, pattern), recursive=True):
            if p in seen or not p.endswith(".md") or any(fnmatch.fnmatch(p, e) for e in excl):
                continue
            seen.add(p)
            if os.path.getmtime(p) > since:
                out.append((os.path.getmtime(p), p))
    for _, p in sorted(out):
        print(p)
    print(f"# {len(out)} note(s) changed since {last or 'the start'}", file=sys.stderr)


def set_state(home, key, value):
    p = os.path.join(home, "state.md")
    s = open(p, encoding="utf-8").read() if os.path.exists(p) else STATE
    if re.search(rf"^{key}:", s, re.M):
        s = re.sub(rf"^{key}:.*$", f"{key}: {value}", s, flags=re.M)
    else:
        s = s.rstrip("\n") + f"\n{key}: {value}\n"
    open(p, "w", encoding="utf-8").write(s)


def cmd_mark_swept(a):
    """Save the time the sweep STARTED (set by new-notes), so edits made mid-sweep are read next time."""
    home = find_home(a.home)
    p = os.path.join(home, "state.md")
    s = open(p, encoding="utf-8").read() if os.path.exists(p) else STATE
    m = re.search(r"^sweep_started:\s*(\S+)", s, re.M)
    when = m.group(1) if m and m.group(1) != "none" else dt.datetime.now().isoformat()
    set_state(home, "last_sweep", when)
    set_state(home, "sweep_started", "none")
    print(json.dumps({"last_sweep": when}))


def cmd_snapshot(a):
    home = find_home(a.home)
    data = json.load(sys.stdin)
    if not isinstance(data, list):
        die("snapshot expects a JSON list of items.")
    for d in data:
        if "title" not in d:
            die("every item needs a title.")
        d["flags"] = [f for f in (d.get("flags") or []) if f in FLAGS]
    save_json(os.path.join(home, "snapshot.json"), data)
    print(json.dumps({"saved": len(data)}))


# ---------------------------------------------------------------- check + stats

def problems(items, log):
    out = []
    open_dec = [i for i in items if i.get("status") == "Needs you" and i.get("kind") == "Decision" and not i.get("answer")]
    if len(open_dec) > MAX_OPEN_DECISIONS:
        out.append(f"{len(open_dec)} open decisions wait on the owner (max {MAX_OPEN_DECISIONS}).")
    for i in items:
        t, st, flags = i["title"], i.get("status"), i.get("flags") or []
        if st not in STATUSES:
            out.append(f"'{t}': unknown status {st!r}.")
        if i.get("kind") not in KINDS:
            out.append(f"'{t}': unknown kind {i.get('kind')!r}.")
        if st == "Needs you" and not flags:
            out.append(f"'{t}': in Needs you with no flag. Route it to an agent or add the flag that applies.")
        if st == "Needs you" and not i.get("due"):
            out.append(f"'{t}': every Needs you item needs a due date.")
        if st == "Needs you" and i.get("kind") == "Decision" and not (i.get("yes_does") and i.get("if_no_answer")):
            out.append(f"'{t}': decision card needs yes_does and if_no_answer.")
        if i.get("kind") == "Idea" and flags:
            out.append(f"'{t}': ideas carry no flags; flag the action once the idea becomes a task or decision.")
        if st == "Done" and not (i.get("learning") and i.get("next_action")):
            out.append(f"'{t}': Done without a learning and a next action.")
        if st == "Needs you" and i.get("answer") and not any(r["item"] == t for r in log):
            out.append(f"'{t}': answered but not acted on and logged yet.")
    return out


def compute(home, cfg):
    items, log = load_items(home, cfg), read_log(home)
    t = dt.date.today()
    by = lambda k, opts: {o: sum(1 for i in items if i.get(k) == o) for o in opts}
    needs = sorted([public(i) for i in items if i.get("status") == "Needs you"], key=lambda i: str(i.get("due") or "9999"))
    done = [i for i in items if i.get("status") == "Done"]
    well = [i for i in done if i.get("learning") and i.get("next_action")]
    agent_decided = [i for i in items if not (i.get("flags") or []) and i.get("status") in ("Agent on it", "Done", "Waiting on others") and i.get("kind") != "Idea"]
    def age(i):
        try:
            return (t - dt.date.fromisoformat(str(i.get("asked")))).days
        except ValueError:
            return None
    ages = [a for a in (age(i) for i in needs) if a is not None]
    weeks = []
    for w in range(7, -1, -1):
        start = t - dt.timedelta(days=t.weekday() + 7 * w)
        end = start + dt.timedelta(days=7)
        inwk = lambda d: d and start.isoformat() <= str(d) < end.isoformat()
        weeks.append({"week": start.isoformat(), "captured": sum(1 for i in items if inwk(i.get("asked"))),
                      "done": sum(1 for i in done if inwk(i.get("done_on"))),
                      "answered": sum(1 for r in log if inwk(r["date"]))})
    by_flag = {}
    for r in log:
        for f in [x.strip() for x in r["flags"].split(",") if x.strip()] or ["no flag"]:
            b = by_flag.setdefault(f, [0, 0]); b[0] += r["match"]; b[1] += 1
    return {
        "generated": dt.datetime.now().replace(microsecond=0).isoformat(), "platform": cfg["platform"], "version": VERSION,
        "total": len(items), "by_status": by("status", STATUSES), "by_kind": by("kind", KINDS),
        "by_area": {a: sum(1 for i in items if i.get("area") == a) for a in cfg.get("areas", [])},
        "needs_you": needs, "oldest_waiting_days": max(ages) if ages else None,
        "actionable": sum(1 for i in items if i.get("kind") != "Idea"),
        "never_needed": sum(1 for i in items if i.get("kind") != "Idea" and not (i.get("flags") or [])),
        "decisions": {"by_owner": len(log), "by_agents": len(agent_decided), "total": len(log) + len(agent_decided)},
        "shipped": len(done), "closed_well": len(well),
        "done_missing_learning": [i["title"] for i in done if i not in well],
        "match": {"matches": sum(r["match"] for r in log), "answers": len(log), "by_flag": by_flag},
        "weeks": weeks, "problems": problems(items, log),
    }


def cmd_check(a):
    home = find_home(a.home); cfg = load_config(home)
    p = problems(load_items(home, cfg), read_log(home))
    for x in p:
        print("- " + x)
    print(f"{len(p)} problem(s)")
    sys.exit(1 if p else 0)


def cmd_stats(a):
    home = find_home(a.home); cfg = load_config(home)
    s = compute(home, cfg)
    save_json(os.path.join(home, "stats.json"), s)
    print(json.dumps({k: s[k] for k in ("total", "by_status", "decisions", "shipped", "closed_well", "match", "oldest_waiting_days")}, indent=1))


def cmd_dashboard(a):
    home = find_home(a.home); cfg = load_config(home)
    s = compute(home, cfg)
    save_json(os.path.join(home, "stats.json"), s)
    tpl = open(os.path.join(REPO, "dashboard", "template.html"), encoding="utf-8").read()
    out = os.path.join(home, "dashboard.html")
    data = json.dumps(s, ensure_ascii=False).replace("</", "<\\/")
    open(out, "w", encoding="utf-8").write(tpl.replace("/*STATS*/null", data))
    print(out)
    if a.open:
        webbrowser.open("file://" + out)


# ---------------------------------------------------------------- main

def main(argv=None):
    p = argparse.ArgumentParser(prog="de.py", description="Make More Decisions Engine helpers")
    p.add_argument("--version", action="version", version=VERSION)
    sub = p.add_subparsers(dest="cmd", required=True)

    def sp(name, fn, **kw):
        x = sub.add_parser(name, **kw); x.add_argument("--home"); x.set_defaults(fn=fn); return x

    x = sp("init", cmd_init, help="set up the engine")
    x.add_argument("platform", choices=["obsidian", "heptabase"])
    x.add_argument("--vault"); x.add_argument("--notes", nargs="*"); x.add_argument("--areas")
    x.add_argument("--folder", default="Make More Decisions Engine")
    x = sp("new-notes", cmd_new_notes, help="notes changed since the last sweep")
    x.add_argument("--days", type=int, help="also limit to the last N days (first sweep: 7)")
    x = sp("add", cmd_add, help="create an item")
    x.add_argument("title"); x.add_argument("--kind", required=True, choices=KINDS)
    x.add_argument("--status", required=True, choices=STATUSES)
    for f in ["flags", "area", "owner", "next_action", "yes_does", "agent_call", "if_no_answer", "due", "asked", "source", "body"]:
        x.add_argument("--" + f.replace("_", "-"), dest=f)
    x = sp("set", cmd_set, help="update fields: key=value")
    x.add_argument("title"); x.add_argument("pairs", nargs="+")
    x = sp("list", cmd_list, help="list items")
    x.add_argument("--status", choices=STATUSES); x.add_argument("--answered", action="store_true"); x.add_argument("--json", action="store_true")
    x = sp("log-answer", cmd_log_answer, help="log the owner's answer vs the agent's call")
    x.add_argument("title")
    for f in ["kind", "area", "flags", "call", "answer"]:
        x.add_argument("--" + f)
    sp("mark-swept", cmd_mark_swept, help="record the sweep time")
    sp("snapshot", cmd_snapshot, help="save items read through MCP (JSON on stdin)")
    sp("check", cmd_check, help="lint the engine's rules")
    sp("stats", cmd_stats, help="compute stats.json")
    x = sp("dashboard", cmd_dashboard, help="write dashboard.html")
    x.add_argument("--open", action="store_true")
    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
