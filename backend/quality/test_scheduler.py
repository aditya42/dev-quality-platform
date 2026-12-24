import uuid
import pytest
from fastapi import HTTPException
from quality import scheduler as queue
from quality.cluster import manifest


def test_queue(tmp_path, monkeypatch):
    monkeypatch.setenv("QUEUE_DB", str(tmp_path / "queue.db"))
    queue.initialize()
    first, second = uuid.uuid4(), uuid.uuid4()
    body = queue.Shard(cases=["CHK-001"])
    queue.enqueue(first, body)
    queue.enqueue(first, body)
    queue.enqueue(second, body)
    with pytest.raises(HTTPException) as conflict:
        queue.enqueue(first, queue.Shard(cases=["CAT-001"]))
    assert conflict.value.status_code == 409
    for invalid in [[], ["UNKNOWN"], ["CHK-001", "CHK-001"]]:
        with pytest.raises(HTTPException):
            queue.enqueue(uuid.uuid4(), queue.Shard(cases=invalid))
    original = queue.claim()
    assert original[0] == first.hex
    queue.initialize()
    assert queue.claim() == original

    class Broken:
        deleted = []
        def run(self, name, ids, timeout):
            return []
        def delete(self, name):
            self.deleted.append(name)

    cluster = Broken()
    queue.process(cluster, original)
    assert queue.evidence(first)["state"] == "error"
    assert cluster.deleted == ["qa-" + first.hex]
    assert queue.claim()[0] == second.hex
    assert queue.claim() is None


def test_job_isolation(monkeypatch):
    monkeypatch.setenv("QUALITY_IMAGE", "quality-worker:ci")
    monkeypatch.setenv("WORKER_RESOURCES", '{"limits":{"memory":"1Gi","cpu":"2"}}')
    monkeypatch.setenv("JOB_TTL", "300")
    spec = manifest("sample", ["AUTH-001"], 150)["spec"]
    pod = spec["template"]["spec"]
    assert spec["ttlSecondsAfterFinished"] == 300
    assert spec["activeDeadlineSeconds"] == 150
    assert not pod["automountServiceAccountToken"]
    assert "env" not in pod["containers"][0]
    assert pod["containers"][0]["resources"]["limits"]["memory"] == "1Gi"
