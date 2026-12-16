"""Durable local queue. A single SQLite transaction publishes each result."""
import hashlib
import json
import os
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

DATA = Path(os.getenv('LEDGER_DATA', 'data'))
LEASE = 20
LIMIT = 3


@contextmanager
def db():
    conn = sqlite3.connect(DATA / 'jobs.db', timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init():
    DATA.mkdir(exist_ok=True, parents=True)
    with db() as c:
        c.execute('PRAGMA journal_mode=WAL')
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY,password TEXT);
        CREATE TABLE IF NOT EXISTS jobs(
          id TEXT PRIMARY KEY, owner TEXT, token TEXT, digest TEXT, name TEXT,
          input BLOB, created REAL, status TEXT DEFAULT 'Queued', attempt INTEGER DEFAULT 0,
          epoch INTEGER DEFAULT 0, lease REAL DEFAULT 0, started REAL, finished REAL, error TEXT, result TEXT,
          total INTEGER, issues INTEGER, UNIQUE(owner,token));
        CREATE INDEX IF NOT EXISTS queue ON jobs(status,lease,created);
        CREATE INDEX IF NOT EXISTS history ON jobs(owner,created);
        """)


def enqueue(owner, token, name, payload):
    digest = hashlib.sha256(payload).hexdigest()
    with db() as c:
        c.execute("""INSERT INTO jobs(id,owner,token,digest,name,input,created)
          VALUES(?,?,?,?,?,?,?) ON CONFLICT(owner,token) DO NOTHING""",
                  (uuid.uuid4().hex, owner, token, digest, name, payload, time.time()))
        row = c.execute('SELECT id,digest FROM jobs WHERE owner=? AND token=?',
                        (owner, token)).fetchone()
        return row['id'] if row['digest'] == digest else None


def claim():
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        now = time.time()
        c.execute("""UPDATE jobs SET status='Failed',error='Worker lease expired'
            WHERE status='Running' AND lease<=? AND attempt>=?""", (now, LIMIT))
        return c.execute("""UPDATE jobs SET status='Running',attempt=attempt+1,epoch=epoch+1,
          started=?,lease=?,error=NULL WHERE id=(
            SELECT id FROM jobs WHERE status IN ('Queued','Running') AND lease<=?
            ORDER BY created LIMIT 1) RETURNING *""", (now, now+LEASE, now)).fetchone()


def guarded(job, changes, values):
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        return c.execute(f"""UPDATE jobs SET {changes}
            WHERE id=? AND epoch=? AND status='Running' AND lease>?""",
                         (*values, job['id'], job['epoch'], time.time())).rowcount


def renew(job):
    return guarded(job, 'lease=?', (time.time()+LEASE,))


def complete(job, rows):
    result = json.dumps(rows)
    issues = sum(r['status'] != 'Matched' for r in rows)
    return guarded(job, """status='Completed',result=?,total=?,issues=?,finished=?""",
                   (result, len(rows), issues, time.time()))


def fail(job, reason, permanent=False):
    status = 'Failed' if permanent or job['attempt'] >= LIMIT else 'Queued'
    return guarded(job, 'status=?,error=?,lease=?',
                   (status, reason, time.time()+2**job['attempt']))
