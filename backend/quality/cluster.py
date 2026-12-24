"""In-cluster Job driver. Only the queue service has a Kubernetes identity."""
import json
import os
from pathlib import Path
import ssl
import time

import httpx

SA = Path("/var/run/secrets/kubernetes.io/serviceaccount")


def manifest(name, ids, timeout):
    worker = {
        "name": "worker", "image": os.environ["QUALITY_IMAGE"],
        "imagePullPolicy": "IfNotPresent",
        "command": ["python", "-m", "quality.worker", *ids],
        "resources": json.loads(os.environ["WORKER_RESOURCES"]),
        "securityContext": {"runAsNonRoot": True, "allowPrivilegeEscalation": False,
                            "capabilities": {"drop": ["ALL"]}, "seccompProfile": {"type": "RuntimeDefault"}},
    }
    labels = {"app": "quality-worker", "ticket": name}
    return {"apiVersion": "batch/v1", "kind": "Job",
            "metadata": {"name": name, "labels": labels},
            "spec": {"backoffLimit": 0, "activeDeadlineSeconds": timeout,
                     "ttlSecondsAfterFinished": int(os.environ["JOB_TTL"]),
                     "template": {"metadata": {"labels": labels}, "spec": {
                         "automountServiceAccountToken": False, "restartPolicy": "Never",
                         "containers": [worker]}}}}


class Cluster:
    def __init__(self):
        ns = (SA / "namespace").read_text().strip()
        self.jobs = f"/apis/batch/v1/namespaces/{ns}/jobs"
        self.pods = f"/api/v1/namespaces/{ns}/pods"
        self.client = httpx.Client(base_url="https://kubernetes.default.svc",
                                   verify=ssl.create_default_context(cafile=str(SA / "ca.crt")),
                                   trust_env=False, timeout=15)

    def request(self, method, url, **kwargs):
        token = (SA / "token").read_text().strip()
        return self.client.request(method, url, headers={"Authorization": "Bearer " + token}, **kwargs)

    def run(self, name, ids, timeout):
        response = self.request("POST", self.jobs, json=manifest(name, ids, timeout))
        if response.status_code != 409:
            response.raise_for_status()
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            item = self.request("GET", self.jobs + "/" + name).raise_for_status().json()
            if item["metadata"]["labels"].get("ticket") != name:
                raise RuntimeError("Unexpected Job")
            status = item.get("status", {})
            if status.get("failed"):
                raise RuntimeError("Worker failed")
            if status.get("succeeded"):
                pods = self.request("GET", self.pods, params={"labelSelector": "ticket=" + name})
                pod, = pods.raise_for_status().json()["items"]
                if pod["metadata"]["ownerReferences"][0]["uid"] != item["metadata"]["uid"]:
                    raise RuntimeError("Unexpected pod")
                path = self.pods + "/" + pod["metadata"]["name"] + "/log"
                output = self.request("GET", path).raise_for_status().text
                return json.loads(output.strip().splitlines()[-1])
            time.sleep(1)
        raise TimeoutError("Worker deadline exceeded")

    def delete(self, name):
        response = self.request("DELETE", self.jobs + "/" + name,
                                json={"propagationPolicy": "Background"})
        if response.status_code != 404:
            response.raise_for_status()
