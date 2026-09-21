from __future__ import annotations

import json
import time
import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.models import EnvironmentCheck


def check_environment(db: Session, environment: str) -> EnvironmentCheck:
    settings = get_settings()
    results: list[dict] = []

    started = time.perf_counter()
    try:
        db.execute(text("SELECT 1"))
        results.append({"name": "database", "status": "PASS", "latencyMs": round((time.perf_counter() - started) * 1000, 1)})
    except Exception as exc:
        results.append({"name": "database", "status": "FAIL", "detail": str(exc)[:180]})

    try:
        targets = json.loads(settings.environment_targets_json or "{}").get(environment, {})
    except json.JSONDecodeError:
        targets = {}

    for name, url in targets.items():
        started = time.perf_counter()
        try:
            response = httpx.get(url, timeout=5, follow_redirects=True)
            status = "PASS" if response.status_code < 500 else "FAIL"
            results.append({"name": name, "status": status, "httpStatus": response.status_code, "latencyMs": round((time.perf_counter() - started) * 1000, 1)})
        except Exception as exc:
            results.append({"name": name, "status": "FAIL", "detail": str(exc)[:180]})

    if not targets:
        results.extend([
            {"name": "application", "status": "NOT_CONFIGURED", "detail": "Set ENVIRONMENT_TARGETS_JSON to enable live checks"},
            {"name": "dependencies", "status": "NOT_CONFIGURED", "detail": "No dependency endpoints configured"},
        ])

    if any(r["status"] == "FAIL" for r in results):
        status = "FAIL"
    elif any(r["status"] == "NOT_CONFIGURED" for r in results):
        status = "WARN"
    else:
        status = "PASS"
    record = EnvironmentCheck(environment=environment, status=status, results=results)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record
