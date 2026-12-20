# Orchestrix AI — Deployment and DevOps Strategy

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

Use Docker Compose where appropriate to coordinate local services:

- FastAPI backend.
- React frontend development server.
- PostgreSQL database.
- Optional Redis.
- Optional Celery worker.
- External LLM and embedding providers when configured.

Begin with the minimum services required by the current development phase.

Milestone 1.3 uses the root `compose.yaml` to run PostgreSQL 17. The development service binds `127.0.0.1:15432` and stores its data in a named volume. The test profile runs a separate instance on `127.0.0.1:15433` with in-memory storage. Set distinct passwords in the ignored `backend/.env` file. The backend and developer tools run in the local uv environment.

Do not introduce background workers before they are justified.

```mermaid
flowchart LR
    Browser["Developer browser"]
    subgraph Local["Local development services"]
        Frontend["React development server"]
        API["FastAPI backend"]
        DB[("Local PostgreSQL")]
        Redis["Optional Redis broker"]
        Worker["Optional Celery worker"]
    end
    subgraph Providers["External providers"]
        LLM["LLM provider"]
        Embeddings["Embedding provider"]
    end
    Browser --> Frontend
    Frontend -->|Development API proxy| API
    API -->|Local database connection| DB
    API -.->|When configured| LLM
    API -.->|When semantic retrieval is enabled| Embeddings
    API -.->|Enqueue jobs when enabled| Redis
    Worker -.->|Consume jobs| Redis
    Worker -.->|Scoped job data access| DB
```

## 5. Containerization strategy

### Backend container

- Use an approved Python 3.11 base image.
- Install pinned dependencies.
- Copy application code and migrations.
- Run the application as a non-root user where practical.
- Configure the ASGI server.
- Expose the required application port.
- Provide health and readiness checks.

### Frontend container

- Use an approved Node.js version for frontend builds.
- Install dependencies using the committed lockfile.
- Build optimized React assets.
- Serve production assets using an appropriate lightweight HTTP server or approved hosting platform.
- Avoid embedding sensitive credentials in frontend bundles.

### Database container

- Use an approved PostgreSQL image.
- Configure persistent storage.
- Enable pgvector when required.
- Restrict database network access.
- Protect database credentials.

For hosted deployment, evaluate managed PostgreSQL rather than unnecessarily operating the database inside the application deployment.

## 6. Proposed infrastructure files

Create these only during the approved development phase:

```
Orchestrix.build/
├── backend/
│   ├── Dockerfile
│   └── .dockerignore
├── frontend/
│   ├── Dockerfile
│   └── .dockerignore
├── infra/
├── scripts/
├── docker-compose.yml
├── .env.example
├── .gitignore
└── .github/
    └── workflows/
        ├── ci.yml
        └── deploy.yml
```

Infrastructure files should be introduced incrementally alongside the components they support.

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

The final hosting provider remains an open decision.

Evaluate container-capable platforms and managed database services based on:

- Cost.
- PostgreSQL and pgvector support.
- HTTPS availability.
- Private database networking.
- Secret management.
- Deployment simplicity.
- Monitoring capabilities.
- Backup and restoration support.
- Resource limits.
- Geographic and data-handling requirements.

Possible candidates include Render, Railway and established cloud-provider container services.

Do not assume a provider offers a specific pricing tier or feature without verifying it before deployment.

## 13. Proposed hosted architecture

```mermaid
flowchart LR
    Browser["User browser"] -->|HTTPS| Entry["HTTPS entry point"]
    Entry -->|Static assets| Frontend["Built React frontend"]
    Entry -->|API requests| API["FastAPI application"]
    subgraph Private["Private services"]
        DB[("Private PostgreSQL")]
        Redis["Optional Redis"]
        Worker["Optional background worker"]
    end
    subgraph External["External services"]
        LLM["LLM provider"]
        Embeddings["Embedding provider"]
        GitHub["Authorized GitHub integration, enhanced release"]
    end
    Monitoring["Application logging and monitoring"]
    API -->|Private database connection| DB
    API -->|HTTPS with permitted context| LLM
    API -.->|HTTPS when semantic retrieval is enabled| Embeddings
    API -.->|Authorized read-only HTTPS requests| GitHub
    API -.->|Private job queue| Redis
    Worker -.->|Consume jobs| Redis
    Worker -.->|Scoped job data access| DB
    API -->|Structured logs and metrics| Monitoring
    Worker -.->|Structured logs and metrics| Monitoring
    Monitoring -->|Health and readiness probes| Entry
```

Do not publicly expose the database or internal worker services unnecessarily.

Configure secure communication between components.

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
