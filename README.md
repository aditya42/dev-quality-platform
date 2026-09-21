# Developer Quality Platform

A GitHub-ready skeleton that gives developers one quality control plane through a `qa` CLI and a web portal.

```text
Developer -> qa CLI -> Test Impact / Test Data / Environment Readiness
                    -> Test Runner -> Failure Analyzer -> Quality Portal
```

## What is included

- **Frontend:** React + TypeScript + Vite dashboard.
- **Backend:** FastAPI domain modules for impact, data, readiness, runs, failures, and reporting.
- **Database:** PostgreSQL 16 with SQLAlchemy models and seed data.
- **CLI:** installable Python `qa` command matching the proposed developer experience.
- **AI:** optional OpenAI-compatible failure analysis with deterministic heuristic fallback.
- **Local runtime:** Docker Compose.

## Start locally

```bash
cp .env.example .env
docker compose up --build
```

Open:

- Portal: `http://localhost:8080`
- API docs: `http://localhost:8000/docs`
- API health: `http://localhost:8000/api/v1/health`

Optional backend smoke test (uses local SQLite):

```bash
make smoke
```

Install the CLI on your host:

```bash
python -m pip install -e ./cli
qa --help
```

## Developer commands

```bash
qa check --repo checkout --env qa
qa test changed --repo checkout --env qa
qa user reserve checkout --env qa
qa data create-order --env qa --sku DEMO-SKU-001
qa env check qa
qa reproduce <run-id>
qa failure analyze <run-id>
qa report
```

When `--file` is not supplied, `qa check` and `qa test changed` attempt to read the local Git diff automatically. You can also be explicit:

```bash
qa test changed \
  --repo checkout \
  --file services/checkout/checkout_service.py \
  --file services/payment/card_service.py
```

## Main API contract

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/check` | Environment readiness + impact recommendation |
| POST | `/api/v1/impact/analyze` | Change-to-test impact analysis |
| POST | `/api/v1/data/users/reserve` | Reserve isolated test user |
| POST | `/api/v1/data/orders` | Create disposable order data |
| POST | `/api/v1/env/check` | Readiness checks |
| POST | `/api/v1/runs/changed` | Select and execute changed tests |
| POST | `/api/v1/runs/{id}/reproduce` | Reproduce a previous run |
| POST | `/api/v1/failures/analyze/{id}` | Failure classification/root-cause assistance |
| GET | `/api/v1/reports/summary` | Portal/report summary |

## Demo mode vs real execution

`DEMO_MODE=true` is the default so the complete workflow is visible without a test framework. The runner deterministically simulates results and clearly marks its summary as `mode=demo`.

For real use, set `DEMO_MODE=false` and implement runner adapters that dispatch `selected_tests` to Playwright, pytest, TestNG/JUnit, GitHub Actions, Jenkins, or your device farm. Keep the `/runs/changed` API stable while swapping the execution backend.

## AI configuration

The platform works without AI. To add semantic failure triage:

```env
AI_ENABLED=true
AI_BASE_URL=https://api.openai.com/v1
AI_API_KEY=...
AI_MODEL=gpt-5.6
```

AI receives only the test ID, failure message, and captured evidence. If the call fails, deterministic heuristics remain the source of analysis.

## Production hardening checklist

Use Alembic migrations; authenticate CLI/API with SSO/OIDC; add RBAC; store test artifacts in object storage; add CODEOWNERS/service-catalog ownership; use a queue for execution; add retry/idempotency keys; enforce secret management; add OpenTelemetry; add GitHub/Bitbucket webhooks; and build coverage-derived dependency mappings.

See `docs/ARCHITECTURE.md`, `docs/DATA_MODEL.md`, and `docs/ROADMAP.md`.
