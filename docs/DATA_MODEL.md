# Data model

- `repositories`: known source repositories.
- `test_cases`: canonical test inventory with component and tags.
- `test_mappings`: source-path/component-to-test mappings plus confidence.
- `quality_runs`: selected tests, status, environment, commit and summary.
- `failure_records`: failure message, evidence, category, root cause, owner and analysis source.
- `data_reservations`: reserved/created test resources and expiration metadata.
- `environment_checks`: immutable readiness snapshots.

This skeleton uses SQLAlchemy `create_all` for zero-friction startup. Before production, introduce Alembic migrations, DB credentials from a secret manager, backups/PITR, and read replicas where reporting load warrants them.
