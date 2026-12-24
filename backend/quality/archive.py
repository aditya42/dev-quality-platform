"""Re-read persisted shard evidence after worker deletion and scheduler restart."""
import json
import os
from pathlib import Path

import httpx

run = json.loads(Path("execution.json").read_text())
rows = run["summary"]["results"]
tickets = {r["ticket"] for r in rows}
assert len(tickets) == min(3, len(rows))
archive = Path("shard-evidence")
archive.mkdir(exist_ok=True)
intervals = []
with httpx.Client(base_url=os.environ["QUALITY_QUEUE_URL"], trust_env=False) as client:
    assert client.get("/ready").json()["slots"] == 2
    for ticket in sorted(tickets):
        path = "/tickets/" + ticket
        assert client.get(path).status_code == 401
        reply = client.get(path, headers={"Authorization": "Bearer " + os.environ["QUEUE_TOKEN"]})
        report = reply.raise_for_status().json()
        assert report["state"] == "complete"
        expected = [r for r in rows if r["ticket"] == ticket]
        assert report["cases"] == [r["id"] for r in expected]
        assert report["queued"] <= report["started"] <= report["finished"]
        intervals.append((report["seq"], report["started"], report["finished"]))
        assert len(report["evidence"]) == len(expected)
        for item, saved in zip(expected, report["evidence"]):
            assert all(item[k] == saved[k] for k in ("id", "status", "cpu", "seconds"))
        (archive / (ticket + ".json")).write_text(json.dumps(report, indent=2))
starts = [start for _, start, _ in sorted(intervals)]
assert starts == sorted(starts), "FIFO admission violated"
peak = max(sum(a <= t < b for _, a, b in intervals) for t in starts)
assert peak <= 2, "Concurrency limit exceeded"
print(f"Peak active shards: {peak}")
print(f"Recovered {len(tickets)} shard reports after scheduler restart")
