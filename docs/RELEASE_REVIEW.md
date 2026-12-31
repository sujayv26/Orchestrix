# Portfolio release review

**Owner accepted the synthetic portfolio demo · repository private**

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

## Before changing visibility

- Gitleaks inspected the candidate source and 97 history commits. The single reviewed match is a tokenizer integrity checksum in `backend/app/evidence/embeddings.py`. No credential was confirmed. Additional redacted scans of the three recovery commits through f9e91a8 found no leaks. The closure review retains the personal email and license findings below. Repeat the scan on the final publication revision.
- **Personal author email is present in Git history.** Visibility would expose it. Decide whether this is acceptable before publication. A private address setting for future commits leaves existing metadata unchanged. No history was rewritten.
- Reviewed tracked environment samples and synthetic screenshots. No active credentials or real issue payloads were identified. The portfolio captures show synthetic data on Render. Keep raw browser artifacts, private logs, provider identifiers and operator credentials outside Git.
- Original diagrams use local vector shapes. Browser dependency notices ship at `/assets/THIRD-PARTY.txt`. Retain upstream licenses including psycopg's LGPL and the applicable MPL notices. Confirm distribution obligations and choose the project license before public distribution.
- Keep BLK-002, live model quality and cost, ambiguous task selection, source relevance, full accessibility, production load, uptime and offsite recovery open. The offline demo cannot resolve these gates.
