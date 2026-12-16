"""SQLite-backed durable build jobs with lease fencing. Python stdlib only."""
import sqlite3
import time
import uuid
import json
from contextlib import contextmanager
from .core import parse_repo_url, HEX_SHA

class JobConflict(RuntimeError):
    pass

class JobStore:
    def __init__(self, path, clock=time.time):
        self.path, self.clock = str(path), clock
        with self.tx() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, spec TEXT NOT NULL, state TEXT NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0, max_attempts INTEGER NOT NULL,
                owner TEXT, token TEXT, expires REAL, result TEXT, error TEXT,
                created REAL NOT NULL, updated REAL NOT NULL)""")
            db.execute("CREATE INDEX IF NOT EXISTS jobs_state ON jobs(state,created)")

    @contextmanager
    def tx(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def submit(self, repository, commit, route, max_attempts=3):
        parse_repo_url(repository)
        if not HEX_SHA.fullmatch(commit):
            raise ValueError("Full commit required")
        if route not in {"android-gradle","android-java","android-web","pwa-static","capacitor","tauri","flutter","expo","react-native","electron","bubblewrap"}:
            raise ValueError("Unsupported route")
        if not isinstance(max_attempts,int) or not 1 <= max_attempts <= 5:
            raise ValueError("Invalid attempt limit")
        job = uuid.uuid4().hex
        spec = json.dumps(dict(repository=repository,commit=commit,route=route),sort_keys=True)
        now = self.clock()
        with self.tx() as db:
            db.execute("INSERT INTO jobs(id,spec,state,max_attempts,created,updated) VALUES(?,?,'queued',?,?,?)",(job,spec,max_attempts,now,now))
        return job

    def get(self, job):
        with self.tx() as db:
            row = db.execute("SELECT * FROM jobs WHERE id=?",(job,)).fetchone()
            if row is None:
                raise KeyError(job)
            d = dict(row)
            d["spec"] = json.loads(d["spec"])
            if d["result"] is not None:
                d["result"] = json.loads(d["result"])
            return d

    def claim(self, owner, ttl=60):
        if not owner or not 1 <= ttl <= 3600:
            raise ValueError("Invalid lease")
        now = self.clock()
        with self.tx() as db:
            db.execute("""UPDATE jobs SET state=CASE WHEN attempts>=max_attempts THEN 'failed' ELSE 'queued' END,
                owner=NULL,token=NULL,expires=NULL,error='lease expired',updated=?
                WHERE state='running' AND expires<=?""",(now,now))
            row = db.execute("SELECT id FROM jobs WHERE state='queued' ORDER BY created,id LIMIT 1").fetchone()
            if not row:
                return None
            job, token = row["id"], uuid.uuid4().hex
            db.execute("""UPDATE jobs SET state='running',attempts=attempts+1,owner=?,token=?,expires=?,updated=? WHERE id=?""",
                       (owner,token,now+ttl,now,job))
            out = dict(db.execute("SELECT * FROM jobs WHERE id=?",(job,)).fetchone())
            out["spec"] = json.loads(out["spec"])
            return out

    def claim_specific(self, job, owner, ttl=60):
        if not owner or not 1 <= ttl <= 3600:
            raise ValueError("Invalid lease")
        now=self.clock()
        token=uuid.uuid4().hex
        with self.tx() as db:
            n=db.execute("""UPDATE jobs SET state='running',attempts=attempts+1,owner=?,token=?,expires=?,updated=?
                WHERE id=? AND state='queued' AND attempts<max_attempts""",(owner,token,now+ttl,now,job)).rowcount
            if n!=1:
                raise JobConflict("Job not claimable")
            out=dict(db.execute("SELECT * FROM jobs WHERE id=?",(job,)).fetchone())
            out["spec"]=json.loads(out["spec"])
            return out

    def heartbeat(self, job, token, ttl=60):
        if not 1 <= ttl <= 3600:
            raise ValueError("Invalid lease")
        now = self.clock()
        with self.tx() as db:
            n = db.execute("UPDATE jobs SET expires=?,updated=? WHERE id=? AND token=? AND state='running' AND expires>?",
                           (now+ttl,now,job,token,now)).rowcount
            if n != 1:
                raise JobConflict("Lease expired or revoked")

    def finish(self, job, token, result):
        if not isinstance(result,dict) or not result.get("sha256"):
            raise ValueError("Artifact result required")
        from .artifact_store import HEX
        if not HEX.fullmatch(result["sha256"]):
            raise ValueError("Invalid artifact digest")
        now = self.clock()
        with self.tx() as db:
            n = db.execute("""UPDATE jobs SET state='built',result=?,token=NULL,owner=NULL,expires=NULL,updated=?
                WHERE id=? AND token=? AND state='running' AND expires>?""",
                (json.dumps(result),now,job,token,now)).rowcount
            if n != 1:
                raise JobConflict("Lease expired or revoked")

    def fail(self, job, token, error, retry=False):
        now = self.clock()
        with self.tx() as db:
            n = db.execute("""UPDATE jobs SET state=CASE WHEN ? AND attempts<max_attempts THEN 'queued' ELSE 'failed' END,
                error=?,token=NULL,owner=NULL,expires=NULL,updated=? WHERE id=? AND token=? AND state='running' AND expires>?""",
                (int(retry),str(error)[:2000],now,job,token,now)).rowcount
            if n != 1:
                raise JobConflict("Lease expired or revoked")

    def cancel(self, job):
        with self.tx() as db:
            n = db.execute("""UPDATE jobs SET state='cancelled',token=NULL,owner=NULL,expires=NULL,updated=?
                 WHERE id=? AND state IN ('queued','running')""",(self.clock(),job)).rowcount
            return n == 1
