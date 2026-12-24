"""One subprocess or Kubernetes Job per shard, all commands from the fixed catalog."""
import json
import os
import subprocess
import sys
import time
import uuid

import httpx
from concurrent.futures import ThreadPoolExecutor

from quality.catalog import CASES


def job(keys, timeout):
    path = "/tickets/" + uuid.uuid4().hex
    headers = {"Authorization": "Bearer " + os.environ["QUEUE_TOKEN"]}
    with httpx.Client(base_url=os.environ["QUALITY_QUEUE_URL"], headers=headers,
                      timeout=20, trust_env=False) as client:
        client.put(path, json={"cases": keys}).raise_for_status()
        end = time.monotonic() + timeout + int(os.getenv("QUEUE_WAIT_SECONDS", "300"))
        while time.monotonic() < end:
            report = client.get(path).raise_for_status().json()
            if report["state"] == "error":
                return report
            if report["state"] == "complete":
                return report
            time.sleep(1)
    raise RuntimeError("Queue wait expired")


def shard(keys, index, engine):
    timeout = 90 * len(keys) + 60
    report = None
    start = time.monotonic()
    try:
        if engine == "kubernetes":
            report = job(keys, timeout)
            if report["state"] == "error":
                raise RuntimeError("Scheduler reported a failed Job")
            out = json.dumps(report["evidence"])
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
    except (httpx.HTTPError, OSError, RuntimeError, subprocess.SubprocessError, LookupError, ValueError, TypeError) as exc:
        print(f"Shard {index} failed: {type(exc).__name__}", file=sys.stderr)
        rows = [dict(id=k, status="ERROR", cpu=0, seconds=0) for k in keys]
    elapsed = time.monotonic() - start
    if report:
        elapsed = report["finished"] - report["started"]
    for row in rows:
        if report:
            row.update(ticket=report["ticket"], queueSeconds=round(report["started"]-report["queued"], 4))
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
