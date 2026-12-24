"""Exercise the public API with real execution and persist the gate evidence."""
import json
import os
from pathlib import Path
import secrets

from fastapi.testclient import TestClient

token = secrets.token_urlsafe(32)
os.environ["DEMO_MODE"] = "false"
os.environ["QUALITY_IDENTITIES"] = json.dumps({"ci": {"token": token, "role": "operator"}})
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/quality-ci.db")

from app.main import app
from quality.catalog import gate

files = Path("changes.txt").read_text().splitlines() if Path("changes.txt").exists() else []
with TestClient(app, headers={"Authorization": "Bearer " + token}) as client:
    response = client.post("/api/v1/runs/changed", json={
        "repository": "checkout", "commit": os.getenv("GITHUB_SHA", "local"), "changed_files": files})
    response.raise_for_status()
    run = response.json()
    print(json.dumps(run, indent=2))
    Path("execution.json").write_text(json.dumps(run, indent=2))
    summary = run["summary"]
    assert summary["mode"] == os.getenv("QUALITY_EXECUTOR", "local")
    assert summary["gate"] == "PASS" and gate(run["impact"]["tests"], summary["results"]) == "PASS"
    assert sum(t["passed"] for t in client.get("/api/v1/teams").json()) >= len(summary["results"])
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as report:
            print("## Selected checks", file=report)
            print("| Test | Team | Adapter | Shard | Queue s | Result | CPU s | Est. USD |", file=report)
            print("|---|---|---|---|---|---|---|---|", file=report)
            for row in summary["results"]:
                row.setdefault("queueSeconds", 0)
                print("| {id} | {team} | {adapter} | {shard} | {queueSeconds} | {status} | {cpu} | {usd} |".format(**row), file=report)
    assert "quality_cases_total" in client.get("/metrics/").text
