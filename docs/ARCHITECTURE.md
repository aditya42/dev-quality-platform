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

## Scale-out path

1. Add a queue (Kafka/SQS/RabbitMQ) between runner and execution workers.
2. Add runner adapters for Playwright, pytest, JUnit/TestNG, GitHub Actions, Jenkins, and device labs.
3. Replace path-only impact mapping with dependency graph + coverage telemetry.
4. Move reservations into a dedicated Test Data service when contention grows.
5. Add OpenTelemetry and warehouse/history for trend analysis.
6. Split high-volume modules behind the same `/api/v1` contract only when necessary.
