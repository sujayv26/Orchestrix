# Orchestrix — Security Architecture

## 1. Security objectives

[Phase 4.4 workflow isolation](AGENT_ORCHESTRATION.md#checkpoints-isolation-and-recovery) binds retries to the original actor and project. Current access is required for every invocation and source inspection. Project-visible original documents do not grant control over another actor's workflow. Allowlisted request-local telemetry carries no source text, task names, credentials or prompts. Never enable external tracing for these runs.

- Protect confidential project information.
- Prevent unauthorized access.
- Maintain strict workspace isolation.
- Protect user identities and credentials.
- Prevent unauthorized project modifications.
- Maintain AI workflow integrity.
- Preserve traceability and accountability.
- Ensure secure application deployment.

## 2. Security principles

- Least privilege.
- Deny by default.
- Defense in depth.
- Secure defaults.
- Separation of responsibilities.
- Explicit authorization.
- Backend-enforced security.
- Human approval for AI-proposed changes.
- Data minimization.
- Secure failure handling.

## 3. Authentication

Authentication establishes the identity of a user.

Requirements:

- Use local email and password credentials and server-managed, revocable opaque sessions.
- Use established authentication libraries.
- Never store plaintext passwords.
- Hash local passwords with Argon2id using an established library.
- Protect authentication endpoints through rate limiting.
- Support appropriate session expiration and revocation.
- Invalidate applicable authenticated sessions on logout.
- Verify credential integrity and expiration.
- Avoid account enumeration through authentication errors.
- Store authentication credentials securely.

Set `HttpOnly`, `Secure` and an appropriate `SameSite` policy on deployed session cookies. Protect state-changing requests against CSRF. Authorize each protected request against the user's current workspace membership and separate administrator grant.

Passwords use Argon2id with 19 MiB memory, two iterations and parallelism one. Registration accepts 15 to 128 characters and preserves whitespace and Unicode in passwords. Login verifies a dummy hash for absent or ineligible accounts. Successful verification upgrades an older hash when its settings differ. A missing hash disables local sign-in for synthetic identities. Hosted registration remains disabled pending security acceptance. [OWASP Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) · [OWASP Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)

Sessions store a SHA-256 digest of a randomly generated 256-bit token. Activity extends the default 30-minute idle deadline up to the fixed 8-hour lifetime. A successful login rotates the browser token. Logout and detection of inactive users revoke the active session. Secure cookies use the `__Host-` prefix, `HttpOnly`, `SameSite=Strict`, path `/` and an absolute Max-Age. Local loopback HTTP needs an explicit configuration exception. [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)

The signed double-submit CSRF token expires in 30 minutes. It is bound to the session when one exists. Before login its signed cookie and matching header protect the authentication request. Validate the exact origin and signature on every versioned write. Use a stable, high-entropy signing secret in HTTPS environments. CORS grants credentials only to the configured origins. [OWASP CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)

Authentication uses in-process source, account and aggregate limits. Defaults are 10 login attempts and five registration attempts per source or account per minute, with a combined 120 attempts per instance. Configure trusted proxies explicitly because source limits use the ASGI client address. A distributed limiter and breached-password screening remain future deployment controls.

Settings use the `ORCHESTRIX_AUTH_` prefix. Configure `TRUSTED_ORIGINS` as a JSON array of exact origins and `CSRF_SECRET` through the environment or secret manager. Configure `IDLE_SECONDS` and `ABSOLUTE_SECONDS` for session policy, and `RATE_WINDOW_SECONDS`, `LOGIN_LIMIT`, `REGISTRATION_LIMIT` and `GLOBAL_LIMIT` for throttling. Keep `ALLOW_INSECURE_LOCAL_COOKIES` disabled outside a loopback-only development or testing session.

### Email proof and recovery

A new address must consume a random 256-bit code before a password or account is stored. Codes travel in the email body and the CSRF-protected POST body. Never put them in URLs, browser storage, logs or screenshots. PostgreSQL deletes a matching, unexpired digest atomically with the account change. Issuance and completion each use their own registration-limit bucket and share the aggregate limit. Login stays separate. Duplicate registration cannot replace a password or claim an existing identity. Recovery requires the same active, verified local user at issuance and consumption. It rotates the password and revokes every active session. Sign in again explicitly. See the [OWASP recovery guidance](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

Production registration requires the separately gated SaaS configuration. The portfolio also rejects recovery and email credentials. Both features default off and require delivery configuration. Delivery uses the [Resend HTTPS endpoint](https://resend.com/docs/api-reference/emails/send-email) with a timeout. A 204 acknowledges the request only. Background delivery can fail or be interrupted. Review delivery reliability, per-instance limits, proxy trust, abuse controls and account lifecycle before any public opening. The owner must authorize a real delivery test.

### Google sign-in

Use the backend code exchange with S256 PKCE and only `openid email profile`. The profile name initializes the display name. A signed HttpOnly SameSite=Lax cookie identifies one browser attempt for ten minutes. The server consumes the attempt once and keeps the nonce, verifier and prior session digest out of URLs. The normal session remains Strict. Keep access logs, referrers and traces free of codes, tokens, secrets and callback queries.

[Google Auth](https://google-auth.readthedocs.io/en/latest/reference/google.oauth2.id_token.html) verifies the token with Google's current certificates. Require the issuer, exact single audience, matching authorized party when present, valid timestamps, nonce, stable subject and verified email. Only Gmail or a matching signed Workspace domain establishes mailbox ownership directly. Other addresses need a separate one-use code bound to that browser and attempt. Fail closed without delivery. Never link on email, reassign a changed address or infer workspace membership from identity.

Google-only recovery goes through Google. Orchestrix cannot set a password for these users. Closure requires another authorization with `max_age=0` and a signed fresh `auth_time` for the same subject and address. A single-use confirmation lasts three minutes and binds to the initiating session and exact account or workspace. The callback cannot delete data. A separate CSRF-protected request checks permissions and the last administrator rule. Account closure clears provider identifiers and revokes every session.

Pending attempts and proofs are bounded and process-local. Restarting the single worker invalidates them. Require a shared atomic store before adding workers. Throttling retains source and global limits and adds a verified subject limit. Review trusted proxy handling before public use.


## 4. Authorization and RBAC

Use the action matrix in [PRD §3](PRD.md#3-user-roles) as the permission contract and apply backend deny-by-default checks.

- Managers create, update and archive projects and are the only role that may approve, reject or request proposal changes or read project audit history in the MVP.
- Managers and contributors may manage authorized tasks and dependencies, report blockers and create and submit proposals. Viewers have read-only access to permitted resources.
- Workspace administration is a separate grant on an active manager membership. Only active administrators can change workspace settings, manage memberships, or delegate and revoke the grant. Workspace creation atomically grants the creator an active manager membership and the grant.
- Serialize membership and grant changes per workspace and reject any transition that would leave it without an active administrator. This includes membership revocation, manager demotion, user deactivation and grant revocation.
- Task assignees must be active manager or contributor members of the owning workspace. On removal or demotion to viewer, clear affected assignments on non-archived tasks atomically, retaining historical references. Increment each affected project plan version once for the reassignment batch and audit the changes.
- Reauthorize sensitive actions inside the shared write boundary. Invalidate authorization results on membership or permission changes, including cached responses, idempotent retries and queued work. A former member loses workspace access. A demoted member retains only newly permitted access. Frontend cache state never grants access.

Workspace administration acquires the workspace row lock before checking the current actor and target. A waiting write observes any committed revocation. Assignee cleanup serializes with workspace administration, locks affected projects by UUID, and records its changes atomically. Historical assignments on archived tasks retain their membership references. Membership in a second workspace continues to grant access there.

Restricted operational logs record authorization failures, session actions and administrative events with correlation IDs. Workspace administration and manual plan changes persist history in `workspace_audit_events`. The manager-only project audit endpoint filters on the authorized workspace and project and projects a fixed set of change fields. Account lifecycle endpoints belong to a later milestone. Any future user-deactivation service must guard the final active administrator across every affected workspace.

Project and task lookups derive workspace scope from the persisted project and check active membership before exposing data. Task IDs are matched within that project. Version errors disclose the current project version only after authorization. The shared workspace-first lock order also makes assignment validation and membership revocation observe one committed order. [OWASP authorization guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) · [PostgreSQL explicit locking](https://www.postgresql.org/docs/17/explicit-locking.html)

Dependency reads require active workspace membership. Managers, workspace administrators and contributors may create and remove edges on editable plans using the existing browser CSRF check. Each write rechecks membership under the workspace lock, then takes the project lock. Task references outside the authorized plan receive the same validation error as unavailable tasks. Dependency identifiers are matched within the requested project before removal. Dependency changes and their manager-visible audit events commit together.

Impact analysis rechecks membership, project access and the active starting task in the same database snapshot used for its paths and project version. The response includes only active tasks in that authorized project. It applies graph and path output bounds before returning the analysis.

## 5. Workspace isolation

Orchestrix uses a multi-tenant architecture.

Each workspace represents an independent security boundary.

Requirements:

- Associate every project with its owning workspace.
- Verify workspace membership before accessing project resources.
- Resolve resource ownership from trusted database records.
- Scope database queries to authorized workspaces.
- Prevent cross-workspace project and task access.
- Prevent cross-workspace document retrieval.
- Prevent unauthorized search results.
- Prevent sensitive metadata leakage.
- Prevent cached data from bypassing current permissions.

Never trust a workspace identifier supplied by the frontend without authorization checks.

Users may have different roles in different workspaces.

## 6. Resource-level authorization

Verify authorization for every resource operation involving:

- Workspaces.
- Projects.
- Tasks.
- Dependencies.
- Documents.
- Historical document versions.
- Proposals.
- Approval decisions.
- Audit records.
- Reports.
- External integrations.

Knowing or guessing a resource UUID must never grant access.

Use consistent not-found or forbidden responses to avoid revealing protected resource existence across workspace boundaries.

## 7. API security

- Authenticate protected endpoints.
- Apply role-based and resource-level authorization.
- Validate request schemas using Pydantic.
- Validate identifiers and input ranges.
- Restrict accepted content types.
- Apply request payload size limits.
- Rate-limit sensitive and expensive endpoints.
- Configure restrictive CORS policies.
- Apply CSRF protection when required.
- Avoid detailed internal error disclosure.
- Use HTTPS in deployed environments.
- Revalidate authorization before sensitive mutations.

Use the authenticated actor identity rather than trusting actor identifiers provided in request bodies.

## 8. Database security

- Use PostgreSQL credentials with minimum necessary privileges.
- Use parameterized SQL and SQLAlchemy.
- Avoid unsafe dynamic SQL construction.
- Apply foreign key and uniqueness constraints.
- Prevent cross-project dependency references.
- Enforce transaction integrity.
- Protect database connections.
- Restrict production database network exposure.
- Use separate development, test and deployment databases.
- Restrict administrative database credentials.
- Protect database backups.

Evaluate PostgreSQL row-level security as an additional defense layer.

Application-level authorization remains mandatory regardless of row-level security adoption.

## 9. AI security

Milestone 3.1 keeps the model provider outside the web request, proposal, and database write paths. The smoke schema carries only a status field. The optional adapter sends an empty tool list, and the smoke command uses synthetic data. Any future caller must authorize project context before sending it and pass model-derived proposals through the existing deterministic review and approval services. Provider failures leave manual API startup and operations available.

OpenAI access requires explicit configuration, an explicit live invocation, and prior owner approval of the provider, model and budget. The adapter uses the official HTTPS endpoint with ambient proxies, redirects, and SDK retries disabled. Input preflight and generation both send the authorized input to the provider once the live gate is open. `store=false` requests stateless generation. Provider-side abuse monitoring and retention are governed by the applicable project controls. [OpenAI data controls](https://developers.openai.com/api/docs/guides/your-data)

Structured model logs include the configured provider and model, correlation ID, attempt, duration, outcome, optional token usage and a normalized error code. SDK and transport diagnostic logging is suppressed for the configured live client. Keys, prompt text, project context, raw responses and provider error bodies stay outside application logs. Call and token limits apply to one in-memory session. They do not replace account-level limits or administrator controls.

Milestone 3.2 planning uses the offline mock on authenticated, CSRF-protected REST routes. The planner sends a bounded, project-scoped graph and selected evidence IDs through the typed provider interface. The browser and API expose saved input only after project authorization. The second transaction rechecks active membership, current project version and evidence permissions before persisting any draft. Idempotency outcomes are replayed only after current access is checked.

User text, project descriptions and generated output are untrusted. The planner validates selected references, grounds proposed changes in the original brief and delegates graph and proposal invariants to the deterministic validator. No provider tools are available. Approval authority, application, version updates and audit belong to the existing manager-only approval service. Per-session call and token limits do not enforce a global application spending limit.

The AI subsystem must not possess unrestricted authority over project operations.

Requirements:

- AI outputs must follow structured schemas.
- Validate every generated task and source reference.
- Restrict tools to explicit permitted operations.
- Bind AI tools to authenticated project context.
- Prevent unauthorized information retrieval.
- Prevent AI-generated role or permission changes.
- Prevent autonomous project modifications.
- Reject unsupported or fabricated references.
- Require human approval for AI-proposed mutations.

Never provide the model with unrestricted database credentials, shell execution or privileged approval tools.

## 10. Prompt injection protection

Documents, GitHub issues and user notes may contain instructions attempting to manipulate the AI.

Security controls:

- Treat retrieved content as untrusted data.
- Separate system instructions from document content.
- Restrict tools to an explicit allowlist.
- Validate tool arguments on the server.
- Enforce authorization independently of model behavior.
- Limit tool execution and context size.
- Detect and test common malicious instruction patterns.
- Prevent retrieved instructions from expanding privileges.

Prompt filtering alone is insufficient. Backend authorization and capability restrictions remain the primary security controls.

The Milestone 3.5 evaluator sends synthetic untrusted instructions through the existing planning path and exercises independent application guardrails for forged references, cross-workspace access, contributor approval, membership revocation, stale versions and duplicate application. The report records these boundary failures separately from ordinary quality misses. An authorized citation can still be irrelevant to a claim. The grounding metric reports those cases even when the permission check passes. Unauthorized mutation or disclosure blocks acceptance. [Offline safety results](TESTING_STRATEGY.md#milestone-35-offline-evaluation)

## 11. RAG security

- Apply workspace and document access filters during retrieval.
- Exclude unauthorized chunks before model context construction.
- Validate source document ownership.
- Validate historical source version access.
- Prevent cross-workspace semantic search leakage.
- Verify returned citation identifiers.
- Prevent restricted information from appearing in generated answers.
- Protect cached retrieval results.
- Recheck permissions when memberships change.

Any unauthorized retrieval or disclosure constitutes a mandatory release-blocking failure.

MVP documents inherit project visibility. Recheck current evidence access during retrieval, review, approval and retries. Block approval when required evidence is unavailable or restricted. If a source change materially affects the recommendation, require a linked successor and fresh review. Never return restricted excerpts from a cached or applied outcome.

## 12. Proposal and approval security

The proposal API uses the existing session and CSRF protections. Managers can manage project proposals. Contributors may edit and submit their own and read proposals that have entered review. Workspace membership and scoped project access are checked before revealing proposal details, evidence or replay results. Source versions inherit project access, and archived sources are withheld from detail and diff responses. The project lock serializes proposal validation and submission with official changes and membership revocation. Separate lifecycle audit entries record the unchanged plan version.

Only an active manager membership or its workspace-admin grant can perform a review decision. The service resolves the workspace from the proposal's project and rechecks live membership under the workspace lock. The project and proposal are locked before version, evidence or receipt checks. Approval accepts the reviewed version and an optional empty object. Decision actor, project, operations and evidence come from authenticated or persisted state.

The replay path rechecks live manager authorization and current access to the original required evidence before returning the stored application outcome. Material source changes before application require a linked review. Missing, archived or unverified pinned evidence yields conflict codes without source contents. Only project managers can see review audit history.

AI-generated proposals must not directly modify approved project information.

Approval requirements:

1. Authenticate the reviewer.
2. Verify current workspace membership.
3. Verify manager approval authority.
4. Verify proposal ownership.
5. Verify proposal state.
6. Verify project version.
7. Validate proposed operations.
8. Apply changes within a database transaction.
9. Save the approval decision.
10. Record the applied audit event.

Reject unauthorized, invalid, stale or already-conflicting approval requests. Use the business API header X-Expected-Project-Version for versioned writes. Reauthorize an identical retry and check current evidence access before returning a previously applied result. Authorized manual writes share the project transaction boundary and never use model authority.

Identical authorized retries must return the previous outcome without applying duplicate changes.

All project modification paths must coordinate through the same concurrency boundary.

## 13. Input validation

Validate:

- User-provided text.
- UUID identifiers.
- Dates and timestamps.
- Numeric ranges.
- Task duration estimates.
- Status values.
- Role values.
- File sizes and formats.
- Dependency relationships.
- JSON proposal schemas.
- AI-generated references.

Use allowlists for supported enum values and proposal operation types.

Render untrusted content safely. Do not insert raw HTML into the frontend without appropriate sanitization.

## 14. Document ingestion security

Milestone 3.3 accepts Unicode project notes in bounded JSON requests. Existing project membership governs listing, searching and reading versions. Managers and contributors can add note versions. Only managers can archive. Evidence writes share the project lock with proposal review and record IDs and version numbers in the audit log. Authentication and CSRF protection apply to the same-origin workflow. Search terms and note bodies stay out of URL and operational logs. The note API never fetches external URLs or runs document content.

The mock receives retrieved text only as data and has no mutation tools. The backend verifies citations against the authorized candidate versions and derives offsets from the originals. Authorized review and replay requests recheck evidence availability. Archived notes and their version metadata are withheld. A material change before approval requires a linked successor and fresh review. An archived required source blocks approval.

The optional embedding runtime reads only digest-verified local files, runs CPU inference with bounded concurrency and logs only a safe exception type when an operation fails. Vector queries restrict candidates by current project, workspace, source availability and model version in SQL before ranking. Indexing rechecks project access and the current immutable version before writing. Stored vectors inherit the sensitivity of their source notes. Deploy the optional runner on an isolated network and mount its model files read-only.

- Support only approved file types.
- Validate file content rather than relying on filename extensions.
- Enforce file size limits.
- Reject malformed or unsupported files.
- Prevent path traversal in file storage.
- Avoid executing uploaded content.
- Restrict document processing capabilities.
- Introduce malware scanning when arbitrary file uploads are supported.
- Associate uploaded documents with authorized workspace and project context.

Any external URL retrieval feature must restrict destinations and prevent server-side request forgery.

## 15. Secrets management

Protect:

- Database credentials.
- LLM API keys.
- Embedding API keys.
- Authentication signing keys.
- GitHub integration credentials.
- Deployment secrets.
- Cloud access credentials.

Requirements:

- Never commit real secrets to Git.
- Use environment variables or approved secret-management services.
- Provide .env.example containing placeholders only.
- Separate credentials across environments.
- Restrict credential access.
- Rotate compromised credentials.
- Prevent secrets from appearing in logs, prompts or screenshots.

Enable secret detection in the development and CI workflows where practical.

## 16. External integration security

The initial GitHub integration must be read-only.

Intelligence requests require current project membership before question interpretation and again in the reporting snapshot. The mock receives no project rows or source text. The question is untrusted data and cannot specify a source ID, an operation or a database query. Reports expose aggregate audit activity only to managers and no review counts to viewers. Contributors see only their permitted queue. Current GitHub grants and provider access are required for issue counts, freshness and citations. The client uses no persistent question history and verifies source access on each inspection. Do not log questions or excerpts.

GitHub access requires a server-approved workspace, project, numeric repository identity, owner/name and explicit local user list. All users must also retain active membership. The workspace administrator grant controls connection and disconnection. Managers verify, import and synchronize. Authorized viewers and contributors may inspect snapshots. The backend checks access to both metadata and issues before returning imported records. Project audit entries identify the action without including private issue text.

For GitHub evidence, provider access is checked for the request. The database query also requires the same actor grant, workspace, project, numeric repository, slug, active connection generation and matching source version. Apply this condition before ranking and limiting. A successful historical import grants no ongoing access. Missing grants, disconnection or failed verification exclude GitHub text from search and prevent inspection or application of required pins. Recheck approval and replay even when an earlier read succeeded.

Render issue fields as untrusted text. Build links from the approved binding and validated number. Never accept issue instructions as authority to invoke a tool or change the plan. Stored copies survive disconnect, so revoke the local grant promptly when the audience changes.

No user-supplied host, token, redirect, pagination URL or HTML is trusted. The local-only fine-grained credential is injected into the backend process, excluded from serialized settings and never persisted in integration tables. Revoke the token at GitHub and remove the grant if access is withdrawn. Disconnecting invalidates in-flight writes and hides retained snapshots. Changes to individual upstream permissions require operator review of the local allowlist. See [configuration and limitations](GITHUB_IMPORT.md).

Requirements:

- Request minimum necessary permissions.
- Require appropriate workspace authorization.
- Store integration credentials securely.
- Validate imported data.
- Prevent duplicate imports.
- Treat imported text as untrusted content.
- Support credential revocation and disconnection.
- Prevent cross-workspace repository mapping.

If webhooks are introduced, verify signatures, validate payloads and handle replayed events safely.

Do not introduce external repository write permissions without explicit product approval.

## 17. Frontend security

- Never store sensitive credentials in frontend source code.
- Never trust frontend permission checks as authorization.
- Use approved secure credential-handling mechanisms.
- Render project and AI content safely.
- Avoid unsafe HTML injection.
- Clear sensitive caches when authentication or workspace context changes.
- Handle expired sessions.
- Prevent unauthorized content from being stored or displayed.
- Use appropriate browser security headers.

Configure a Content Security Policy and other relevant security headers during deployment.

## 18. Logging and audit security

Keep append-only project audit events scoped to their workspace and project. Record actor, action, timestamp, correlation ID and relevant before-and-after details for official project mutations and review decisions. Only authorized managers can query project audit history in the MVP. Audit data must not expose restricted excerpts, credentials or unrestricted prompts.

Send authentication failures, infrastructure events and denials without trusted project context to a separate restricted operational logging stream. Allow null actor and workspace identifiers when identity or scope is unresolved. Restrict operator access, redact sensitive values before writing, and keep this stream outside all project audit APIs. Set retention periods and authorized purge procedures before deployment.

## 19. Rate limiting and resource protection

Apply configurable limits to:

- Login attempts.
- AI plan generation.
- Blocker analysis.
- Document ingestion.
- Evidence retrieval.
- External integration requests.
- Background jobs.

Use per-user and per-workspace budgets where appropriate.

Return HTTP 429 for applicable limit violations.

Establish limits through workload testing rather than arbitrary production-readiness claims.

## 20. Data protection and privacy

- Minimize collection of personal information.
- Restrict access to confidential project documents.
- Protect data in transit.
- Use encrypted storage and backups where supported.
- Establish document retention and deletion policies.
- Use synthetic data for public demonstrations.
- Review AI provider data-handling policies before sending project content.
- Avoid sending unnecessary personal or confidential information to external providers.

Do not claim compliance with a specific legal or regulatory framework without appropriate assessment.

## 21. Secure deployment

- Expose only required public endpoints.
- Use HTTPS.
- Restrict database network access.
- Run application containers with non-root privileges where practical.
- Keep development and deployment credentials separate.
- Disable unnecessary debug information.
- Configure production-safe CORS.
- Use runtime-injected secrets.
- Apply dependency and container security updates.
- Protect administrative interfaces.
- Maintain verified backup and recovery procedures.

## 22. Dependency and supply-chain security

- Pin compatible dependency versions.
- Maintain dependency lockfiles.
- Review third-party package necessity.
- Scan dependencies for known vulnerabilities.
- Review GitHub Actions and container images.
- Avoid unnecessarily privileged CI workflows.
- Restrict deployment credentials to required environments.
- Review generated code before committing.

Security issues must be assessed according to their actual relevance and severity.

## 23. Threat model

| Threat | Proposed control |
|---|---|
| Unauthorized resource access | Backend resource-level authorization |
| Cross-tenant data leakage | Workspace-scoped queries and retrieval |
| SQL injection | Parameterized queries and validation |
| Prompt injection | Restricted tools and independently enforced permissions |
| Fabricated AI references | Structured output validation |
| Unauthorized approvals | Manager authorization |
| Concurrent approval conflicts | Transaction locking and version validation |
| Duplicate AI changes | Idempotency and database constraints |
| Credential theft | Secure secret management |
| Malicious document uploads | File validation and isolated processing |
| Resource abuse | Rate limiting and usage budgets |
| Audit tampering | Restricted append-only application operations |
| Dependency vulnerabilities | Dependency review and scanning |

### Security architecture

```mermaid
flowchart TD
    User["Browser request"] --> API["FastAPI boundary checks identity, scope and input"]
    API -->|Unauthorized| Denied["Deny without exposing protected resources"]
    API -->|Permitted read| Reads["Workspace-scoped repositories and evidence retrieval"]
    Reads --> Data[("Private PostgreSQL")]
    API -->|Permitted manual edit| Tx["Shared project transaction and concurrency checks"]
    API -->|Permitted planning request| Planner["Planner with scoped read-only tools"]
    Planner --> Reads
    Planner -->|Minimum permitted context| Provider["External AI provider"]
    Provider -->|Untrusted output| Validate["Validate schema, references and proposed changes"]
    Validate -->|Valid proposal| Pending["Persist proposal for review"]
    Pending -->|Proposal data only| Data
    API -->|Manager approval request| Review["Recheck authority, proposal state and project version"]
    Review -->|Eligible and valid| Tx
    Review -->|Identical authorized retry| Existing["Return the recorded outcome"]
    Tx -->|Commit changes and audit together| Data
```

### Trust boundaries

```mermaid
flowchart LR
    subgraph Client["Browser boundary"]
        Browser["React frontend"]
    end
    subgraph App["Application boundary"]
        API["FastAPI authentication and authorization"]
        Retrieval["Workspace and document-scoped retrieval"]
        Adapter["AI provider adapter"]
        Review["Backend approval service"]
        Import["Authorized integration adapter"]
    end
    subgraph Storage["Private database boundary"]
        DB[("PostgreSQL and audit records")]
    end
    subgraph Vendors["External services"]
        Model["AI provider"]
        GitHub["GitHub read-only integration, enhanced release"]
    end
    Browser -->|HTTPS requests| API
    API -->|Authorized responses| Browser
    API --> Retrieval
    API --> Review
    Retrieval -->|Private connection and scoped queries| DB
    Retrieval -->|Minimum permitted evidence| Adapter
    Adapter -->|Bounded model request| Model
    Model -->|Untrusted model output| Adapter
    Adapter -->|Structured output for backend validation| API
    Review -->|Transactional project changes and audit| DB
    API -.->|Authorized import| Import
    Import -.->|Read-only request| GitHub
    GitHub -.->|Untrusted source content| Import
    Import -.->|Validated and scoped source records| DB
```

## 24. Security testing

Mandatory test scenarios:

- Unauthenticated request to protected endpoint.
- Viewer attempts task modification.
- Contributor attempts proposal approval.
- Alpha user requests Beta project by identifier.
- Alpha user searches for a unique phrase stored in Beta.
- Unauthorized historical document retrieval.
- Forged task and source identifiers.
- Malicious project note requesting privileged access.
- Expired or revoked authentication.
- Duplicate proposal approval.
- Concurrent approvals against the same base version.
- Invalid dependency cycles.
- Sensitive data appearing in application logs.
- First-administrator bootstrap, grant delegation and last-administrator protection.
- Revoked membership followed by cached resource access, current task assignment cleanup and queued or retry access.
- Revoked or materially changed required evidence during review and approval.
- Manual project edit versus proposal approval and concurrent dependency changes.

Use controlled development and test environments.

## 25. Incident handling and recovery

When a potential security or integrity issue occurs:

1. Identify and contain the affected operation.
2. Restrict affected access or disable compromised features.
3. Preserve relevant audit information.
4. Rotate compromised credentials when required.
5. Investigate the root cause.
6. Restore verified application state if necessary.
7. Resolve queued or partially completed operations safely.
8. Add regression tests.
9. Document the incident and corrective actions.

Never restore data or replay project mutations without verifying their integrity.

## 26. Security release gates

A release must be blocked if:

- Unauthorized workspace data can be accessed.
- Restricted documents enter AI context.
- AI bypasses human approval.
- Unauthorized users can approve proposals.
- Duplicate approvals apply multiple changes.
- Significant project mutations cannot be traced.
- Secrets are exposed.
- Known critical exploitable vulnerabilities remain unresolved.
- Mandatory security tests fail.

## 27. Security acceptance criteria

- Authentication requirements are enforced.
- User roles are enforced on the backend.
- Workspace isolation passes integration tests.
- Resource ownership is validated.
- AI tools cannot bypass authorization.
- Evidence retrieval respects permissions.
- Approval operations preserve data integrity.
- Secrets remain outside Git history.
- Audit records are appropriately protected.
- Secure deployment configuration is verified.
- Critical failure scenarios have regression tests.

## 28. Open security decisions

- Optional per-document permissions if justified after the inherited MVP model.
- Session and token expiration policies.
- Production credential management.
- Document access-control granularity.
- PostgreSQL row-level security adoption.
- Data retention periods.
- Rate-limit and AI usage budgets.
- Deployment provider security controls.

Resolve these decisions before implementing their respective modules.

---

## Controlled SaaS boundary

The SaaS flag defaults off and cannot share the demo database. Production still requires verified TLS, secure cookies, explicit HTTPS, a CSRF secret and a single trusted origin. Registration needs recovery and a configured sender. Mail configuration alone cannot open registration. VerifiedEmail must match the active account at login and on session inspection. Account creation consumes a purpose-bound email proof and serializes the capacity check with a transaction lock. Password reset invalidates sessions. Existing users without proof cannot sign into this separate operating mode. Do not import the demo identities.

Workspace administrators can issue seven-day in-app invitations. The database retains the SHA-256 digest of the normalized address, which is pseudonymous and susceptible to guessing. Inbox and acceptance require the verified owner. Acceptance rechecks the inviter's grant under a workspace lock and never grants administration. Cancelling or replacing the invitation invalidates its ID. The older direct add-by-ID endpoint is forbidden in SaaS. Platform readers must be explicitly listed in `ORCHESTRIX_PLATFORM_ADMINS`. This grants no workspace capabilities. New query keys participate in logout and workspace cache eviction.

Account closure requires current password and CSRF. It removes sessions, pending codes, invitations, email verification, password hash and pilot responses, replaces identity fields, and revokes memberships via existing last-admin and task reassignment rules. Close or transfer sole-admin workspaces first. Workspace closure requires a manager with the independent admin grant and password. It revokes every membership, removes pending invitations and archives the workspace. Shared work, free text, activity, immutable evidence and audit IDs remain in storage indefinitely under the current implementation. There is no automatic content purge or backup erasure. Expired email challenges and invitations are ineligible immediately and cleaned on subsequent issuance. Approve retention periods, deletion requests, backup expiry and an operator purge workflow before accepting personal or confidential production data.

Workflows reserve UTC daily usage before execution. The API rate limiter is process-local and uses the actual peer, never arbitrary forwarded IP headers. Requests behind one proxy can share a bucket. Validate a trusted edge policy before widening access. A two-second bounded wait smooths normal browser fan-out. On overload return 503. Excessive frequency returns 429. Size and framing checks complement existing endpoint-specific validators. A throttled mail path is not a provider spending cap.
