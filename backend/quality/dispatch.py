"""One subprocess or Kubernetes Job per shard, all commands from the fixed catalog."""
import json
import os
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from quality.catalog import CASES


def kubectl(*args, data=None, timeout=30):
    return subprocess.run(["kubectl", "-n", os.getenv("QUALITY_NAMESPACE", "quality"), *args],
                          input=data, text=True, capture_output=True, check=True,
                          timeout=timeout).stdout


def job(keys, timeout):
    name = "quality-" + uuid.uuid4().hex
    spec = {"apiVersion": "batch/v1", "kind": "Job", "metadata": {"name": name},
            "spec": {"backoffLimit": 0, "activeDeadlineSeconds": timeout,
                     "ttlSecondsAfterFinished": 600, "template": {"spec": {
                         "automountServiceAccountToken": False, "restartPolicy": "Never",
                         "containers": [{"name": "worker", "image": os.environ["QUALITY_IMAGE"],
                            "imagePullPolicy": "IfNotPresent",
                            "command": ["python", "-m", "quality.worker", *keys],
                            "resources": {"requests": {"cpu": "250m", "memory": "256Mi"},
                                          "limits": {"cpu": "2", "memory": "1Gi"}},
                            "securityContext": {"runAsNonRoot": True, "allowPrivilegeEscalation": False,
                                                "capabilities": {"drop": ["ALL"]}}}]}}}}
    kubectl("create", "-f", "-", data=json.dumps(spec))
    try:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            status = json.loads(kubectl("get", "job", name, "-o", "json")).get("status", {})
            if status.get("succeeded"):
                return kubectl("logs", "job/" + name)
            if status.get("failed"):
                break
            time.sleep(2)
        raise RuntimeError("Job did not complete")
    finally:
        kubectl("delete", "job", name, "--wait=false", "--ignore-not-found")


def shard(keys, index, engine):
    timeout = 90 * len(keys) + 60
    start = time.monotonic()
    try:
        if engine == "kubernetes":
            out = job(keys, timeout)
        elif engine == "local":
            out = subprocess.run([sys.executable, "-m", "quality.worker", *keys],
                                 text=True, stdout=subprocess.PIPE, check=True,
                                 timeout=timeout).stdout
        else:
            raise ValueError("Unsupported executor")
        rows = json.loads(out.strip().splitlines()[-1])
        if [r["id"] for r in rows] != keys or any(
                r["status"] not in {"PASS", "FAIL", "ERROR"} or
                not 0 <= r["seconds"] <= timeout or not 0 <= r["cpu"] < 100000 for r in rows):
            raise ValueError("Unexpected evidence")
    except (OSError, RuntimeError, subprocess.SubprocessError, LookupError, ValueError, TypeError) as exc:
        print(f"Shard {index} failed: {type(exc).__name__}", file=sys.stderr)
        rows = [dict(id=k, status="ERROR", cpu=0, seconds=0) for k in keys]
    elapsed = time.monotonic() - start
    for row in rows:
        row.update(shard=index, adapter=CASES[row["id"]][0], team=CASES[row["id"]][2],
                   workerSeconds=round(elapsed / len(rows), 4))
    return rows


def dispatch(ids):
    if not ids:
        return []
    if len(set(ids)) != len(ids) or not set(ids) <= CASES.keys():
        raise ValueError("Unknown or duplicate case")
    parallel = min(max(1, int(os.getenv("QUALITY_SHARDS", "3"))), len(ids), 6)
    engine = os.getenv("QUALITY_EXECUTOR", "local")
    with ThreadPoolExecutor(parallel) as pool:
        futures = [pool.submit(shard, ids[i::parallel], i+1, engine) for i in range(parallel)]
        return [row for future in futures for row in future.result()]
