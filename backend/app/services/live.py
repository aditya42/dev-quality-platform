import math
import os
import time
from datetime import datetime, timezone

from opentelemetry import trace
from prometheus_client import Counter, Histogram
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import Audit, FailureRecord, QualityRun, Quarantine
from quality.catalog import CASES, gate
from quality.dispatch import dispatch

CASES_TOTAL = Counter("quality_cases", "Final test results", ["team", "status"])
CPU = Counter("quality_cpu_seconds", "CPU consumed by child processes", ["team"])
COST = Counter("quality_estimated_usd", "Estimated worker spend", ["team"])
DURATION = Histogram("quality_worker_seconds", "Worker seconds allocated per check", ["team"])
TRACER = trace.get_tracer("quality")


def validate(rows, keys):
    if sorted(row["id"] for row in rows) != sorted(keys):
        raise ValueError("Incomplete shard evidence")


def execute(db: Session, run: QualityRun, actor: str):
    started = time.monotonic()
    keys = run.selected_tests
    rows = []
    try:
        rate = float(os.getenv("QUALITY_HOURLY_USD", "0.12"))
        if rate < 0 or not math.isfinite(rate):
            raise ValueError("Bad worker rate")
        held = set(db.scalars(select(Quarantine.case)))
        ready = [k for k in keys if k not in held]
        db.commit()
        with TRACER.start_as_current_span("quality.dispatch") as span:
            span.set_attribute("quality.run", run.id)
            span.set_attribute("quality.selected", len(keys))
            rows = dispatch(ready)
            validate(rows, ready)
            retry_ids = [r["id"] for r in rows if r["status"] == "FAIL"]
            retries = dispatch(retry_ids) if retry_ids else []
            validate(retries, retry_ids)
        retry = {r["id"]: r for r in retries}
        for key in set(keys) & held:
            adapter, _, team = CASES[key]
            rows.append(dict(id=key, team=team, adapter=adapter, status="QUARANTINED",
                             cpu=0, seconds=0, workerSeconds=0))
        for row in rows:
            key = row["id"]
            if key in retry:
                second = retry[key]
                row["attempts"] = ["FAIL", second["status"]]
                for metric in ("seconds", "workerSeconds", "cpu"):
                    row[metric] += second[metric]
                if second["status"] == "PASS":
                    row["status"] = "FLAKY"
                    db.merge(Quarantine(case=key, run_id=run.id))
                    db.add(Audit(actor=actor, action="quarantined " + key, target=run.id))
            row["usd"] = round(row["workerSeconds"] * rate / 3600, 9)
            if row["status"] != "PASS":
                db.add(FailureRecord(run_id=run.id, test_id=key,
                                     message=row["adapter"] + " " + row["status"], evidence=row))
        db.flush()
        blocked = set(db.scalars(select(Quarantine.case))) & set(keys)
        decision = "BLOCK" if blocked else gate(keys, rows)
        run.summary = {**run.summary, "gate": decision, "results": rows, "total": len(keys),
                       "passed": sum(r["status"] == "PASS" for r in rows),
                       "failed": sum(r["status"] != "PASS" for r in rows),
                       "wallSeconds": round(time.monotonic()-started, 3),
                       "estimatedUSD": round(sum(r["usd"] for r in rows), 9)}
    except Exception as error:
        db.rollback()
        decision = "BLOCK"
        rows = []
        run.summary = {**run.summary, "gate": decision, "error": type(error).__name__}
    run.status = "PASSED" if decision == "PASS" else "FAILED"
    run.finished_at = datetime.now(timezone.utc)
    db.add(Audit(actor=actor, action=decision, target=run.id))
    db.commit()
    for row in rows:
        CASES_TOTAL.labels(row["team"], row["status"]).inc()
        CPU.labels(row["team"]).inc(row["cpu"])
        COST.labels(row["team"]).inc(row["usd"])
        DURATION.labels(row["team"]).observe(row["workerSeconds"])
    db.refresh(run)
