"""Single-replica FIFO scheduler and persistent evidence API."""
import hmac
import json
import logging
import os
import sqlite3
import threading
import time
from contextlib import asynccontextmanager, contextmanager
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

from quality.catalog import CASES
from quality.cluster import Cluster


@contextmanager
def database():
    db = sqlite3.connect(os.environ["QUEUE_DB"], timeout=15)
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            yield db
    finally:
        db.close()


def initialize():
    with database() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS tickets(
            seq INTEGER PRIMARY KEY, ticket TEXT UNIQUE, cases TEXT, state TEXT,
            queued REAL, started REAL, finished REAL, evidence TEXT, error TEXT)""")
        # Reattach to unfinished jobs with their original name and deadline.
        db.execute("UPDATE tickets SET state='queued' WHERE state='running'")


def claim():
    with database() as db:
        row = db.execute("SELECT * FROM tickets WHERE state='queued' ORDER BY seq LIMIT 1").fetchone()
        if row is None:
            return None
        start = row["started"] or time.time()
        db.execute("UPDATE tickets SET state='running', started=? WHERE seq=?", (start, row["seq"]))
        return row["ticket"], json.loads(row["cases"]), start


def process(cluster, item):
    ticket, ids, start = item
    name = "qa-" + ticket
    error, rows = None, []
    try:
        remaining = int(start + 90 * len(ids) + 60 - time.time())
        if remaining < 1:
            raise TimeoutError("Expired ticket")
        rows = cluster.run(name, ids, remaining)
        if [r["id"] for r in rows] != ids or any(
                r["status"] not in ("PASS", "FAIL", "ERROR") or
                not 0 <= r["seconds"] <= 90 or not 0 <= r["cpu"] < 100000 for r in rows):
            raise ValueError("Invalid worker evidence")
    except Exception as exc:
        logging.exception("Shard failed %s", ticket)
        error, rows = type(exc).__name__, []
    state = "complete" if not error else "error"
    with database() as db:
        db.execute("UPDATE tickets SET state=?,finished=?,evidence=?,error=? WHERE ticket=?",
                   (state, time.time(), json.dumps(rows), error, ticket))
    try:
        cluster.delete(name)
    except Exception:
        logging.exception("Deferred Job cleanup to TTL for %s", name)


def consume(stop, cluster):
    while not stop.is_set():
        item = claim()
        if item:
            process(cluster, item)
        else:
            stop.wait(.3)


@asynccontextmanager
async def lifespan(app):
    if len(os.environ["QUEUE_TOKEN"]) < 32:
        raise RuntimeError("Queue token must be at least 32 characters")
    initialize()
    stop = threading.Event()
    cluster = Cluster()
    threads = [threading.Thread(target=consume, args=(stop, cluster), daemon=True)
               for _ in range(int(os.environ["QUEUE_SLOTS"]))]
    app.state.threads = threads
    for thread in threads:
        thread.start()
    try:
        yield
    finally:
        stop.set()


def authorize(authorization: str = Header("")):
    if not hmac.compare_digest(authorization.encode(), ("Bearer " + os.environ["QUEUE_TOKEN"]).encode()):
        raise HTTPException(401, "Queue credentials required")


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/ready")
def ready():
    if not all(t.is_alive() for t in app.state.threads):
        raise HTTPException(503, "Queue unavailable")
    return {"slots": len(app.state.threads)}


class Shard(BaseModel):
    cases: list[str]


@app.put("/tickets/{ticket}", dependencies=[Depends(authorize)])
def enqueue(ticket: UUID, shard: Shard):
    ids = shard.cases
    if not ids or len(set(ids)) != len(ids) or not set(ids) <= CASES.keys():
        raise HTTPException(422, "Invalid test selection")
    payload = json.dumps(ids)
    with database() as db:
        old = db.execute("SELECT cases FROM tickets WHERE ticket=?", (ticket.hex,)).fetchone()
        if old and old["cases"] != payload:
            raise HTTPException(409, "Different selection for existing ticket")
        if not old:
            db.execute("INSERT INTO tickets(ticket,cases,state,queued) VALUES(?,?,'queued',?)",
                       (ticket.hex, payload, time.time()))
    return {"ticket": ticket.hex}


@app.get("/tickets/{ticket}", dependencies=[Depends(authorize)])
def evidence(ticket: UUID):
    with database() as db:
        row = db.execute("SELECT * FROM tickets WHERE ticket=?", (ticket.hex,)).fetchone()
    if not row:
        raise HTTPException(404, "Unknown ticket")
    result = dict(row)
    result["cases"] = json.loads(result["cases"])
    result["evidence"] = json.loads(result["evidence"] or "[]")
    return result
