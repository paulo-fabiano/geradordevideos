"""Fila de jobs em SQLite (compartilhada entre API e worker pelo volume /data)."""
import json
import sqlite3
import time
import uuid
from contextlib import contextmanager

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    topic TEXT NOT NULL,
    title TEXT,
    params TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued',   -- queued | running | done | error | canceled
    stage TEXT,
    progress REAL NOT NULL DEFAULT 0,
    error TEXT,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status, created_at);
"""


@contextmanager
def conn():
    c = sqlite3.connect(config.DB_PATH, timeout=30)
    c.row_factory = sqlite3.Row
    try:
        c.execute("PRAGMA journal_mode=WAL")
        yield c
        c.commit()
    finally:
        c.close()


def init():
    with conn() as c:
        c.executescript(SCHEMA)


def _row(r):
    if r is None:
        return None
    d = dict(r)
    d["params"] = json.loads(d["params"])
    return d


def create_job(topic: str, params: dict) -> str:
    job_id = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    now = time.time()
    with conn() as c:
        c.execute(
            "INSERT INTO jobs (id, topic, params, status, stage, created_at, updated_at) "
            "VALUES (?, ?, ?, 'queued', 'na fila', ?, ?)",
            (job_id, topic, json.dumps(params, ensure_ascii=False), now, now),
        )
    return job_id


def get_job(job_id: str):
    with conn() as c:
        return _row(c.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone())


def list_jobs(limit: int = 100):
    with conn() as c:
        rows = c.execute("SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return [_row(r) for r in rows]


def update(job_id: str, **fields):
    if not fields:
        return
    fields["updated_at"] = time.time()
    cols = ", ".join(f"{k} = ?" for k in fields)
    with conn() as c:
        c.execute(f"UPDATE jobs SET {cols} WHERE id = ?", (*fields.values(), job_id))


def claim_next():
    """Pega atomicamente o próximo job da fila."""
    with conn() as c:
        r = c.execute(
            "UPDATE jobs SET status = 'running', stage = 'iniciando', updated_at = ? "
            "WHERE id = (SELECT id FROM jobs WHERE status = 'queued' ORDER BY created_at LIMIT 1) "
            "RETURNING *",
            (time.time(),),
        ).fetchone()
    return _row(r)


def requeue_running():
    """Na subida do worker, jobs que estavam rodando (worker caiu) voltam para a fila."""
    with conn() as c:
        c.execute("UPDATE jobs SET status = 'queued', stage = 'na fila (retomado)' WHERE status = 'running'")


def delete_job(job_id: str):
    with conn() as c:
        c.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
