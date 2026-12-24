from __future__ import annotations

import json
import os
import subprocess
from typing import Optional

import httpx
import typer
from rich.console import Console
from rich.table import Table

app = typer.Typer(help="Developer Quality Platform CLI", no_args_is_help=True)
test_app = typer.Typer(help="Test execution commands")
user_app = typer.Typer(help="Test user commands")
data_app = typer.Typer(help="Test data commands")
env_app = typer.Typer(help="Environment readiness commands")
failure_app = typer.Typer(help="Failure intelligence commands")
app.add_typer(test_app, name="test")
app.add_typer(user_app, name="user")
app.add_typer(data_app, name="data")
app.add_typer(env_app, name="env")
app.add_typer(failure_app, name="failure")
console = Console()


def base_url() -> str:
    return os.getenv("QUALITY_API_URL", "http://localhost:8000/api/v1").rstrip("/")


def changed_files(explicit: list[str]) -> list[str]:
    if explicit:
        return explicit
    try:
        out = subprocess.check_output(["git", "diff", "--name-only", "HEAD"], text=True, stderr=subprocess.DEVNULL)
        files = [line.strip() for line in out.splitlines() if line.strip()]
        if files:
            return files
        out = subprocess.check_output(["git", "diff", "--name-only", "HEAD~1", "HEAD"], text=True, stderr=subprocess.DEVNULL)
        return [line.strip() for line in out.splitlines() if line.strip()]
    except Exception:
        return []


def request(method: str, path: str, payload: Optional[dict] = None) -> dict:
    try:
        response = httpx.request(method, f"{base_url()}{path}", json=payload, timeout=900,
                                 headers={"Authorization": "Bearer " + os.environ["QUALITY_TOKEN"]} if os.getenv("QUALITY_TOKEN") else {})
        response.raise_for_status()
        return response.json()
    except httpx.HTTPStatusError as exc:
        console.print(f"[red]API error {exc.response.status_code}:[/red] {exc.response.text}")
        raise typer.Exit(1)
    except httpx.RequestError as exc:
        console.print(f"[red]Cannot reach Quality API:[/red] {exc}")
        raise typer.Exit(1)


def print_json(data: dict) -> None:
    console.print_json(json.dumps(data, default=str))


@app.command()
def check(
    repo: str = typer.Option("checkout", "--repo"),
    commit: str = typer.Option("working-tree", "--commit"),
    environment: str = typer.Option("qa", "--env"),
    file: list[str] = typer.Option([], "--file", help="Changed file; repeat option. Auto-detects git diff when omitted."),
):
    """Run environment readiness + test impact analysis."""
    payload = {"repository": repo, "commit": commit, "environment": environment, "changed_files": changed_files(file)}
    print_json(request("POST", "/check", payload))


@test_app.command("changed")
def test_changed(
    repo: str = typer.Option("checkout", "--repo"),
    commit: str = typer.Option("working-tree", "--commit"),
    environment: str = typer.Option("qa", "--env"),
    file: list[str] = typer.Option([], "--file"),
):
    """Select and execute tests affected by current code changes."""
    payload = {"repository": repo, "commit": commit, "environment": environment, "changed_files": changed_files(file)}
    result = request("POST", "/runs/changed", payload)
    print_json(result)
    if result["summary"]["gate"] == "BLOCK":
        raise typer.Exit(1)


@user_app.command("reserve")
def reserve_user(
    domain: str = typer.Argument("checkout"),
    environment: str = typer.Option("qa", "--env"),
    ttl: int = typer.Option(30, "--ttl"),
):
    """Reserve an isolated test user."""
    print_json(request("POST", "/data/users/reserve", {"domain": domain, "environment": environment, "ttl_minutes": ttl}))


@data_app.command("create-order")
def create_order(
    environment: str = typer.Option("qa", "--env"),
    locale: str = typer.Option("en-US", "--locale"),
    sku: str = typer.Option("DEMO-SKU-001", "--sku"),
    quantity: int = typer.Option(1, "--quantity"),
):
    """Create disposable order test data."""
    print_json(request("POST", "/data/orders", {"environment": environment, "locale": locale, "sku": sku, "quantity": quantity}))


@env_app.command("check")
def env_check(environment: str = typer.Argument("qa")):
    """Check readiness for an environment."""
    result = request("POST", "/env/check", {"environment": environment})
    table = Table(title=f"Environment Readiness: {environment}")
    table.add_column("Check")
    table.add_column("Status")
    table.add_column("Detail")
    for item in result.get("results", []):
        detail = item.get("detail") or str(item.get("latencyMs", ""))
        table.add_row(str(item.get("name")), str(item.get("status")), detail)
    console.print(table)
    console.print(f"Overall: [bold]{result.get('status')}[/bold]")


@app.command()
def reproduce(run_id: str = typer.Argument(..., help="CI/quality run ID")):
    """Re-run the same selected tests and environment as a prior run."""
    print_json(request("POST", f"/runs/{run_id}/reproduce"))


@failure_app.command("analyze")
def failure_analyze(run_id: str = typer.Argument(...)):
    """Classify failures, probable root causes, evidence, and owner."""
    print_json(request("POST", f"/failures/analyze/{run_id}"))


@app.command()
def report():
    """Show current quality summary."""
    data = request("GET", "/reports/summary")
    table = Table(title="Developer Quality Report")
    table.add_column("Metric")
    table.add_column("Value", justify="right")
    table.add_row("Total runs", str(data["runs"]["total"]))
    table.add_row("Passed", str(data["runs"]["passed"]))
    table.add_row("Failed", str(data["runs"]["failed"]))
    table.add_row("Failure records", str(data["failures"]))
    table.add_row("Environment checks", str(data["environmentChecks"]))
    console.print(table)


if __name__ == "__main__":
    app()
