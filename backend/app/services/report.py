from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.models import EnvironmentCheck, FailureRecord, QualityRun


def summary(db: Session) -> dict:
    total_runs = db.scalar(select(func.count()).select_from(QualityRun)) or 0
    passed = db.scalar(select(func.count()).select_from(QualityRun).where(QualityRun.status == "PASSED")) or 0
    failed = db.scalar(select(func.count()).select_from(QualityRun).where(QualityRun.status == "FAILED")) or 0
    failures = db.scalar(select(func.count()).select_from(FailureRecord)) or 0
    env_checks = db.scalar(select(func.count()).select_from(EnvironmentCheck)) or 0
    latest = db.scalars(select(QualityRun).order_by(QualityRun.created_at.desc()).limit(8)).all()
    return {
        "runs": {"total": total_runs, "passed": passed, "failed": failed},
        "failures": failures,
        "environmentChecks": env_checks,
        "latestRuns": [
            {
                "id": r.id,
                "type": r.run_type,
                "repository": r.repository,
                "status": r.status,
                "environment": r.environment,
                "summary": r.summary,
                "createdAt": r.created_at.isoformat(),
            }
            for r in latest
        ],
    }
