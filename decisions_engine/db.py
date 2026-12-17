"""SQLite system of record: connection, versioned migrations, small helpers.

Portable SQL only (no SQLite-only types), so a later move to PostgreSQL is a port, not a rewrite.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sqlite3
import uuid
from pathlib import Path

MIGRATIONS = Path(__file__).parent / "migrations"
DEFAULT_DB = os.environ.get("GE_DB", "var/engine.db")


_CLOCK: dt.datetime | None = None  # None = real time. The demo replays a timeline by setting it.


def utcnow() -> dt.datetime:
    return (_CLOCK or dt.datetime.now(dt.timezone.utc)).replace(microsecond=0)


def set_clock(t: dt.datetime | None) -> None:
    global _CLOCK
    _CLOCK = t


def advance(**delta) -> None:
    set_clock(utcnow() + dt.timedelta(**delta))


def now() -> str:
    return utcnow().isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


def connect(path: str | os.PathLike = DEFAULT_DB) -> sqlite3.Connection:
    path = str(path)
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("pragma foreign_keys = on")
    migrate(con)
    return con


def migrate(con: sqlite3.Connection) -> list[int]:
    """Apply every migrations/NNNN_*.sql not yet applied, in order. Returns the versions applied."""
    con.execute("create table if not exists schema_migrations (version integer primary key, name text, applied_at text not null)")
    done = {r[0] for r in con.execute("select version from schema_migrations")}
    applied = []
    for f in sorted(MIGRATIONS.glob("*.sql")):
        v = int(f.name.split("_", 1)[0])
        if v in done:
            continue
        with con:
            con.executescript(f.read_text())
            con.execute("insert into schema_migrations (version, name, applied_at) values (?, ?, ?)", (v, f.name, now()))
        applied.append(v)
    return applied


def event(con, actor, entity_type, entity_id, type_, from_state=None, to_state=None, **detail):
    con.execute(
        "insert into events (at, actor, entity_type, entity_id, type, from_state, to_state, detail_json)"
        " values (?,?,?,?,?,?,?,?)",
        (now(), actor, entity_type, entity_id, type_, from_state, to_state,
         json.dumps(detail, sort_keys=True) if detail else None),
    )


def link(con, from_type, from_id, relation, to_type, to_id):
    con.execute(
        "insert into evidence_links (from_type, from_id, relation, to_type, to_id, created_at) values (?,?,?,?,?,?)",
        (from_type, from_id, relation, to_type, to_id, now()),
    )


def one(con, sql, *args):
    r = con.execute(sql, args).fetchone()
    return dict(r) if r else None


def rows(con, sql, *args):
    return [dict(r) for r in con.execute(sql, args).fetchall()]
