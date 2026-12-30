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
