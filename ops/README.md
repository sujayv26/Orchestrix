# Operating the portfolio demo

Run these commands in PowerShell from the repository root with Docker Desktop in Linux mode. Use an unused project name. The demo has its own temporary PostgreSQL 17 data directory. Stopping its database loses the data. Never point these commands at an existing system.

## Local container

```powershell
$env:ORCHESTRIX_DATABASE_PASSWORD = [guid]::NewGuid().ToString("N")
$demo = @("compose", "-p", "orbit-lab", "-f", "compose.demo.yaml")
docker build -t orchestrix:p5 .
docker @demo up --wait
python ops/smoke.py http://127.0.0.1:18055
```

The one-shot migration service runs `alembic upgrade head` followed by `alembic check`. Online commands use a PostgreSQL transaction advisory lock before reading the current revision. A contender fails closed. Inspect the active deploy before retrying. The API process never migrates. The loopback HTTP exception applies only to this testing profile.

## Seed and review

Only on an **empty** `orchestrix_demo`, provision the synthetic scenario once. The operator script takes an exclusive lock, rejects existing users or workspaces and exercises a fixed manager approval through FastAPI. It is outside the runtime image. Keep credentials in the current session and use a private password manager for access. Never send the manager password to reviewers.

```powershell
$env:DEMO_OWNER_PASSWORD = [guid]::NewGuid().ToString("N")
$env:DEMO_VIEWER_PASSWORD = [guid]::NewGuid().ToString("N")
Get-Content ops/portfolio.py -Raw | docker @demo exec -T -e DEMO_OWNER_PASSWORD -e DEMO_VIEWER_PASSWORD web python -
```

At [local sign-in](http://127.0.0.1:18055), use `viewer@orchestrix.invalid` with the corresponding generated viewer password. The private operator account is `manager@orchestrix.invalid`. The contributor password is random and discarded. Never use personal data. After partial initialization, diagnose the failure and use a new empty target. The seed intentionally refuses to overwrite records.

1. Open **Orbit Engineering Demo / Checkout reliability**. In **Dependencies**, inspect Authentication. Five tasks are downstream. The Marketing branch and latency instrumentation are independent of the blocker.
2. In **Intelligence**, ask **What evidence supports Authentication?** Inspect issue 42, version 2 and expand the typed tool steps. The repository is simulated. A matching excerpt still requires human judgment.
3. Inspect the applied decision and the pending checkout proposal with the owner on isolated data. Compare the review diff to the official plan and inspect **Audit**. The viewer must receive a denial for approval and audit access.

## Measure and recover locally

Use a quiet local stack with no other clients. The script waits between sample groups to respect the simulated provider verification limit. Start at least a minute after browser testing. Each group warms once, then measures 20 calls including loopback HTTP and JSON validation. p95 is the 19th sorted observation. Only the graph uses two readers.

```powershell
Get-Content ops/measure.py -Raw | docker @demo exec -T -e DEMO_OWNER_PASSWORD web python -
docker @demo cp ops/restore.sh db:/tmp/restore.sh
docker @demo exec -T db sh /tmp/restore.sh
```

The drill restores a custom-format dump into a separate database in the disposable instance, compares revision and domain aggregates and requires one applied audit event. Keep the source untouched. This covers a logical restore on one host. Offsite retention, regional failure, recovery time and maximum acceptable data loss remain open.

## Optional local monitoring

Start with a fresh demo. Keep the same database password throughout. Generate two different local secrets. The scrape file is ignored by Git and Docker. Never publish resolved Compose configuration.

```powershell
New-Item -ItemType Directory -Force secrets | Out-Null
$env:ORCHESTRIX_METRICS_TOKEN = [guid]::NewGuid().ToString("N")
$env:GF_SECURITY_ADMIN_PASSWORD = [guid]::NewGuid().ToString("N")
[IO.File]::WriteAllText("$PWD/secrets/scrape", $env:ORCHESTRIX_METRICS_TOKEN)
$monitor = $demo + @("-f", "compose.monitoring.yaml", "--profile", "monitoring")
docker @monitor up --wait
docker @monitor exec prometheus promtool check config /etc/prometheus/prometheus.yml
docker @monitor exec prometheus promtool query instant http://localhost:9090 up
```

[Grafana](http://127.0.0.1:13055) uses the local admin password above. Verify a scrape value of 1 after 15 seconds. Prometheus has no host port. The API returns 404 for metrics unless the separate bearer secret matches. Leave it unset on Render. Metrics reset with the single process. The web health check updates the two probe gauges every five seconds. Latency covers receipt through response headers, excluding streaming. Counters use fixed scope, HTTP status class, route kind and allowlisted tool outcomes. A retry is an explicit workflow recovery request. Provider failures count unsuccessful model attempts or an outer question timeout. No query, task, identity or prompt is a label.

The four local rules evaluate availability, repeated server errors, graph/provider failures and sustained mean API latency. Inspect Grafana and redacted logs by correlation ID. Verify PostgreSQL before restarting. Investigate a slow query before increasing pool limits. A failed workflow must be resumed by its authorized owner. Check its receipt before resubmission. No external notification service is configured.

Use `docker @monitor down` or `docker @demo down` for the corresponding disposable stack after testing. Remove only the generated local scrape file when finished.
