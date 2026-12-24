# Architecture

## High-level design

```text
Developer
   |
   v
qa CLI -------------------------- Quality Portal (React)
   |                                      |
   +------------------+-------------------+
                      v
                FastAPI Control Plane
                      |
     +----------------+-------------------------------+
     |                |              |                |
     v                v              v                v
Test Impact       Test Data      Env Readiness    Test Runner
     |                |              |                |
     +----------------+--------------+----------------+
                      |
                      v
                Failure Analyzer
                rules + optional AI
                      |
                      v
                  PostgreSQL
```

## Design choice: modular monolith first

The backend is intentionally one deployable service with separate domain modules. This gives the platform one API, one transaction model, and low operational overhead while the product is young. Each module has a service boundary and can later become its own service without changing the CLI contract.

## Component responsibilities

| Component | Responsibility | Important design property |
|---|---|---|
| `qa` CLI | Developer entry point; auto-detects git diff | Thin client; no quality logic duplicated locally |
| Test Impact | Map changed paths/components to relevant tests and compute risk | Deterministic and explainable |
| Test Data | Reserve users and create disposable entities | Persistent reservations; TTL-ready |
| Environment Readiness | Verify DB + configured service endpoints | Prevents running tests in a broken environment |
| Test Runner | Create selected-test/reproduction runs | Adapter boundary for Playwright/JUnit/GHA later |
| Failure Analyzer | Classify failure evidence and assign probable owner | Heuristics first; optional LLM enrichment |
| Quality Portal | Leadership/developer visibility | Reads the same API as CLI |
| PostgreSQL | Source of truth for runs, mappings, reservations and failure evidence | Durable, relational and queryable |

## AI boundary

AI is **not** required for deterministic actions such as selecting tests, checking database availability, or deciding whether an HTTP endpoint responded. It is used only where semantic interpretation adds value: failure categorization, probable root-cause wording, and ownership suggestions.

If `AI_ENABLED=false`, the platform remains fully functional using evidence-based rules. If AI is enabled but fails, analysis falls back to rules. This avoids an LLM outage blocking CI.

## Live runtime

The platform runs the catalog in backend/quality. Each shard starts a private HTTP fixture. Playwright and pytest use Python, while JUnit runs through the Java console launcher. A subprocess timeout or invalid XML blocks the selected run. The controller schedules local subprocesses or submits shards to a persistent FIFO queue. In Kubernetes the scheduler claims tickets atomically, starts one Job per shard, archives evidence and deletes the Job. See [Kubernetes operations](KUBERNETES.md).

The run summary stores case IDs, results, owner, elapsed seconds, CPU seconds and estimated cost. The team view aggregates the newest 100 runs. Prometheus counters cover the current API process lifetime. OpenTelemetry exports dispatch spans with run identifiers and selection counts.

The release workflow separately qualifies the pinned API and contract repositories. The release job requires all four jobs, including Compose and Kubernetes, to succeed. It has no deployment permissions.
