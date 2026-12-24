from __future__ import annotations

import hashlib
import os
from app.models.models import Audit
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.models import FailureRecord, QualityRun


def create_run(db: Session, repository: str, commit: str, environment: str, tests: list[str], run_type: str = "CHANGED", actor: str = "system") -> QualityRun:
    settings = get_settings()
    run = QualityRun(
        run_type=run_type,
        repository=repository,
        commit_sha=commit,
        environment=environment,
        status="RUNNING",
        selected_tests=tests,
        summary={"selected": len(tests), "mode": "demo" if settings.demo_mode else os.getenv("QUALITY_EXECUTOR", "local")},
    )
    db.add(run)
    db.flush()
    db.add(Audit(actor=actor, action=run_type, target=run.id))
    db.commit()
    db.refresh(run)

    if settings.demo_mode:
        _simulate_demo_run(db, run)
    else:
        from app.services.live import execute
        execute(db, run, actor)
    return run


def _simulate_demo_run(db: Session, run: QualityRun) -> None:
    passed = 0
    failed = 0
    for test_id in run.selected_tests:
        marker = int(hashlib.sha256(f"{run.commit_sha}:{test_id}".encode()).hexdigest()[:8], 16)
        if marker % 11 == 0:
            failed += 1
            db.add(FailureRecord(
                run_id=run.id,
                test_id=test_id,
                message="Demo failure: upstream checkout dependency returned HTTP 503",
                evidence={"httpStatus": 503, "endpoint": "/api/checkout"},
            ))
        else:
            passed += 1
    run.status = "FAILED" if failed else "PASSED"
    run.finished_at = datetime.now(timezone.utc)
    run.summary = {**run.summary, "gate": "DEMO", "passed": passed, "failed": failed, "total": len(run.selected_tests)}
    db.commit()
    db.refresh(run)
