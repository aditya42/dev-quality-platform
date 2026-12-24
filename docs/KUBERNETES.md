# Kubernetes execution

The [Kind demo](../scripts/kind.sh) is the reference deployment. Live Compose uses local processes unless explicitly configured to contact a queue. The Kubernetes client sends catalog IDs to the scheduler. It cannot supply shell commands or override the image.

```mermaid
flowchart TD
    A[Impact selection] --> B[Parallel shard requests]
    B --> C[Authenticated scheduler]
    C --> D[(FIFO tickets on PVC)]
    D --> E[Available execution slot]
    E --> F[Kubernetes Job]
    F --> G{Valid worker evidence?}
    G -->|Yes| H[Archive case results]
    G -->|No| I[Archive error and block]
    H --> J[Delete Job and pods]
    I --> J
    H --> K[Release checks]
```

## Configure the Helm release

| Setting | Default | Purpose |
| --- | --- | --- |
| image | quality-worker:ci | Locally loaded Docker image for scheduler and Jobs |
| slots | 2 | Maximum concurrent scheduler workers across callers |
| workerResources.requests | 250m CPU, 256Mi | Resources requested per pod |
| workerResources.limits | 2 CPUs, 1Gi | Resource ceiling per pod |
| ttlSeconds | 300 | Fallback cleanup after a Job finishes |
| storage | 1Gi | ReadWriteOnce claim for SQLite tickets and reports |
| existingSecret | quality-access | Namespace Secret with a token key of at least 32 characters |

The chart renders the non-sensitive settings into a ConfigMap. The script generates a temporary credential and sends it to kubectl on stdin. The scheduler reads it from a Secret. Workers have no service account token or queue credentials. Only deploy this controller in a dedicated namespace. Its Role can create and delete Jobs, list pods and retrieve logs in that namespace.

## Inspect a retained Kind lab

Use the KEEP_KIND option in the README. Run in a private shell with command tracing off.

```bash
kubectl --context kind-quality -n quality get deployment,jobs,pods,pvc
helm --kube-context kind-quality -n quality get values quality --all
kubectl --context kind-quality -n quality port-forward svc/quality-queue 18080:8080
```

In a second shell at the repository root, run the following to use the same queue again.

```bash
export QUALITY_EXECUTOR=kubernetes QUALITY_QUEUE_URL=http://127.0.0.1:18080
export QUEUE_TOKEN="$(kubectl --context kind-quality -n quality get secret quality-access -o jsonpath='{.data.token}' | base64 -d)"
cd backend
python -m quality.ci
python -m quality.archive
unset QUEUE_TOKEN
```

Stop the port-forward and remove only this disposable lab with `kind delete cluster --name quality`. The PVC is part of the lab. Keep the exported files or the GitHub Actions artifacts before deletion.

## Failure behavior

- Ticket IDs are UUIDs. Repeated submission of the same ID and ordered selection returns the same ticket. Conflicting or unknown selections are rejected.
- Each scheduler thread claims the oldest queued ticket in a SQLite transaction. QUALITY_SHARDS controls client partitioning, while slots bounds cluster-wide admission for this release. Each Job has a 60 second startup allowance plus 90 seconds per check. QUEUE_WAIT_SECONDS adds 300 seconds of client waiting by default. A client timeout blocks the run and does not cancel a submitted ticket.
- The scheduler stores evidence before requesting deletion. An interrupted scheduler reclaims unfinished tickets and reuses deterministic Job names and deadlines. Execution is at least once if a completed Job disappears before evidence is saved. Use only isolated, repeatable tests.
- The API accepts a shared operator credential through a local port-forward. Use an authenticated encrypted transport outside Kind. One scheduler replica owns the database. It is not a high-availability queue. For long-lived installations, plan backups, retention and disk monitoring. The archive has no automatic pruning.
