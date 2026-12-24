import json
import os
import secrets
from unittest.mock import patch

from fastapi.testclient import TestClient
from quality.catalog import gate
from quality.worker import outcome
from app.main import app
from app.core.config import get_settings


def test_gate(tmp_path):
    one = {"id":"CHK-001", "status":"PASS"}
    assert gate(["CHK-001"], [one]) == "PASS"
    for ids, evidence in [([], []), (["CHK-001"], []), (["CHK-001"], [one, one]),
                          (["CHK-002"], [one]), (["unknown"], [one])]:
        assert gate(ids, evidence) == "BLOCK"
    for flag in ["SKIP", "ERROR", "FAIL", "FLAKY", "QUARANTINED"]:
        assert gate(["CHK-001"], [dict(one, status=flag)]) == "BLOCK"
    assert outcome(tmp_path, "checkout", 0) == "ERROR"
    report = tmp_path / "result.xml"
    report.write_text('<testsuite><testcase name="checkout"><skipped/></testcase></testsuite>')
    assert outcome(tmp_path, "checkout", 0) == "ERROR"


def test_roles_flake_restore(monkeypatch):
    identities = {role: {"role": role, "token": secrets.token_hex(24)}
                  for role in ("viewer", "operator", "admin")}
    monkeypatch.setenv("QUALITY_IDENTITIES", json.dumps(identities))
    monkeypatch.setattr(get_settings(), "demo_mode", False)
    def auth(role):
        return {"Authorization": "Bearer " + identities[role]["token"]}
    path = "/api/v1/runs/changed"
    payload = {"repository":"checkout", "changed_files":["services/payment/card.py"]}
    with TestClient(app) as client:
        assert client.get("/api/v1/teams").status_code == 401
        assert client.get("/api/v1/teams", headers=auth("viewer")).status_code == 200
        assert client.post(path, headers=auth("viewer"), json=payload).status_code == 403
        impact = client.post("/api/v1/impact/analyze", headers=auth("viewer"),
            json={"repository":"checkout","changed_files":["services/payment/a.py","unknown"]}).json()
        assert len(impact["tests"]) == 6
        subset = client.post("/api/v1/impact/analyze", headers=auth("viewer"),
            json={"repository":"checkout","changed_files":["backend/quality/ShopTest.java"]}).json()
        assert subset["tests"] == ["AUTH-001", "CAT-001"]
        row = dict(id="CHK-002", adapter="pytest", team="Payments", cpu=1, seconds=2, workerSeconds=2)
        def launch():
            return client.post(path, json=payload, headers=auth("operator")).json()["summary"]
        with patch("app.services.live.dispatch", side_effect=[
                [dict(row, status="FAIL")], [dict(row, status="PASS")], []]):
            flaky = launch()
            assert flaky["gate"] == "BLOCK" and flaky["results"][0]["status"] == "FLAKY"
            assert launch()["results"][0]["status"] == "QUARANTINED"
        clear = "/api/v1/quarantine/CHK-002"
        assert client.delete(clear, headers=auth("operator")).status_code == 403
        assert client.delete(clear, headers=auth("admin")).status_code == 200
        with patch("app.services.live.dispatch", return_value=[]):
            assert launch()["gate"] == "BLOCK"
        audit = client.get("/api/v1/audit", headers=auth("admin")).json()
        assert any(r["action"] == "restored CHK-002" for r in audit)
        assert any(r["action"] == "DENY POST" for r in audit)
        assert all(info["token"] not in str(audit) for info in identities.values())
