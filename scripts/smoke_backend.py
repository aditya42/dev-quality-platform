"""Local API smoke test using SQLite. Run from backend/: python ../scripts/smoke_backend.py"""
import os

os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:////tmp/developer-quality-platform-smoke.db")
os.environ.setdefault("DEMO_MODE", "true")

from fastapi.testclient import TestClient
from app.main import app

with TestClient(app) as client:
    assert client.get("/api/v1/health").status_code == 200
    impact = client.post(
        "/api/v1/impact/analyze",
        json={
            "repository": "checkout",
            "commit": "demo",
            "changed_files": ["services/checkout/checkout_service.py", "services/payment/card_service.py"],
        },
    )
    impact.raise_for_status()
    run = client.post(
        "/api/v1/runs/changed",
        json={
            "repository": "checkout",
            "commit": "demo",
            "environment": "qa",
            "changed_files": ["services/checkout/checkout_service.py"],
        },
    )
    run.raise_for_status()
    report = client.get("/api/v1/reports/summary")
    report.raise_for_status()
    print("Smoke test passed")
    print("Impact:", impact.json())
    print("Run:", run.json())
    print("Report:", report.json()["runs"])
