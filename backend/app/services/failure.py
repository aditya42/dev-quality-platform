from __future__ import annotations

import re
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import FailureRecord, QualityRun
from app.services.ai import AIClient


RULES = [
    (re.compile(r"\b(503|502|504|service unavailable|upstream)\b", re.I), "DEPENDENCY_FAILURE", "Upstream service unavailable", "Platform/Service Owner", 0.90),
    (re.compile(r"\b(timeout|timed out|waiting for|exceeded)\b", re.I), "TIMEOUT", "Synchronization, latency, or dependency timeout", "Test + Service Owner", 0.82),
    (re.compile(r"\b(selector|locator|element not found|strict mode)\b", re.I), "AUTOMATION_LOCATOR", "UI locator no longer matches page state", "Test Automation", 0.88),
    (re.compile(r"\b(401|403|unauthorized|forbidden|token)\b", re.I), "AUTHENTICATION", "Authentication or authorization failure", "Identity Platform", 0.90),
    (re.compile(r"\b(connection refused|dns|network|socket)\b", re.I), "INFRASTRUCTURE", "Network or infrastructure connectivity failure", "DevOps/SRE", 0.86),
]


def _heuristic(message: str) -> dict:
    for pattern, category, root, owner, confidence in RULES:
        if pattern.search(message):
            return {"category": category, "root_cause": root, "owner": owner, "confidence": confidence, "analysis_source": "heuristic"}
    return {"category": "UNKNOWN", "root_cause": "Insufficient evidence", "owner": "Unassigned", "confidence": 0.35, "analysis_source": "heuristic"}


def analyze_run_failures(db: Session, run_id: str) -> dict:
    run = db.get(QualityRun, run_id)
    if not run:
        raise ValueError("Run not found")

    failures = db.scalars(select(FailureRecord).where(FailureRecord.run_id == run_id)).all()
    ai = AIClient()
    analyzed = []
    for failure in failures:
        result = _heuristic(failure.message)
        ai_result = ai.analyze_failure({"test_id": failure.test_id, "message": failure.message, "evidence": failure.evidence})
        if ai_result:
            result.update({
                "category": ai_result.get("category", result["category"]),
                "root_cause": ai_result.get("root_cause", result["root_cause"]),
                "owner": ai_result.get("owner", result["owner"]),
                "confidence": float(ai_result.get("confidence", result["confidence"])),
                "analysis_source": "ai",
            })
        failure.category = result["category"]
        failure.root_cause = result["root_cause"]
        failure.owner = result["owner"]
        failure.confidence = result["confidence"]
        failure.analysis_source = result["analysis_source"]
        analyzed.append({
            "failureId": failure.id,
            "testId": failure.test_id,
            "category": failure.category,
            "rootCause": failure.root_cause,
            "owner": failure.owner,
            "confidence": failure.confidence,
            "source": failure.analysis_source,
            "evidence": failure.evidence,
        })
    db.commit()
    return {"runId": run_id, "count": len(analyzed), "failures": analyzed}
