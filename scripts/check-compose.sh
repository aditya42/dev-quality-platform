#!/usr/bin/env bash
set -euo pipefail
source scripts/live.sh
docker compose up --build -d
curl --retry-all-errors --retry 24 --retry-delay 3 -fsS http://localhost:8000/api/v1/health
curl -fsS http://localhost:8080/ > /dev/null
curl -fsS -H "Authorization: Bearer $QUALITY_TOKEN" -H 'Content-Type: application/json' \
  -d '{"repository":"checkout","changed_files":[]}' http://localhost:8000/api/v1/runs/changed > local.json
jq -e '.summary.mode=="local" and .summary.gate=="PASS" and .summary.passed==6' local.json
curl -fsS -H "Authorization: Bearer $QUALITY_VIEWER" http://localhost:8000/api/v1/teams | jq -e 'map(.cpu)|add>0'
docker run --rm --network host -e QUALITY_TOKEN "$(docker compose images -q backend)" python -m quality.portal_check
for i in {1..20}; do
  if curl -fsS http://localhost:16686/api/services | jq -e '.data | index("quality-platform")!=null' &&
     curl -fsS 'http://localhost:9090/api/v1/query?query=quality_cases_total' | jq -e '.data.result|length>0'; then
    curl -fsS -u "admin:$GRAFANA_PASSWORD" http://localhost:3000/api/dashboards/uid/quality-platform | jq -e '.dashboard.panels|length==4'
    exit 0
  fi
  sleep 2
done
exit 1
