"""SQLite saqlash qatlami: agentlar, loyihalar, vazifalar, HR so'rovlari, jadval, voqealar.
Hamma narsa diskda saqlanadi — server qayta ishga tushsa ham 1 oylik loyiha davom etadi."""
import json
import sqlite3
import threading
import time
import uuid
from typing import Any

from .config import DB_PATH

_lock = threading.RLock()
_conn = sqlite3.connect(DB_PATH, check_same_thread=False)
_conn.row_factory = sqlite3.Row

SCHEMA = """
CREATE TABLE IF NOT EXISTS agents (
  id TEXT PRIMARY KEY, team TEXT, name TEXT, role TEXT, title TEXT,
  specialization TEXT, system_prompt TEXT, model TEXT, effort TEXT,
  color TEXT, rating REAL DEFAULT 80, strikes INTEGER DEFAULT 0,
  tasks_done INTEGER DEFAULT 0, employed INTEGER DEFAULT 1,
  status TEXT DEFAULT 'idle', activity TEXT DEFAULT '', zone TEXT DEFAULT 'desk',
  hired_at REAL, fired_at REAL
);
CREATE TABLE IF NOT EXISTS projects (
  id TEXT PRIMARY KEY, team TEXT, title TEXT, brief TEXT, budget TEXT,
  phase TEXT DEFAULT 'planning', created_at REAL, finished_at REAL,
  final_report TEXT, cycles INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS tasks (
  id TEXT PRIMARY KEY, project_id TEXT, agent_id TEXT, title TEXT,
  instructions TEXT, priority TEXT, status TEXT DEFAULT 'assigned',
  deliverable TEXT, review TEXT, score REAL, revisions INTEGER DEFAULT 0,
  created_at REAL, updated_at REAL
);
CREATE TABLE IF NOT EXISTS hr_requests (
  id TEXT PRIMARY KEY, team TEXT, kind TEXT, agent_id TEXT, role TEXT,
  specialization TEXT, reason TEXT, status TEXT DEFAULT 'pending',
  created_at REAL, decided_at REAL
);
CREATE TABLE IF NOT EXISTS schedules (
  team TEXT PRIMARY KEY, data TEXT
);
CREATE TABLE IF NOT EXISTS approvals (
  id TEXT PRIMARY KEY, team TEXT, agent_id TEXT, task_id TEXT, lead_id TEXT,
  kind TEXT, channel TEXT, title TEXT, content TEXT, media_prompt TEXT, media_url TEXT,
  cost TEXT, expected TEXT, status TEXT DEFAULT 'pending', owner_note TEXT, result TEXT,
  created_at REAL, decided_at REAL
);
CREATE TABLE IF NOT EXISTS revenue (
  id TEXT PRIMARY KEY, team TEXT, source TEXT, amount REAL, note TEXT, lead_id TEXT, ts REAL
);
CREATE TABLE IF NOT EXISTS leads (
  id TEXT PRIMARY KEY, team TEXT, name TEXT, channel TEXT, need TEXT, value REAL DEFAULT 0,
  stage TEXT DEFAULT 'new', note TEXT, created_at REAL, updated_at REAL
);
CREATE TABLE IF NOT EXISTS series (
  id TEXT PRIMARY KEY, team TEXT, title TEXT, premise TEXT, format TEXT, channel TEXT,
  episodes_planned INTEGER, cadence_days REAL DEFAULT 1, model TEXT, status TEXT DEFAULT 'active', created_at REAL
);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, team TEXT, agent_id TEXT,
  kind TEXT, message TEXT
);
"""
with _lock:
    _conn.executescript(SCHEMA)
    for ddl in ("ALTER TABLE tasks ADD COLUMN direct INTEGER DEFAULT 0",   # egadan bevosita buyruq
                "ALTER TABLE tasks ADD COLUMN payload TEXT",               # kontent/savdo liniyasi ma'lumoti (JSON)
                "ALTER TABLE tasks ADD COLUMN lead_id TEXT"):
        try:  # eski bazalar uchun
            _conn.execute(ddl)
        except sqlite3.OperationalError:
            pass
    _conn.commit()


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


def q(sql: str, args: tuple = ()) -> list[dict[str, Any]]:
    with _lock:
        return [dict(r) for r in _conn.execute(sql, args).fetchall()]


def one(sql: str, args: tuple = ()) -> dict[str, Any] | None:
    rows = q(sql, args)
    return rows[0] if rows else None


def ex(sql: str, args: tuple = ()) -> None:
    with _lock:
        _conn.execute(sql, args)
        _conn.commit()


def insert(table: str, row: dict[str, Any]) -> None:
    cols = ",".join(row)
    marks = ",".join("?" for _ in row)
    ex(f"INSERT INTO {table} ({cols}) VALUES ({marks})", tuple(row.values()))


def update(table: str, key: str, row: dict[str, Any]) -> None:
    sets = ",".join(f"{k}=?" for k in row)
    ex(f"UPDATE {table} SET {sets} WHERE id=?", (*row.values(), key))


def log_event(team: str, agent_id: str | None, kind: str, message: str) -> dict:
    ts = time.time()
    ex("INSERT INTO events (ts,team,agent_id,kind,message) VALUES (?,?,?,?,?)",
       (ts, team, agent_id, kind, message))
    return {"ts": ts, "team": team, "agent_id": agent_id, "kind": kind, "message": message}


def get_schedule(team: str) -> dict | None:
    row = one("SELECT data FROM schedules WHERE team=?", (team,))
    return json.loads(row["data"]) if row else None


def set_schedule(team: str, data: dict) -> None:
    ex("INSERT OR REPLACE INTO schedules (team,data) VALUES (?,?)", (team, json.dumps(data)))
