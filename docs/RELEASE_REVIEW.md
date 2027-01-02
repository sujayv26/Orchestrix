# Orchestrix release review

[Phase 6 branch evidence and activation checklist](#phase-6-owner-review) / [Browser captures and pilot guide](SAAS_BETA.md)

## Accepted portfolio baseline

**Owner accepted the synthetic portfolio demo · restricted reviewer sign-in**

[PR #28](https://github.com/sujayv26/Orchestrix/pull/28) · [Runbook](DEPLOYMENT.md) · [Evidence and open gates](PROGRESS_TRACKER.md#10-phase-5--devops-and-release)

## Candidate evidence

The [container job](https://github.com/sujayv26/Orchestrix/actions/runs/52825110956) built the feature commit `d3889f8`. The downloaded private archive matched GitHub's digest. Both entries in SHA256SUMS matched. The image contains the React build, FastAPI and migrations. The CycloneDX inventory lists 148 components.

| Evidence | Result |
|---|---|
| Compressed image SHA-256 | `ee7bbce815896a682e59c5b0d555942f71ef9038eedca3b6298f71e0c54b9316` |
| CycloneDX SHA-256 | `cbcb25dd9b8fc28fb401f949875c00ea3a0891174e3a36828e5ee0f965c3c7d1` |
| [Backend](https://github.com/sujayv26/Orchestrix/actions/runs/52825110684) | 339 passed, five optional skips, 93% coverage, 40 offline cases passed, zero recorded security failures |
| [Frontend](https://github.com/sujayv26/Orchestrix/actions/runs/52825110589) | 47 Vitest and 60 Playwright cases passed across Chromium, Firefox and WebKit |
| Role separation | The downloaded image negotiated TLS 1.3 on disposable PostgreSQL 17. A wrong hostname failed. The runtime role could neither create schema objects nor delete audit rows. The operator scenario exercised an authorized approval and denied viewer writes. |
| Rollback | On a restored copy, the previous application image from `269bbc2` and the local candidate both passed readiness, preserved the approved change and blocker, and denied viewer audit access. |
| Local constraints | A separate 0.1 CPU, 512 MiB run took about 65 seconds to log application startup. One probe timed out after the interruption. Subsequent readiness checks returned 200 in about 0.3 seconds. Memory was 111 MiB at one observation. Recheck cold starts on Render. |
| Accessibility sample | Keyboard sign-in, graph selection, pinned issue inspection and Escape focus restoration worked locally. Desktop, tablet and mobile layouts were inspected. Screen-reader and full manual checks remain open. |

## Database and hosting

The existing Neon Free project in Singapore runs PostgreSQL 18. The candidate applied revision `20261229_0010` to the new `orchestrix_demo` database. Alembic reported no drift. The client confirmed SSL and `verify-full`. The API allows four pooled connections and one overflow connection plus a separate short-lived readiness probe.

The database-specific login can insert tasks. It cannot administer Neon, create schema objects, change the migration version, truncate tasks, modify immutable versions or delete audit events. Using this login, the operator script created three synthetic users, nine tasks, six dependencies, five issues and eight document versions. One proposal remains in review. The other has one applied decision, with ten total audit events in the workspace. All seed sessions were revoked. **Do not reseed.**

The [hosted application](https://orchestrix-portfolio-6g4s.onrender.com) initially ran the Docker build of `f9e91a8` on Render Free, Singapore. [Backend](https://github.com/sujayv26/Orchestrix/actions/runs/52875664155), [frontend](https://github.com/sujayv26/Orchestrix/actions/runs/52875664181) and [container](https://github.com/sujayv26/Orchestrix/actions/runs/52875664160) checks passed before the manual sync. Render rebuilt the reviewed source. Docker inputs match the downloaded candidate. The service was live 91 seconds after creation of the deploy. This measures the initial rollout only.

The owner confirmed no payment method was attached. Both services use free plans. No hosting purchase or paid model call was made. Auto-sync, automatic deployment, preview environments and open registration remain disabled. Render reported 142,372,860 bytes of memory usage at 01:16 UTC on 31 December 2026. One sample cannot establish peak usage or production capacity.

| Browser and API checks on the HTTPS origin | Observed result |
|---|---|
| Routes and sessions | Liveness, readiness, React deep links and assets passed. Unknown API routes and a request for .env returned 404. Anonymous session inspection returned 401. The session and renewed CSRF cookies were host-only, Secure, HttpOnly, SameSite Strict and scoped to /. A missing CSRF token returned 403. Logouts returned 204. |
| Restricted viewer | Keyboard navigation selected Authentication and showed five downstream tasks. Audit access returned 403. A real eight-step question workflow used the mock provider. The viewer inspected synthetic issue 42, version 2. Escape restored focus. |
| Authorized manager | Inspected the pending Checkout comparison, evidence, validation and applied history in the browser. A separate synthetic Release rehearsal project received a one-task proposal through the hosted API. The manager validated, submitted and approved that specific proposal. The graph and audit confirmed the result. The original Checkout proposal remains in review. |
| Responsive sample | [Desktop graph](portfolio/graph.png), [answer and execution](portfolio/answer.png), [manager studio](portfolio/studio.png), [tablet queue](portfolio/review.png) and [mobile view](portfolio/mobile.png) are hosted Chromium captures. No page-wide horizontal overflow was observed at those widths. The three-engine regression ran separately in CI. |

The application connects through Neon's public TLS endpoint. No private network link, production staging environment or offsite recovery service was provisioned. A hosted rollback and a full manual accessibility assessment remain unverified.

## Residual image advisories

The local Trivy inventory reported 53 high package matches across **16 distinct advisories**, all in Debian packages with no listed fix in that scan. It also listed 87 medium, 71 low and 42 unclassified matches. Zero critical findings remained. Both lockfiles passed the high and critical gate. These are point-in-time results. A passing gate does not establish absence of vulnerabilities.

| Affected component and CVE identifiers | Applicability and controls |
|---|---|
| util-linux · 2026-76642, 2026-78408, 2026-78409, 2026-78410 | Mount and namespace utilities are present. The service runs as UID 10001 with no effective capabilities observed locally. No application path accepts mount options or invokes these tools. Keep privileged mode, host mounts and Docker socket access prohibited. |
| SQLite · 2026-119373, 2026-119374, 2026-119379, 2026-119586, 2026-154739, 2026-154740 | The library ships in the base image. Application persistence uses PostgreSQL. No SQLite imports, untrusted databases, changesets, FTS5 queries or recovery command are part of the demo. |
| [glibc](https://security-tracker.debian.org/tracker/CVE-2026-146838) · 2026-146838 | The affected character conversion relies on particular legacy encodings. Runtime and Python both reported UTF-8. Keep locale selection outside request control. |
| [libacl](https://security-tracker.debian.org/tracker/CVE-2026-54369) · 2026-54369 | Path-based ACL operations with replaceable symlinks are a local risk. No caller-controlled filesystem ACL editing. Keep writes confined to temporary storage. |
| dpkg · 2026-91094 and [Perl Archive::Tar](https://security-tracker.debian.org/tracker/CVE-2026-9538) · 2026-9538 | No runtime package builds, archive import or extraction of user files. Perl is present. The inspected image lacked dpkg-source. Keep builds separate from request handling. |
| [ncurses](https://security-tracker.debian.org/tracker/CVE-2025-69720) · 2025-69720 and systemd · 2026-16742 | No terminal description analysis or home-directory management in the HTTP or agent paths. The inspected image lacked systemd-homed. |

Treat this as a review of reachable application paths. Local privilege escalation and chained attacks remain residual risks. Do not suppress the findings. Refresh pinned base images when patched, rebuild, repeat Trivy and role checks, and reassess before adding importers, shell tools or file processing. Block on new critical findings, fixable high findings or a reachable high-risk path.

### Accepted deployment source

[PR #28](https://github.com/sujayv26/Orchestrix/pull/28) preserved the eight approved commits. After [PR #29](https://github.com/sujayv26/Orchestrix/pull/29), the existing manual Blueprint and service both track `main`. Render deployed `dbaeec0` on 31 December 2026. The viewer journey passed on the same origin and database. Future documentation changes do not trigger deployment. See [closure evidence](PROGRESS_TRACKER.md#phase-5-closure).

## Cold starts

On 31 December 2026 the first browser request after more than four hours without test traffic returned HTTP 502. The error page did not recover automatically within 155 seconds. A separate request during startup reached the React shell in 44.97 seconds. Readiness returned 200 in 0.53 seconds. A fresh browser visit displayed sign-in in 1.06 seconds. These observations cover one idle cycle. The exact cause of the initial error remains unknown.

If the first visit fails, wait about a minute and refresh. Avoid keep-alive traffic. Check service startup and database readiness before considering a restart.

## Repository exposure review

- Gitleaks inspected the candidate source and 97 history commits. The single reviewed match is a tokenizer integrity checksum in `backend/app/evidence/embeddings.py`. No credential was confirmed. Additional redacted scans of the three recovery commits through f9e91a8 found no leaks. The closure review retains the personal email and license findings below. Repeat the scan on the final publication revision.
- **Personal author email is present in Git history.** The current public repository exposes that metadata. Review the existing exposure and future commit address settings. A private address setting for future commits leaves existing metadata unchanged. No history was rewritten.
- Reviewed tracked environment samples and synthetic screenshots. No active credentials or real issue payloads were identified. The portfolio captures show synthetic data on Render. Keep raw browser artifacts, private logs, provider identifiers and operator credentials outside Git.
- Original diagrams use local vector shapes. Browser dependency notices ship at `/assets/THIRD-PARTY.txt`. Retain upstream licenses including psycopg's LGPL and the applicable MPL notices. Confirm distribution obligations and choose the project license before public distribution.
- Keep BLK-002, live model quality and cost, ambiguous task selection, source relevance, full accessibility, production load, uptime and offsite recovery open. The offline demo cannot resolve these gates.

## Phase 6 owner review

**Hold public registration.** The owner approved PR review on the existing public repository. Repository visibility has not been changed during this work. The accepted hosted service and its Neon data are unchanged. The [review guide](SAAS_BETA.md) contains the synthetic browser screenshots, metric definitions, student pilot and evaluation protocol. See the [recovery ledger](PROGRESS_TRACKER.md#phase-6-recovery-ledger) and the PR checks for individual revisions. No real user, retention, time saving or live model outcome is claimed.

### Engineering acceptance on 1 January 2027

[PR #31](https://github.com/sujayv26/Orchestrix/pull/31) merged at [102a158](https://github.com/sujayv26/Orchestrix/commit/102a158193dae9b6117137506aee1fd2fd5f1150). The tree matches the approved head. [Backend](https://github.com/sujayv26/Orchestrix/actions/runs/53157995999), [frontend](https://github.com/sujayv26/Orchestrix/actions/runs/53157995975) and [container](https://github.com/sujayv26/Orchestrix/actions/runs/53157996061) passed on that head. The [main backend](https://github.com/sujayv26/Orchestrix/actions/runs/53160224820) and [main frontend](https://github.com/sujayv26/Orchestrix/actions/runs/53160224894) subsequently passed. This accepts the implementation within the verified scope. Hosted activation remains on hold.

**Residual risk decision.** The 54 high matches are 36 util-linux, seven SQLite, two glibc, two systemd, four ncurses and one each for libacl, dpkg and Perl. The classifications above still apply. [Debian lists the additional SQLite FTS5 issue](https://security-tracker.debian.org/tracker/CVE-2026-159452) on trixie. The isolated runtime ran as UID 10001 with UTF-8, no effective capabilities and no new privileges. The image lacked the SQLite CLI, dpkg-source and systemd-homed. No reviewed request or graph tool executes mount helpers, parses untrusted SQLite databases, extracts archives, processes terminal descriptions or selects legacy character conversion. No confirmed application-reachable high finding blocked this merge. The package inventory remains open. The upstream tracker could not be refreshed for every advisory. Re-scan the exact image before any deployment, verify runtime restrictions there and block on a critical, fixable high or reachable high finding.

**Restricted service observation.** Render still reported `dbaeec0` live after merge. A read-only visit to the existing URL returned HTTP 200 after 41.81 seconds. Health and readiness then returned 200 in 0.08 and 0.12 seconds respectively. Anonymous session inspection returned 401. The CSRF response set Secure, HttpOnly and SameSite=Strict. HSTS and CSP were present. The queried log window contained no matching 502 record. The earlier failure remains unexplained. This visit provides no SaaS load or tenant evidence.

**Isolated production settings.** Used the unchanged local candidate runtime on an internal Docker network with PostgreSQL 17 and verified TLS 1.3. Applied 0010 through 0014 without drift. An in-process test mailbox issued three synthetic proofs per fixture run. The production configuration had both registration and recovery disabled. The limited runtime role could neither create schema objects, update the migration version nor delete audit history. Cross-origin and missing CSRF requests failed, as did cross-tenant project reads and writes. A separate platform reader saw zero eligible accounts and active users, and had no workspace privileges. Four rounds of two simultaneous task creates and two graph reads yielded eight successful writes and eight successful reads. Competing edits at the same version returned 201 and 409. HTTP used an in-process HTTPS origin, without a hosted TLS terminator. The database connection used actual verified TLS.

**Recovery.** Restored independent local snapshots at 0010 and 0014 into different databases. The latter matched six synthetic verified identities, four projects, eighteen tasks, twenty-six workspace audit events and a sum of project versions of 22 across both fixture runs. Alembic found no drift after restore. This is a logical recovery exercise only. Neither hosted rollback nor an offsite restore has been verified. The two-reader recommendation remains a local rehearsal starting point. No hosted pilot size is approved.

### Operational evidence on 1 January 2027

- Read-only Render inspection showed the Free service on main with manual deployment and the existing readiness path. The log and metric samples did not establish why the original idle visit failed. [Render Free](https://render.com/docs/free) can spin down after 15 minutes idle. No artificial traffic was introduced. A hosted cold visit, repeat navigation, database wake-up and correlated Render events still need observation on an approved target.
- Bytecode is prepared during the Docker build. With a 0.1 CPU and 512 MiB local limit, startup observations were 96.98 s before preparation and 57.40 s after. The revised request limiter image took 52.02 s from container start to the application startup log. Local caches and image contents varied. The roughly 332 MB image grew to 409 MB uncompressed. These single observations cannot predict a hosted cold start or establish that the 502 is fixed.
- The local runtime with the updated request limiter and disposable PostgreSQL 17 returned 200 on readiness. Four synthetic accounts each had their own workspace and project. A separate driver repeated four rounds of listing workspaces, listing projects and fetching seven-day workspace analytics. The two-reader group made 24 successful requests with a 538.5 ms median, 772 ms nearest-rank p95 and 805 ms maximum. Four readers made 48 successful requests with a 1,197 ms median, 1,795 ms p95 and 2,005 ms maximum. A post-run sample was 135 MiB. These small warm reads exclude signup, write contention, real provider latency and network distance. Start a supervised rehearsal at two simultaneous readers. The cap of ten active accounts is a policy limit. No hosted capacity or uptime commitment is established.
- A custom-format dump restored into a different disposable database with revision `20270101_0014`, one user, two projects, one activity row and twelve audit rows matching the source. No real database or backup was used. Hosted rollback, offsite retention and measured recovery objectives remain open. See [deployment and recovery](DEPLOYMENT.md#controlled-beta-rehearsal).
- Trivy on the revised local image found zero critical, 54 high across 17 advisories, 107 medium, 71 low and 23 unknown matches. None of the high matches had a listed fixed version. The prior 53 highs across 16 advisories remain under review above. The added match is `CVE-2026-159452` in `libsqlite3-0`. The application uses PostgreSQL and does not expose a SQLite FTS5 query path. Retain the finding and recheck the base image before release. An unfixed match still needs a risk decision. No suppression was added. The frontend package audit reported zero vulnerabilities. Trivy reported zero high or critical matches in the Python and npm lockfiles. Redacted Gitleaks history scanning through `1b68ebc` reported one match in 112 commits. The value at `backend/app/evidence/embeddings.py:20` is a tokenizer integrity checksum. No credential was confirmed.

### Neon rehearsal on 2 January 2027

**Scope.** The restricted deployment remained at `dbaeec0`. A direct PostgreSQL 18.7 connection to the Singapore Free project used `verify-full`, the runtime CA bundle and TLS 1.3. The session reported read-only mode. The primary branch occupied 42,196,992 logical bytes against a 1,024 MiB limit. The project reported 617 compute seconds this period, a 0.25 to 2 CU endpoint and six hours of configured history. [Neon history](https://neon.com/docs/postgres/backup-restore/backups) is subject to the change-volume limit. A configured window does not guarantee a recoverable point.

**Connection budget.** PostgreSQL reported 901 connections, four reserved for superusers, zero other reserved slots and six client sessions including the probe. One application worker budgets six connections including overflow and a readiness check. Two overlapping workers would budget twelve before maintenance. This observation on the demo measures neither candidate throughput nor a safe user count. Recheck the isolated endpoint.

| Exercise | Result |
| --- | --- |
| Backup | At 05:12:53 UTC a PostgreSQL 18 custom dump streamed into AES-256 encryption in temporary memory. The encrypted file was 24,084 bytes. Its SHA-256 checksum passed before each restore. |
| Isolated restores | Both fresh local PostgreSQL 18 databases matched revision `20261229_0010`, all 21 public table counts and 263 validated constraints. Creation, restore and comparison took 304 ms and 264 ms locally. Both finished by 05:12:59 UTC. These times exclude service recovery and do not establish a hosted recovery objective. |
| Migration | The Phase 6 image upgraded one populated copy and a blank database to `20270101_0014`. Both passed Alembic drift checks. The upgraded copy preserved all original table counts, had 301 validated constraints, none unvalidated, and zero verified email records. |
| Application fallback | The Phase 5 image used the second, untouched `0010` copy. All 96 backend Python files matched `dbaeec0` after line-ending normalization. No in-place downgrade or hosted rollback was attempted. |
| Runtime permissions | On all three targets a limited role could read projects and could not create schema objects, change the revision or delete workspace audit rows. Health, readiness and CSRF returned 200. Anonymous identity and workspace requests returned 401. Grants were applied locally because the dump omitted ownership and ACLs. |

The temporary container had no published ports. Its databases, encrypted dump and temporary key were discarded after verification. This exercise did not test independent key recovery, durable storage, Neon point-in-time restore, Render rollback or authenticated hosted workflows. Keep the demonstration isolated.

**Other evidence.** In the 1 January observation window the demo used about 103 to 113 MiB of memory across 13 samples and 0.0047 to 0.0113 CPU across 12 samples against a 0.15 CPU limit. No HTTP series was returned. The 41.81 s navigation remains a single observation. The previous 502 is unresolved. The archived candidate recheck on 1 January still reported 54 high matches across 17 advisories, zero critical and zero fixable high findings. This result applies to the scanned archive only.

Closed-admission browser checks with stubbed responses found no automated accessibility violations or horizontal overflow on the tested narrow layouts in both themes. Contrast, zoom, keyboard and screen-reader acceptance on the actual service remain open. [Account closure](SECURITY.md) leaves shared content and audit references indefinitely. Confirm a deletion contact, retention periods, purge procedure and backup expiry before any real-user pilot.

### Container and host recheck

On 2 January 2027 all saved OCI blob digests verified. The scanned Linux amd64 manifest was `sha256:bb233db0b8b0c611597a3fcf610b95296b9fd74cfaa3b8ae5cefd35ad04c7fe1`. Its 12 ordered layers matched the scan inputs. This is a local manifest. No GHCR digest, distribution permission or remote pull is verified.

Trivy reported zero secrets, 54 high package matches spanning 17 advisories, zero critical and zero fixable high findings. An isolated Gitleaks pass examined image metadata, file names and regular file contents in each layer before overlay, including earlier versions of removed files. Eleven generic key matches were reviewed. Two referenced the public Python signing fingerprint, eight were library code identifiers or imports and one was the tokenizer digest. No credential was identified in these findings. Scanners can miss encoded or binary material. Recheck the exact distribution artifact, notices, provenance and current advisories before any approved publication.

Two landing requests returned HTTP 502 with a no-deploy routing signal while the service was listed as live. Readiness subsequently returned 200 in 38.37 seconds, health in 0.10 seconds and the landing page in 0.63 seconds. Render logged application startup. This sequence is consistent with a wake-up delay but does not establish the cause. Do not promise uninterrupted access.

### Naming and cost

On 2 January 2027 the preferred `orchestrix-app.onrender.com` returned 404 with `x-render-routing: no-server` again. Assignment remains unconfirmed. A [Vercel registrar search](https://vercel.com/docs/domains/registrar-api) repeated the earlier offer for `getorchestrix.dev`, available as a non-premium name at USD 13 for one year and USD 13 renewal. Revalidate availability, taxes and total cost before any owner-approved order. No domain was purchased or reserved.

Keep [the existing reviewer URL](https://orchestrix-portfolio-6g4s.onrender.com). An HTTP check of `orchestrix.onrender.com` returned 503 with a suspended-service routing signal. Treat it as occupied. Both `orchestrix-app.onrender.com` and `orchestrix-beta.onrender.com` returned 404 with no server. [Render assigns a unique subdomain](https://render.com/docs/web-services) incorporating the service name. Prefer the app-suffixed name if Render confirms a non-disruptive assignment. Routing cannot establish reservation rights. No service was renamed or created.

Registry queries for `orchestrix.dev` and `orchestrix.app` returned registration records. `orchestrix.io` had delegated nameservers despite an inconclusive RDAP lookup. None is confirmed available. Public annual USD list prices for ordinary names at the time of review were [dev](https://porkbun.com/tld/dev) $10.81 first year and $12.87 renewal, [app](https://porkbun.com/tld/app) $10.81 and $14.93, and [io](https://porkbun.com/tld/io) $28.12 and $51.80. Alternative registry and DNS checks showed no registration record or DNS delegation for `getorchestrix.dev`, `orchestrixwork.app` or `orchestrixbuild.com`. The ordinary [com](https://porkbun.com/tld/com) rate was $11.81. Registrar checkout did not provide exact offers. These observations do not guarantee availability or account for premium names, taxes or currency conversion. Check naming rights, renewal costs and control before any purchase. A custom app hostname is optional. Real transactional mail requires an approved sending identity, which may use an already owned domain.

### Before activating a beta

- [x] Verify the approved PR, review mandatory checks and assess residual advisories for engineering acceptance.
- [ ] Verify an isolated target fits free allowances without disturbing the demo. Repeat security review against the actual deployable image and host.
- [ ] Confirm a verified sending domain, a restricted sending key in the secure runtime, zero billable overage, and approval for controlled delivery and recovery checks. Keep [Google sign-in](SAAS_BETA.md#google-sign-in-feasibility) deferred pending separate review and implementation.
- [ ] Approve retention and account removal procedures, backup expiry and privacy text. Exercise restore, rollback, alert handling, rate limits behind the real proxy, pool capacity, cold starts, concurrent writes and failure handling with synthetic data. Set recovery objectives from those results.
- [ ] Verify keyboard-only and screen-reader use, zoom, both themes and narrow screens manually. Assign platform readers and the verified adoption cohort separately. Exclude staff, automation, demos and rehearsals. Obtain pilot consent.
- [ ] Keep optional integrations disabled until verified. Live AI needs provider, exact model, token prices, total budget and separate consent. GitHub needs a read-only App, selected repositories, revocation and rotation tests and a new owner-approved live check. BLK-002 stays open. Neither is required to run the deterministic planner.
- [ ] Obtain explicit owner acceptance of admission, capacity and remaining risk before enabling registration. Paid compute, managed retention or a higher-availability tier require a new budget decision.
