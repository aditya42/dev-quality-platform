#!/usr/bin/env bash
# Use only a dedicated, disposable Kind cluster.
set -euo pipefail
cd "$(dirname "$0")/.."
helm lint deploy/quality
kind create cluster --name quality --wait 90s
k() { kubectl --context kind-quality -n quality "$@"; }
forward_pid=""
stop_forward() {
  if [[ -n "$forward_pid" ]]; then
    kill "$forward_pid" 2>/dev/null || true
    wait "$forward_pid" 2>/dev/null || true
    forward_pid=""
  fi
}
cleanup() {
  status=$?
  stop_forward
  if ((status)); then
    k get pods,jobs,pvc || true
    k logs deployment/quality-queue --tail=60 || true
    k get events --sort-by=.lastTimestamp | tail -30 || true
  fi
  if [[ "${KEEP_KIND:-false}" != true ]]; then
    kind delete cluster --name quality
  fi
}
trap cleanup EXIT
kind load docker-image quality-worker:ci --name quality
kubectl --context kind-quality create namespace quality
QUEUE_TOKEN=$(openssl rand -hex 32)
export QUEUE_TOKEN
printf '%s' "$QUEUE_TOKEN" | k create secret generic quality-access --from-file=token=/dev/stdin
helm install quality deploy/quality --kube-context kind-quality -n quality --wait --timeout 150s
export QUALITY_QUEUE_URL=http://127.0.0.1:18080 QUALITY_EXECUTOR=kubernetes QUALITY_SHARDS=3
forward() {
  k port-forward svc/quality-queue 18080:8080 >/dev/null &
  forward_pid=$!
  for _ in {1..30}; do
    kill -0 "$forward_pid"
    if curl -fs "$QUALITY_QUEUE_URL/ready" >/dev/null; then return 0; fi
    sleep 1
  done
  return 1
}
forward
cd backend
python -m quality.ci
for _ in {1..45}; do
  running=$(k get jobs,pods -l app=quality-worker -o name)
  if [[ -z "$running" ]]; then break; fi
  sleep 1
done
remaining=$(k get jobs,pods -l app=quality-worker -o name)
[[ -z "$remaining" ]]
stop_forward
k rollout restart deployment/quality-queue
k rollout status deployment/quality-queue --timeout=120s
forward
python -m quality.archive
