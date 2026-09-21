from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.models import QualityRun
from app.schemas.schemas import (
    CheckRequest,
    CreateOrderRequest,
    EnvCheckRequest,
    ImpactRequest,
    ImpactResponse,
    ReserveUserRequest,
    RunChangedRequest,
)
from app.services.environment import check_environment
from app.services.failure import analyze_run_failures
from app.services.impact import analyze_impact
from app.services.report import summary as report_summary
from app.services.runner import create_run
from app.services.test_data import create_order, reserve_user

router = APIRouter()


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.post("/impact/analyze", response_model=ImpactResponse)
def impact(req: ImpactRequest, db: Session = Depends(get_db)):
    return analyze_impact(db, req)


@router.post("/data/users/reserve")
def reserve(req: ReserveUserRequest, db: Session = Depends(get_db)):
    row = reserve_user(db, req.domain, req.environment, req.ttl_minutes)
    return {"reservationId": row.id, "resourceKey": row.resource_key, "expiresAt": row.expires_at, "payload": row.payload}


@router.post("/data/orders")
def order(req: CreateOrderRequest, db: Session = Depends(get_db)):
    row = create_order(db, req.environment, req.locale, req.sku, req.quantity)
    return {"reservationId": row.id, "orderId": row.resource_key, "payload": row.payload}


@router.post("/env/check")
def env(req: EnvCheckRequest, db: Session = Depends(get_db)):
    row = check_environment(db, req.environment)
    return {"checkId": row.id, "environment": row.environment, "status": row.status, "results": row.results}


@router.post("/runs/changed")
def run_changed(req: RunChangedRequest, db: Session = Depends(get_db)):
    impact_result = analyze_impact(db, req)
    run = create_run(db, req.repository, req.commit, req.environment, impact_result["tests"])
    return {"runId": run.id, "status": run.status, "impact": impact_result, "summary": run.summary}


@router.post("/runs/{run_id}/reproduce")
def reproduce(run_id: str, db: Session = Depends(get_db)):
    existing = db.get(QualityRun, run_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Run not found")
    run = create_run(db, existing.repository, existing.commit_sha, existing.environment, existing.selected_tests, run_type="REPRODUCE")
    return {"sourceRunId": run_id, "runId": run.id, "status": run.status, "summary": run.summary}


@router.post("/failures/analyze/{run_id}")
def failure_analyze(run_id: str, db: Session = Depends(get_db)):
    try:
        return analyze_run_failures(db, run_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/reports/summary")
def reports(db: Session = Depends(get_db)):
    return report_summary(db)


@router.post("/check")
def quality_check(req: CheckRequest, db: Session = Depends(get_db)):
    env_result = check_environment(db, req.environment)
    impact_result = analyze_impact(db, req)
    return {
        "ready": env_result.status != "FAIL",
        "environment": {"status": env_result.status, "results": env_result.results},
        "impact": impact_result,
        "recommendation": "RUN_SELECTED_TESTS" if env_result.status != "FAIL" else "FIX_ENVIRONMENT_FIRST",
    }
