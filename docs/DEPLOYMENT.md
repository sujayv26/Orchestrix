# Orchestrix — Deployment and DevOps Strategy

## 1. Deployment objectives

- Establish reproducible development environments.
- Automate code quality checks and testing.
- Containerize application components.
- Enable controlled application releases.
- Maintain secure environment configurations.
- Monitor application reliability and AI usage.
- Support backup, restoration and rollback.
- Minimize unnecessary infrastructure complexity.

## 2. Deployment principles

- Infrastructure and configuration should be version-controlled where appropriate.
- Secrets must remain outside Git.
- Build once and promote validated artifacts between environments.
- Separate development, testing, staging and hosted demo environments.
- Automate repeatable operational tasks.
- Require successful quality gates before deployment.
- Preserve database integrity during releases.
- Avoid premature orchestration complexity.
- Document and rehearse recovery procedures.

## 3. Application environments

| Environment | Purpose |
|---|---|
| Local development | Feature implementation and debugging |
| Testing | Automated and isolated validation |
| Staging | Production-like release verification |
| Hosted demo | Portfolio demonstration with synthetic data |
| Production | Future approved real-user deployment |

The first publicly accessible release is a portfolio demonstration, not an automatically assumed enterprise production system.

## 4. Local development architecture

Use the [developer guide](DEVELOPMENT.md) for separate React and FastAPI servers or the [container runbook](../ops/README.md) for a single-origin synthetic installation. The optional monitoring profile stays local.

## 5. Containerization strategy

The root [Dockerfile](../Dockerfile) pins Node, uv and Python by digest. npm ci and uv sync use the committed locks. Only built browser assets, app code, core migrations and the runtime Python environment are copied to the unprivileged final stage. No model files or development extras are needed. The build includes browser package notices at /assets/THIRD-PARTY.txt. Never add secret build arguments. Keep the allowlist in [.dockerignore](../.dockerignore) narrow.

The server binds PORT, defaults to 8000, disables raw access logs and arbitrary proxy headers, and receives SIGTERM directly. Its graceful shutdown deadline is 20 seconds. A cancelled long workflow can require owner recovery. A single process maintains in-memory limits and counters. Proxy addresses can share a throttle bucket. Do not trust arbitrary client forwarding headers to split it.

## 6. Infrastructure files

[Demo Compose](../compose.demo.yaml) uses a tmpfs database, a one-shot migration job and a read-only API filesystem. [Monitoring](../compose.monitoring.yaml) adds local-only Prometheus and Grafana. [Render Blueprint](../render.yaml) describes one free web service with manual deployments. It does not provision the database.

## 7. Environment configuration

Maintain validated configuration for:

- Application environment.
- Backend host and port.
- Database connection.
- Authentication settings.
- Allowed frontend origins.
- LLM provider.
- Embedding provider.
- Logging level.
- Request limits.
- AI timeouts and retry settings.
- Optional Redis connectivity.
- Optional background worker configuration.

Document required variables in .env.example using placeholders only.

Never store real values for secrets in version control.

Use a relative /api/v1 frontend path by default. If deployments require different origins, use explicitly public runtime configuration so staging and hosted environments can use the same artifact. Keep credentials outside frontend configuration.

## 8. Secrets management

Protect:

- Database passwords.
- Authentication signing keys.
- LLM API credentials.
- Embedding provider credentials.
- GitHub integration credentials.
- Deployment credentials.
- Cloud service credentials.

Use environment-specific secret-management mechanisms.

Prefer short-lived or narrowly scoped deployment credentials when supported.

Prevent secrets from appearing in:

- Git history.
- Docker image layers.
- Build logs.
- Application logs.
- Frontend bundles.
- Public demonstration screenshots.

## 9. Continuous integration

Use GitHub Actions for automated validation.

Trigger CI for relevant branch pushes and pull requests. Start backend checks and disposable PostgreSQL CI during Phase 1. Add frontend checks when the frontend exists and local containers as needed. Pull request review can proceed while checks run; merge requires the mandatory checks to pass.

### Backend CI stages

Milestone 1.3 uses the same digest-pinned Compose test service in development and GitHub Actions. CI generates and masks a new password for each run and starts the test service on the runner's loopback interface. It applies migrations before running the mandatory integration suite and discards the service's in-memory data on stop.

1. Check out repository.
2. Configure approved Python version.
3. Install pinned dependencies.
4. Run Ruff linting.
5. Run formatting checks.
6. Run appropriate mypy checks.
7. Start disposable PostgreSQL database.
8. Apply migrations.
9. Execute unit and integration tests.
10. Execute applicable security and concurrency tests.
11. Generate coverage reports.

### Frontend CI stages

1. Configure approved Node.js version.
2. Install dependencies from lockfile.
3. Run ESLint.
4. Run formatting checks.
5. Run TypeScript checks.
6. Run frontend unit and component tests.
7. Build production frontend.
8. Execute applicable end-to-end tests.

Introduce CI checks as components are implemented.

Do not require nonexistent frontend or deployment components to pass premature CI checks.

Keep costly live-model evaluations separate from ordinary pull request CI unless explicitly approved.

## 10. Continuous delivery and deployment

The diagram below defines the production promotion policy. The owner-approved portfolio deployment uses the [manual demo procedure](#13-hosted-portfolio-architecture). Neither a successful branch build nor a hosted portfolio walkthrough authorizes production promotion.

```mermaid
flowchart TD
    Change["Complete and validate a logical change"] --> Commit["Create an authorized Conventional Commit"]
    Commit --> Push["Push to the authorized feature branch"]
    Push --> CI["Run GitHub Actions CI"]
    Push --> Review["Review pull request while CI runs"]
    CI -->|Required checks pass| Merge
    CI -->|Required check fails| Fix["Correct the change and rerun validation"]
    Fix --> Change
    Review --> Merge{"Review complete, checks passed and merge authorized?"}
    Merge -->|Approved| Build["Merge, then build and tag application artifacts"]
    Merge -->|Pending or denied| Await["Pause at the authorization gate"]
    Build --> Registry["Publish approved images and record immutable digests"]
    Registry --> Stage["Deploy candidate artifacts to approved staging"]
    Stage --> Migrate["Apply reviewed database migrations in one controlled operation"]
    Migrate -->|Success| Verify["Enable compatible candidate and run smoke and integration tests"]
    Migrate -->|Failure| Hold["Block promotion and follow recovery procedure"]
    Verify -->|Failure| Hold
    Verify -->|Pass| Approval{"Hosted release approved?"}
    Approval -->|Approved| Promote["Promote the same validated artifact digests"]
    Approval -->|Pending or denied| Await
    Promote --> HostedMigration["Apply the reviewed migration to hosted data when required"]
    HostedMigration -->|Success or no migration required| Traffic["Enable compatible application operations"]
    HostedMigration -->|Failure| Hold
    Traffic --> Monitor["Verify hosted smoke checks and monitor release health"]
```

Do not deploy unreviewed application changes to the public hosted environment.

Automatic staging deployment may be introduced after CI and deployment policies are approved.

Hosted deployment, artifact promotion and final recovery checks occur in Phase 5 from a validated core MVP. Optional integrations do not gate the release.

## 11. Container registry

Use an approved container registry.

GitHub Container Registry is a proposed option because it integrates with the repository workflow.

Requirements:

- Use unique artifact tags tied to Git commit identifiers.
- Record release version tags.
- Preserve previous working artifacts.
- Restrict image publishing permissions.
- Scan images where practical.
- Avoid relying exclusively on mutable latest tags.

Prefer immutable image digests for reliable deployment promotion.

## 12. Cloud hosting strategy

The demonstration runs in Singapore on [Render Free](https://render.com/docs/free) and [Neon Free](https://neon.com/docs/introduction/plans). Verify both accounts still qualify before applying. Render lists [0.1 CPU and 512 MB](https://render.com/docs/compute-plans), 750 free workspace hours monthly and idle spin-down after 15 minutes. Check bandwidth and build entitlements. Do not activate with billable overages possible. Neon lists 100 CU-hours and 1 GB storage per project with 5 GB public transfer and idle suspension after five minutes. Health probes can keep a database active. Monitor usage and suspend before exhaustion. Never use artificial keep-alive requests.

## 13. Hosted portfolio architecture

![Private image checks, manual source gate and isolated hosting target](diagrams/delivery.svg)

**[Live restricted demo](https://orchestrix-portfolio-6g4s.onrender.com)** · The [verification record](RELEASE_REVIEW.md#database-and-hosting) covers the initial rollout. Reuse the existing manual Blueprint and database. Never repeat initialization against the live demo.

The [candidate workflow](../.github/workflows/container.yml) scans the PR head, tests migrations, exercises the real approval on disposable data, restores a backup and produces checksums and a CycloneDX inventory. All critical and fixable high image findings block it. Review [residual advisories](RELEASE_REVIEW.md#residual-image-advisories) separately. A private manual run or the initial feature PR retains a compressed archive for one day. PR updates still build, smoke-test and scan. They upload a new archive only when the previous commit is available and image inputs changed. If the base is unavailable or the archive expires, check storage before dispatching a fresh private build.

Render builds from the same approved Git SHA. This is a source rebuild, without binary digest promotion. The checked archive is a reference for the one-day retention window. Keep a protected compatible copy or rebuild and reverify the previous revision before relying on it for rollback. Using GHCR would require a separate private pull credential and package access. No image is published to a registry.

1. Verify the approved remote `main` SHA, all mandatory checks and the candidate archive with SHA256SUMS. Verify owner approval for the isolated demonstration, repository-only Git access, no paid overages and the correct workspace. Stop on any mismatch.
2. Reuse the approved Neon Free project in Singapore (PostgreSQL 18). Only initialize an empty orchestrix_demo once. Local PostgreSQL 17 remains the disposable test target. Use the direct host and separate migration and runtime roles. Grant runtime only database connect, schema usage, required table DML and sequence usage. Retain database constraints and append-only triggers. Verify the actual privileges with the synthetic role matrix. Keep elevated credentials out of Render.
3. Inject the production settings described by the Blueprint into a private operator session. Set an explicit trusted HTTPS origin for the one-shot CLI. Use the pinned candidate image with the migration role for alembic upgrade head and alembic check. Require verify-full against the system CA bundle. Check psycopg's pgconn.ssl_in_use and the effective sslmode. [Neon terminates TLS at its proxy](https://neon.com/docs/connect/connect-securely), so pg_stat_ssl at the compute cannot confirm the client connection. Run the [seed](../ops/README.md#seed-and-review) once via the same image with the runtime role. Never send credentials through Git, chat, command arguments or logs.
4. Plan the existing Blueprint from `main` with auto-sync off. Keep the service branch on `main` and auto-deploy off. A manual sync can itself deploy the service. Check the revision and plan again before approval. Preserve the existing environment. Only during initial creation supply the direct database hostname, runtime username and password through secure platform prompts. Render generates a CSRF secret. The app validates RENDER_EXTERNAL_URL as its exact HTTPS origin. No admin login or live provider secrets belong in the service.
5. Monitor the specific deploy to a terminal state. Run python ops/smoke.py against its HTTPS origin. Verify cookie flags, CSRF denial, viewer isolation, graph, issue access, cited Q&A and manager-only review on isolated data. Verify a cold start. Publish the URL only after this succeeds.
6. On failure, stop promotion. Use [Render rollback](https://render.com/docs/rollbacks) to the last compatible verified build, confirm environment and schema compatibility, then repeat smoke and authorization checks. If no prior deployment exists, suspend access. A binary rollback does not undo database changes. Restore to a fresh database, compare records, and obtain explicit authorization before any cutover affecting newer data.

## 14. Database migration deployment

- Generate migrations using Alembic.
- Review migration scripts before release.
- Test migrations on empty and existing test databases.
- Verify schema compatibility with the application version.
- Back up applicable data before significant migrations.
- Apply deployment migrations through one controlled operation.
- Prevent multiple application instances from racing to apply migrations.
- Verify migration success before enabling incompatible application operations.

Prefer backward-compatible schema changes where practical.

Reverting application code does not automatically revert database changes.

Define migration rollback or forward-fix procedures before risky releases.

## 15. Health and readiness checks

GET /health and GET /ready are root operational routes. Business APIs use /api/v1.

### Liveness endpoint

GET /health

Purpose: Confirm that the application process is operational.

### Readiness endpoint

GET /ready

Purpose: Confirm that the application is ready to serve requests, including required database connectivity.

The readiness probe uses a fresh, non-pooled PostgreSQL connection and a single `SELECT 1`. It allows two seconds for the driver to connect and one second for PostgreSQL to execute a statement. The HTTP request waits at most three seconds for the entire database probe.

Requirements:

- Return appropriate HTTP status codes.
- Use bounded check execution times.
- Avoid exposing credentials or sensitive infrastructure details.
- Do not require live LLM availability for ordinary non-AI application readiness unless specifically justified.

Separate AI provider availability from basic application health so manual project functionality remains available during AI outages.

## 16. Monitoring and observability

Monitor:

### Application metrics

- Request count.
- Request latency.
- Error rates.
- Database connectivity.
- Approval transaction failures.
- Authorization failures.
- Background job failures when enabled.

### AI metrics

- Model usage.
- Token consumption.
- Generation latency.
- Retrieval latency.
- Model timeout frequency.
- Structured output validation failures.
- Insufficient-evidence outcomes.
- Cost per completed workflow.

### Infrastructure metrics

- CPU utilization.
- Memory utilization.
- Storage usage.
- Container restarts.
- Database resource utilization.

Start with structured logs and hosting-platform monitoring.

Introduce Prometheus, Grafana or OpenTelemetry when operational requirements justify them.

## 17. Alerting strategy

Proposed alerts:

- Application unavailable.
- Increased server error rate.
- Database connection failures.
- Unexpected container restart frequency.
- Elevated AI provider failures.
- AI budget consumption approaching limits.
- Significant approval or integrity failures.
- Backup failure.
- Storage exhaustion risk.

Establish alert thresholds using observed baselines.

Avoid unnecessary alerts that create operational noise.

## 18. Backup strategy

Protect:

- PostgreSQL project data.
- Document versions.
- Proposals.
- Approval decisions.
- Audit records.
- Necessary deployment configuration references.

Requirements:

- Establish scheduled backups for hosted data.
- Restrict backup access.
- Encrypt backups where supported.
- Record backup timestamps.
- Define retention requirements.
- Verify backup integrity.
- Periodically restore into an isolated environment.

A backup must not be considered reliable merely because a backup command succeeded.

Restore verification is required.

Recovery Point Objective and Recovery Time Objective remain open deployment decisions.

## 19. Rollback strategy

If a release introduces a critical failure:

1. Identify the affected release.
2. Restrict or disable unsafe operations.
3. Stop new writes if data integrity is uncertain.
4. Identify the last compatible working application artifact.
5. Verify database schema compatibility.
6. Roll back application components or apply a controlled forward fix.
7. Execute smoke tests.
8. Verify project and approval integrity.
9. Reconcile incomplete background jobs where applicable.
10. Record the incident and corrective action.

Database restoration must be explicitly authorized when it could overwrite newer data.

Never assume that deploying an older image automatically reverses committed project changes.

## 20. Operational resilience

- Preserve original project inputs during AI failures.
- Keep permitted manual project functionality available.
- Apply controlled retries to recoverable operations.
- Avoid duplicate execution of repeat-sensitive operations.
- Use bounded timeouts.
- Monitor external provider availability.
- Provide understandable service-unavailable responses.
- Maintain audit traceability during failures.

## 21. Deployment security

- Enforce HTTPS.
- Restrict infrastructure network access.
- Apply appropriate browser security headers.
- Run containers with minimum necessary privileges.
- Protect CI/CD credentials.
- Limit workflow permissions.
- Review dependencies and container images.
- Disable unnecessary debug features.
- Apply security updates.
- Protect logging and monitoring access.
- Use separate deployment environments.

Follow SECURITY.md for all applicable requirements.

## 22. Cost management

Track estimated and actual costs for:

- Application hosting.
- Database hosting.
- Storage.
- Backups.
- Network usage.
- LLM generation.
- Embedding generation.
- Optional worker and cache services.

Use the following general estimation:

Monthly cost = hosting + database + storage + network + AI usage + optional services.

Configure AI usage budgets when supported.

Begin with local development and a modest demonstration environment.

Do not subscribe to paid services or allocate billable infrastructure without approval.

Vendor pricing must be verified before selecting a deployment platform.

## 23. Release versioning

Maintain application release versions using an appropriate semantic versioning strategy.

Proposed stages:

- 0.1.0 — Initial backend foundation.
- 0.2.0 — Deterministic planning and approval engine.
- 0.3.0 — AI-assisted planning.
- 0.4.0 — Enhanced retrieval or integrations.
- 1.0.0 — Approved complete MVP release.

These version milestones are proposed planning labels.

Actual release versions must reflect implemented features and compatibility requirements.

Do not create release tags until the corresponding release has been validated and approved.

## 24. Deployment verification checklist

Before deployment:

- Confirm release scope.
- Verify mandatory CI checks.
- Review security-related changes.
- Verify dependency versions.
- Review database migrations.
- Verify secrets configuration.
- Confirm backup availability when required.
- Confirm rollback compatibility.
- Obtain deployment approval.

After deployment:

- Verify application health.
- Verify readiness.
- Verify authentication.
- Verify workspace isolation.
- Verify project and task operations.
- Verify dependency analysis.
- Verify proposal generation.
- Verify manager approval.
- Verify audit records.
- Check logs and monitoring.
- Record deployment outcome.

## 25. Portfolio demonstration

Deploy using synthetic demonstration data.

The demonstration should include:

- Workspace and project navigation.
- Task creation.
- Dependency graph.
- Initial AI-assisted planning.
- Authentication blocker analysis.
- Supporting evidence.
- Manager approval.
- Stale proposal handling.
- Viewer permission restrictions.
- Audit history.

Provide setup instructions, architecture documentation and a reproducible demonstration workflow.

Document actual deployment limitations.

## 26. Deployment acceptance criteria

- Application builds are reproducible.
- Required services are containerized appropriately.
- Automated quality checks pass.
- Hosted application communicates securely.
- Database access is restricted.
- Secrets remain outside Git and public artifacts.
- Deployment migrations are verified.
- Primary user workflows pass smoke tests.
- Backup and restoration procedures are tested.
- Rollback procedures are documented and validated.
- Monitoring provides useful operational signals.
- Deployment cost and limitations are documented.

## 27. Open deployment decisions

The following apply to a future production release. The isolated portfolio target is described above.

- Final cloud hosting provider.
- Container registry selection.
- Production frontend serving strategy.
- Managed PostgreSQL provider.
- Authentication secret-management mechanism.
- Monitoring tools.
- Hosting and AI budget.
- Backup retention policy.
- Recovery Point Objective.
- Recovery Time Objective.
- Automatic versus manually approved deployment strategy.

Finalize these decisions before provisioning real infrastructure.

---

## Controlled beta rehearsal

Keep the manual portfolio service on its existing URL, database, viewer credentials and restricted settings. Never reseed it. Use this procedure only on an isolated rehearsal target. Follow the [single-service plan](#single-service-consolidation) for hosted preparation. Confirm available free resources and hard cost limits before provisioning. The existing Blueprint is for the portfolio only.

1. Pin a reviewed image digest and migration SHA. Use a distinct database, runtime role, secret set and hostname. Test from an isolated restore. Apply Alembic through `20270101_0014` once with the migration role. Confirm revision, table grants and application counts. Do not infer verification for old identities.
2. Set `ORCHESTRIX_ENVIRONMENT=production`, `ORCHESTRIX_PORTFOLIO_DEMO=false` and `ORCHESTRIX_SAAS_ENABLED=true`. Set the single HTTPS origin in `ORCHESTRIX_AUTH_TRUSTED_ORIGINS` as a JSON array. Require `ORCHESTRIX_DATABASE_SSLMODE=verify-full`, a trusted CA, secure cookies, non-debug logging, a fresh random CSRF secret of at least 32 characters and a private metrics token. Keep database passwords and signing material in the host secret store. Test rejected origins and cookie flags. Disable external tracing and leave the mock planner and keyword retrieval in place.
3. Leave both registration and recovery flags false. To rehearse mail after approval, verify [the Resend sending domain](https://resend.com/docs/dashboard/domains/introduction) and configure a domain-restricted sending-only key and sender as `ORCHESTRIX_AUTH_MAIL_KEY` and `ORCHESTRIX_AUTH_MAIL_FROM` in the secure runtime interface. Verify that billable overages are impossible. Test one owner-controlled inbox, bounce handling and reset invalidation. Registration requires recovery. Never use the Playwright mailbox in production. No flag may open public registration before owner acceptance.
4. Use a single worker. Budget four pooled database connections, one overflow and one independent readiness probe per worker. Leave additional headroom for migrations and maintenance. Confirm actual Neon limits and overlapping instances before a rollout. Defaults allow four requests in flight, two seconds waiting, 180 API requests per source per minute, and 262,144 bytes per request. Keep separate auth throttles. Behind a shared proxy validate effective source bucketing. Do not trust arbitrary forwarded headers.
5. Initial ceilings are 10 active accounts, three open workspaces per creator, ten members and ten projects per workspace, 200 tasks and 2,000,000 content bytes across evidence versions per project. Daily workflow reservations are limited to 30 per person and 100 per workspace. These are guardrails for a small cohort. Review them against [measured behavior](RELEASE_REVIEW.md#phase-6-owner-review) before admitting more people.
6. Check `/health` and `/ready`, login, recovery, an invited viewer, a blocked write and manager approval on disposable projects. Watch 429, 503, other 5xx, probe failures, pool waits and memory. Use the correlation ID to investigate failures. Never attach raw request bodies or keys to incident notes. Keep automatic deployment off.

### Provider gates recorded on 1 January 2027

The main merge is **not deployed**. The portfolio service still runs `dbaeec0` with automatic deployment off and manual Blueprint sync. Leave its secrets, database and hostname alone. A second service needs a separately isolated database, runtime role and verified budget. Do not apply the demo Blueprint to a beta database.

- [Render Free](https://render.com/docs/free) shares 750 monthly instance hours per workspace. Verify remaining hours, outbound transfer, build minutes and billing controls in the workspace before creating a second service. Check both workloads together. [HTTP readiness](https://render.com/docs/health-checks) needs a successful response within five seconds. Observe one natural idle cycle, first navigation, readiness and application logs together. Do not use keep-alives.
- [Neon Free](https://neon.com/pricing) lists 100 CU-hours per project and a history window up to six hours or 1 GB of changes. Inspect actual project usage and configured history before relying on either. Confirm an encrypted independent backup, restore it into a new isolated target and verify application permissions. [Render rollback](https://render.com/docs/rollbacks) uses an earlier build artifact. It cannot recover database state. Rehearse both application rollback and database recovery before any cutover.
- **Mail and registration on hold by owner decision.** [Resend](https://resend.com/docs/dashboard/domains/introduction) requires a controlled domain for delivery to other recipients. When authorized, add the provider-issued DKIM TXT and return-path SPF TXT and MX records for a dedicated sending subdomain. Verify the status and use [sending-only access](https://resend.com/docs/api-reference/api-keys/create-api-key) scoped to that domain. Keep the secret in the isolated service's environment. The [published Free limits](https://resend.com/docs/knowledge-base/account-quotas-and-limits) are 100 transactional messages per day and 3,000 per month including received mail. Confirm the actual account is Free, check remaining allowance, keep paid overages disabled and stop on any unexpected billing prompt. No domain, sender, production key or actual delivery has been confirmed.
- After explicit approval, test registration and reset with a controlled address in an access-restricted environment. Verify the single-use code, expiry, stale-session denial and actual receipt. Keep public registration closed throughout. Production email integration cannot be accepted with a synthetic mailbox.

### Single-service consolidation

**2 January 2027 · preparation only.** The existing Orchestrix project has one environment. The ungrouped Singapore Free web service still runs `dbaeec0` with auto-deploy off. The paused portfolio Blueprint lists this service as its resource, reads `render.yaml` from main and has auto-sync off. The file declares one Docker web service, no database or linked environment group, and operator-managed secrets. The resource name in the file differs from the suffixed live name. Keep one web service, one origin and the existing Neon Free project. Do not create a second server or reuse demo identities for SaaS.

**Project move.** Before using [Move](https://render.com/docs/projects) on the existing service, verify the target environment's name, permissions, networking and scoped environment groups in the dashboard. Record the current service ID, deployed revision, URL, region, plan, health path, environment key names and secret-file references privately. Confirm the Blueprint resource ID matches. Keep sync paused. Select the existing Orchestrix environment only if the preview preserves the same resource and configuration. Stop on creation, replacement, redeploy or changed access. After an approved move, compare the recorded settings, live revision and cookie behavior, check readiness and sign-in, then review Blueprint drift before any sync. If grouping is wrong, return the same resource to Ungrouped after checking environment dependencies. Never recreate it from the YAML to change its group.

**URL.** The preferred names `orchestrix-app`, `orchestrix-beta` and `getorchestrix` under `onrender.com` all returned HTTP 404 with no server. This does not establish assignability. The [web service](https://render.com/docs/web-services) has an assigned hostname. No safe in-place alias was verified. Keep the existing link unless Render confirms an assignment that preserves it. Never delete or rename a live service to test availability. A changed origin requires an explicit CSRF, session and OAuth review.

**Cost.** Render publishes [750 Free instance hours](https://render.com/docs/free) per workspace per calendar month. The current Hobby reference allowances are [500 Starter pipeline minutes](https://render.com/docs/build-pipeline) and [5 GB outbound](https://render.com/docs/outbound-bandwidth). One continuously running instance could use 744 hours in January. Confirm actual plan, combined metered usage and hard billing stops before any build or deployment. The owner previously confirmed headroom and zero overages. The connector does not expose the counters. The owner requires a current workspace usage check before deployment. Neon reported 42,196,992 logical bytes on the primary branch against a 1,073,741,824-byte limit, 706 compute seconds in the current period and six hours of configured history. These figures cannot size a user cohort.

#### Registry and rollback

For 1–31 January 2027 the owner verified no recorded Packages usage, zero Packages spending and a zero monthly Packages budget. Paid usage was blocked for Packages, Actions, Codespaces and additional AI credits. The owner kept publication on hold. No billing settings changed.

[GitHub currently exempts GHCR image storage and bandwidth from charges](https://docs.github.com/en/billing/concepts/product-billing/github-packages). Recheck terms, actual account budgets and package access before publication. No registry access was granted in this review. Prefer a private package. A public repository does not authorize public image distribution. Confirm third-party redistribution rights and notices, package inheritance and who can pull before uploading any layer.

- Preserve the exact scanned OCI archive outside Git. Record the [verified manifest](RELEASE_REVIEW.md#container-and-host-recheck). If a workflow rebuilds it, start a fresh scan on that output. Use an owner-gated manual action with `contents: read` and `packages: write` limited to the publish job. Avoid a persistent write token. Verify private visibility before exposure, inspect provenance and compare the remote platform manifest, config and ordered layers with the scan record. Stop on any discrepancy.
- Give Render [pull-only registry access](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) using a restricted identity with only the necessary package access and an expiring credential in the provider interface. Never give the running application a registry credential. Reference `ghcr.io/sujayv26/orchestrix@sha256:<verified-manifest>` only after checking registry output. Keep the previous compatible artifact available and rehearse database recovery separately.
- [Saving a new Render source triggers deployment](https://render.com/changelog/change-your-services-backing-repo-or-image-in-the-render-dashboard). Do not save a change as a probe. Confirm in-place source compatibility, resolve Blueprint drift and preserve manual deploys. If the existing service cannot safely switch, retain Git-backed hosting. A source rebuild is a different artifact.
- SaaS settings reject the demo database. Use an empty, separately permissioned logical database in the existing Free project after validating total storage, role isolation and headroom. A single service cannot simultaneously run the two mutually exclusive modes. Preserve the recruiter demo until a reversible transition is accepted. No hosted testing against its data.

#### Private OneDrive backup proposal

The owner confirmed the personal Free account and sufficient available space for the proposed initial backup set. No upload or restore from OneDrive has occurred. Obtain approval for separate key custody and the retention and deletion policy before writing the first backup.

Only use a dedicated, unshared folder in the confirmed owner's personal OneDrive, outside the project and any Git tree. Verify MFA, sharing inheritance, free space, sync health and a recovery contact. Never place the decryption key, plaintext dump, password or connection string in a synchronized directory. The local Desktop itself is synchronized.

1. Use a dedicated backup identity and verified TLS. Pipe a custom PostgreSQL dump directly to an authenticated, public-key file encryption tool such as age. Pin the recipient fingerprint. Keep the private key offline in separate owner custody with an independently secured recovery copy. No private key is needed on the backup writer.
2. Write only encrypted files with unique UTC names. Check pipeline exit codes, ciphertext checksum and successful upload before counting a backup. Retain one successful daily copy for 30 days. Reserve room for an additional copy and growth. The 24,084-byte synthetic rehearsal archive is not a production sizing estimate.
3. Restore a freshly downloaded copy to a disposable target with a separately recovered key. Verify grants, revision, counts, closures and application behavior. Repeat monthly and after migration changes. Record missed runs. A laptop schedule depends on power and connectivity.
4. Expire only confirmed archives older than the agreed window, preserving the last known recoverable copy on failures. [OneDrive Personal's recycle bin](https://support.microsoft.com/en-gb/sharepoint/sync/work-with-synced-files-in-file-explorer) can retain deleted files for up to 30 additional days. A rolling 30-day set does not guarantee destruction by day 30. Approve this distinction, restore access and an erasure procedure before use. Synced storage is vulnerable to propagated deletion.

### Isolated deployment gates

**Owner hold on 2 January 2027.** Do not publish an image, provision a replacement or deploy until the owner releases the hold. [Neon access and local restore](RELEASE_REVIEW.md#neon-rehearsal-on-2-january-2027) are verified. The named CLI OAuth profile works. Select the authorized profile for the current process only and check the organization, project, branch and database before each operation. Never paste a connection string into a ticket or place it in a command argument.

1. **Backup custody.** The owner confirmed OneDrive capacity. Confirm the private folder, independent key custodian and expiry rules before use. Use the [restore procedure](#restore-and-rollback-rehearsal) with a dedicated backup identity. Verify retrieval and decryption independently. Reconcile closures, grants and writes since the backup. The temporary rehearsal archive no longer exists.
2. **Image delivery.** Obtain approval for a private image destination and verify free storage, transfer and access controls before publishing. The Render connector currently builds from Git. To use the exact scanned artifact, [deploy by immutable registry digest](https://render.com/docs/deploying-an-image) in the dashboard with read-only pull access. Verify the registry manifest against the scanned image configuration and layers. The local scan's configuration ID is `sha256:9644b4351f90c1d2fd158ce94b12cde7b29d84878a966dd7009b18bc3b13bcb6`. Do not use this configuration ID as a registry manifest digest. Refresh the scan before rollout and apply the [release criteria](RELEASE_REVIEW.md#engineering-acceptance-on-1-january-2027).
3. **Cost and isolation.** Deployment stays on hold until the owner confirms the current Render workspace's used and included instance hours, pipeline minutes, outbound bandwidth and overage safeguards. Two continuously running services would exceed the shared 750-hour pool in January. Preserve the recruiter service's headroom. Do not create another service to test a name. Use a clean database, separate roles and fresh secrets.
4. **Controlled verification.** Keep registration, recovery and auto-deploy off. Establish a compatible fallback for the approved target and test both artifact rollback and isolated database recovery before accepting traffic. Use only approved, separately verified test identities outside the adoption cohort. Start with two readers and a bounded write on disposable projects. Record failures, latency, resource peaks, pool waits and one natural cold start. Verify access revocation, tenant boundaries, analytics exclusions, secure cookies, origin checks and keyboard and screen-reader use. Stop on errors or budget pressure. Never direct this workload at the portfolio.

If the owner later controls `getorchestrix.dev`, a dedicated sending subdomain such as `mail.getorchestrix.dev` can use Resend. Enter the exact DNS names and values supplied by Resend and wait for verification. Store a sending-only key restricted to that domain and a matching From address only in the approved service's secret settings. Keep both mail variables unset until then. An app hostname on Render does not grant DNS control of `onrender.com`. Registration remains a separate owner decision even after controlled delivery passes.

**Database network boundary.** Both supplied CIDRs fall within Render-registered space. Confirm the full set under Connect → Outbound on the actual target. [Render outbound ranges](https://render.com/docs/outbound-ip-addresses) are shared by region and cannot identify this application. [Neon IP Allow](https://neon.com/docs/introduction/ip-allow) requires Scale and is unavailable on the current Free plan. Retain full TLS verification, unique credentials and least-privilege grants. If an IP restriction becomes mandatory, keep deployment paused for a budget decision.

### Restore and rollback rehearsal

Before schema changes take an encrypted, access-controlled backup using a dedicated role and `pg_dump -Fc`. Record revision, UTC time, row counts and checksum outside the application disk. Test `pg_restore --exit-on-error` into a fresh isolated database without external delivery, compare counts and constraints, and verify authorization with a test client. Record the age of recoverable data and elapsed recovery time. Never restore over a live database during a rehearsal.

On failure close admission, pause writes and preserve diagnostics. Manually roll the isolated service back to the known-good digest only if the schema is compatible. Otherwise validate an isolated pre-upgrade restore and reconcile intervening writes before requesting an approved cutover. Never downgrade a populated database in place. Revoke temporary access and check that closure requests have been reapplied after a restore. Storage location, encryption key custody, retention, recovery objectives, scheduled restore tests and hosted rollback remain owner gates.
