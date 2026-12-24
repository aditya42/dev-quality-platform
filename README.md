# Developer Quality Platform

Run a selected regression suite from the CLI, portal or pull request. The platform maps changed files to test owners and runs Playwright, pytest and JUnit against an isolated checkout fixture. GitHub Actions also qualifies the linked Java API and Pact repositories.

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

## Start locally in demo mode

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

## Live execution

Use Docker Compose v2 and Bash. The image includes Chromium, Python and Java 21. Source the credential script in your shell before starting Compose. The generated credentials last for the session and running containers. Keep these services on loopback.

```bash
source scripts/live.sh
docker compose up -d --build
python -m pip install -e ./cli
qa test changed --repo checkout --file services/payment/card.py
qa test changed --repo checkout --file backend/quality/ShopTest.java
```

The first command selects the payment decline test. The Java file selects auth and catalog. Unmapped paths, mixed unknown changes and empty input run all six checks. The repository and commit label the request. Workers run reviewed code packaged in the image and never execute commands supplied by callers.

Open [the portal](http://localhost:8080). Copy the value of QUALITY_TOKEN from your local shell into **Session access**. Choose **Run selected tests** to see the results. The token stays in page memory. The demo remains available with DEMO_MODE=true and no identities. Simulated results have gate DEMO.

### Ownership, permissions and history

| Role | Generated variable | Permissions |
| --- | --- | --- |
| Viewer | QUALITY_VIEWER | Read reports and teams, request impact analysis |
| Operator | QUALITY_TOKEN | Viewer plus run, reproduce, analysis and test data operations |
| Admin | QUALITY_ADMIN | Operator plus audit review and quarantine removal |

Live access requires a bearer token mapped to an actor and role via QUALITY_IDENTITIES. Use a secret manager outside this local exercise. The database stores authorization decisions for writes, denied requests, audit access, run decisions and quarantine changes. The audit API returns the latest 200 events.

```bash
curl -fsS -H "Authorization: Bearer $QUALITY_ADMIN" http://localhost:8000/api/v1/audit
curl -fsS -H "Authorization: Bearer $QUALITY_VIEWER" http://localhost:8000/api/v1/teams
# Only after investigating and correcting the underlying failure
curl -X DELETE -H "Authorization: Bearer $QUALITY_ADMIN" http://localhost:8000/api/v1/quarantine/CHK-002
```

A failed assertion is retried once. A pass on retry quarantines that case and blocks the current run. Subsequent selections report QUARANTINED until an admin restores it. Infrastructure errors do not trigger quarantine. Quarantine persists in the configured database. Disposable CI databases are separate from your local history.

### Distributed execution and PR validation

The [workflow](.github/workflows/qualification.yml) and local demo use the same [Helm chart](deploy/quality) and [Kind script](scripts/kind.sh). Install Docker, Python 3.12, kubectl, Kind, Helm and OpenSSL. Run these commands from the repository root in a virtual environment. Use a machine without a Kind cluster named quality.

```bash
python -m pip install -r backend/requirements.txt
docker build -t quality-worker:ci backend
bash scripts/kind.sh
```

The script creates a disposable cluster, installs the scheduler, submits the selected checks, waits for worker cleanup and restarts the scheduler. It reads back each report and removes its own cluster on exit. It leaves the combined result in `backend/execution.json` and individual reports in `backend/shard-evidence/`. Use `KEEP_KIND=true bash scripts/kind.sh` for inspection. See [deployment and operations](docs/KUBERNETES.md) for queue access and cleanup.

Each pull request uses the base-to-merge diff. Local checks use the CLI diff or explicit file paths. The central release job requires successful Compose and Kubernetes jobs plus pinned revisions of [Java API automation](https://github.com/aditya42/java-api-test-automation-platform) and [Pact contracts](https://github.com/aditya42/contract-testing-framework). The linked suites run in separate CI jobs, including Docker integration tests, broker compatibility and Kafka. Inspect the api, contracts, platform-evidence and release-decision artifacts. A passing execution gate covers its own selection. Only the workflow release job combines the suites. Repository branch protection and deployment are outside this workflow.

### Telemetry and cost

- [Grafana](http://localhost:3000/d/quality-platform) uses admin and GRAFANA_PASSWORD in live mode. [Prometheus](http://localhost:9090) scrapes the API metrics endpoint. [Jaeger](http://localhost:16686) shows quality.dispatch traces.
- QUALITY_SHARDS defaults to three with a maximum of six. Worker wall time, including startup and excluding time waiting for a queue slot, is divided equally among checks in each shard. CPU seconds measure child processes. Estimated USD equals allocated seconds times QUALITY_HOURLY_USD divided by 3600. The default 0.12 rate is illustrative. External framework jobs and control-plane overhead are excluded.
- The portal reports live outcomes among the most recent 100 runs. Counters reset on process restart. Use stable storage and authentication for monitoring outside the local lab.

## AI configuration

The platform works without AI. To add semantic failure triage:

```env
AI_ENABLED=true
AI_BASE_URL=https://api.openai.com/v1
AI_API_KEY=...
AI_MODEL=gpt-5.6
```

AI receives only the test ID, failure message, and captured evidence. If the call fails, deterministic heuristics remain the source of analysis.

## Further production work

Use migrations, SSO, external audit retention, tenant isolation, a durable queue and shared CI history before a multi-tenant rollout. See [architecture](docs/ARCHITECTURE.md) and [roadmap](docs/ROADMAP.md).
