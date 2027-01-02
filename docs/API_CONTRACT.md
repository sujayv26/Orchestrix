# Orchestrix — API Contract

## 1. API overview

Orchestrix exposes REST APIs through FastAPI.

The API provides controlled access to authentication, workspaces, projects, tasks, dependency relationships, project documents, AI planning, proposals, approvals and audit history.

### Browser bookmarks

FastAPI accepts GET and HEAD on the former Classic Review pages and returns an empty, non-cacheable 303 to React. Keep `/app` and its descendants routed to FastAPI alongside `/api/v1`. Serve the React entry point for `/` and `/workspaces/*`. The old JavaScript and CSS URLs return 404. No business API or mutation route moved.

| Old path | React destination |
|---|---|
| `/app`, `/app/login`, `/app/workspaces` | `/` checks the session and offers sign-in or lists workspaces |
| `/app/workspaces/{workspace}` | `/workspaces/{workspace}` |
| `/app/projects/{project}` | `/workspaces/{workspace}/projects/{project}` |
| Project path plus `/dependencies`, `/proposals` or `/audit` | Matching React section, with supported task, state or audit filters |
| Project path plus `/documents` or `/documents/{document}` | Evidence, with the document, version and valid offset pair when present |
| `/app/proposals/{proposal}` | Authorized project’s Proposals section with the selected proposal |

Links that lack a workspace require a valid session and authorized lookup. A missing session or inaccessible project or proposal leads to the entry screen without disclosing the workspace. Sign in and reopen the bookmark if needed. React and the APIs recheck permissions before showing data. Redirects discard arbitrary destinations, cursors and unsupported filters. Direct local bookmarks on loopback API ports 8000 and 18034 use `http://127.0.0.1:5173`. Hosted redirects use relative paths.

## 2. API standards

- Business endpoints use /api/v1. All business paths shown below are relative to it. The root operational exceptions are GET /health and GET /ready.
- Communication format: JSON.
- Authentication: local email and password or optional Google sign-in with server-managed opaque browser sessions.
- Data validation: Pydantic.
- Entity identifiers: UUID.
- Timestamp format: ISO 8601 with timezone information.
- Naming convention: snake_case for JSON properties.
- HTTP methods must follow resource operation semantics.
- Generate OpenAPI documentation during implementation.
- Validate authorization independently for every protected request.
- Maintain backward compatibility within the same API version where practical.

Use plural resource names and a consistent endpoint structure.

Use state for the public proposal lifecycle, assigned_to for the task owner, and dependency paths ordered from prerequisite to affected task as objects with task_id and label. Validate and map model output before persistence.

## 3. HTTP methods

| Method | Purpose |
|---|---|
| GET | Retrieve resources |
| POST | Create resources or initiate operations |
| PATCH | Partially update resources |
| PUT | Set a resource or grant to a specified state |
| DELETE | Archive project or task resources, remove dependency edges, or revoke access as documented per route |

Destructive operations must follow documented retention and deletion policies.

## 4. Authentication endpoints

Successful login issues a server-managed opaque session in an `HttpOnly` cookie. The API prefix is `/api/v1` for every route in this section.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /auth/options | Available actions as boolean `register`, `reset` and `google` flags |
| GET | /auth/google/start | Set an attempt cookie and redirect to Google. Disabled returns 403. |
| GET | /auth/google/callback | Consume state and exchange the code. Redirect to the app, mailbox verification or a safe error. |
| POST | /auth/google/confirm | Submit a 43-character `code` from the same browser. Returns a local `path`. |
| POST | /auth/google/reauth | Authenticated SaaS Google account. Send `{}` for account or `{ "space": "<uuid>" }` for workspace. Returns a Google authorization `url`. |
| POST | /auth/email-code | Request a verification or recovery code |
| POST | /auth/register | Complete email verification and registration |
| POST | /auth/reset-password | Replace the password and revoke all sessions |
| POST | /auth/login | Authenticate user |
| POST | /auth/logout | End authenticated session |
| GET | /auth/me | Retrieve current user |
| GET | /auth/csrf | Obtain the CSRF cookie and matching JSON `csrf_token` |

Do not return password hashes, secrets or internal authentication information.

Login and `/auth/me` return `id`, `email` and `full_name`. Send `email` and `purpose` (`register` or `reset`) to the code endpoint. A valid request returns 204 regardless of account eligibility. Delivery happens after the transaction. Complete within 15 minutes with `email`, the 43-character `code` and a new `password` (15 to 128 characters). Include `full_name` for registration. Replacement codes invalidate earlier ones for that address and purpose. Incorrect, expired and consumed codes return 400 `INVALID_EMAIL_CODE` when correctly shaped. Malformed bodies return 422. A disabled action returns 403 for a valid body. Recovery returns 204 on success. Neither flow logs the user in. Enabled registration returns 204 for a valid new or existing email. Failed credential checks return one 401 `INVALID_CREDENTIALS` response. Throttled attempts return 429 with `Retry-After`. Logout clears cookies and returns 204, including for an already invalid session.

Send the CSRF token in `X-CSRF-Token` with browser credentials and an exact trusted `Origin` on every write, including registration, login and logout. Fetch a fresh token after successful login. Invalid origins and tokens return 403 `CSRF_REJECTED`. GET responses omit authentication secrets and use `Cache-Control: no-store`.

## 5. Workspace endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /workspaces | Create workspace |
| GET | /workspaces | List authorized workspaces |
| GET | /workspaces/{workspace_id} | Retrieve workspace |
| PATCH | /workspaces/{workspace_id} | Update workspace |
| GET | /workspaces/{workspace_id}/members | List authorized memberships |
| POST | /workspaces/{workspace_id}/members | Add authorized membership |
| PATCH | /workspaces/{workspace_id}/members/{user_id} | Update membership role |
| DELETE | /workspaces/{workspace_id}/members/{user_id} | Revoke membership |
| GET | /workspaces/{workspace_id}/summary | Return authorized project, task, risk and pending proposal summaries |
| PUT | /workspaces/{workspace_id}/members/{user_id}/administrator | Grant administration to an active manager |
| DELETE | /workspaces/{workspace_id}/members/{user_id}/administrator | Revoke administration without changing the product role |

Active managers, contributors and viewers can list and retrieve their workspaces and read the workspace summary under `/api/v1`. An active administrator grant is required for settings and member administration, including membership lists. Nonmembers receive 404 for direct resource lookups. Members without the required permission receive 403.

The workspace summary counts unarchived projects and tasks in those projects. The project dashboard in Milestone 1.5 returns task counts for one unarchived project. Both report `total_active_tasks`, `todo`, `in_progress`, `blocked`, `completed` and `cancelled`. The total counts every unarchived task, including completed and cancelled tasks. The workspace response also includes `total_active_projects`. The risk and proposal summaries remain planned.

Workspace creation accepts `name` and optional `description` and returns 201 with the creator's manager role and administrator grant. PATCH accepts either settings field. List routes use `limit` (default 50, maximum 100) and optional `after` (the final UUID from the previous page). Member creation accepts an authorized existing `user_id` and one of `manager`, `contributor` or `viewer`. The role PATCH accepts only `role`. The separate administrator routes return 204 and reject grants to other roles with 409 `ADMIN_REQUIRES_MANAGER`. Membership DELETE returns 204 and retains historical records. An operation that would remove the final active administrator returns 409 `LAST_WORKSPACE_ADMIN`.

## 6. Project endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /workspaces/{workspace_id}/projects | Create project |
| GET | /workspaces/{workspace_id}/projects | List permitted projects |
| GET | /projects/{project_id} | Retrieve project |
| PATCH | /projects/{project_id} | Update project |
| DELETE | /projects/{project_id} | Archive project |
| GET | /projects/{project_id}/dashboard | Retrieve project dashboard |
| GET | /projects/{project_id}/risk | Retrieve project risk information |

Every project lookup must validate the current user's workspace membership.

Managers may create, update and archive projects. Send `name` for a blank project. Creation starts at plan version 1 and has no precondition against an existing version. An explicit boolean `sample: true` selects a fixed synthetic project, overriding the supplied name, description and status. Its five tasks and four dependencies advance the plan to version 10 with an audit record per change. All writes share the creation transaction. PATCH and DELETE on an existing project require the version header in §22.

Project and task CRUD hide archived resources by default. Authorized GET requests can pass `include_archived=true`, which includes archived resources in their existing workspace scope. The project lifecycle allows planned, active, on hold and completed states through create and update. DELETE records the terminal archived state and timestamp. Archived projects and their tasks cannot be edited. A repeated DELETE with the current version is a no-op for an already archived resource. Task DELETE still requires an editable parent project. Project and task creation return 201, and DELETE returns 204.

Project lists filter by `status` and `q` (case-insensitive literal name or description substring). Sort by `created_at` or `name`, with a leading minus for descending order. The default is `-created_at`. Task lists accept `q`, `status`, `priority`, `assigned_to`, and sort by `created_at` or `title` with the same convention. Lists use a maximum `limit` of 100 and return `data` plus `meta.next_cursor`. The opaque cursor carries the final sort value and UUID tie-breaker. Reuse it with the same scope, filters, and sort.

## 7. Task endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /projects/{project_id}/tasks | Create task |
| GET | /projects/{project_id}/tasks | List project tasks |
| GET | /projects/{project_id}/tasks/{task_id} | Retrieve task |
| GET | /projects/{project_id}/eligible-assignees | List eligible task assignees |
| PATCH | /projects/{project_id}/tasks/{task_id} | Update task |
| DELETE | /projects/{project_id}/tasks/{task_id} | Archive task |

### Example task creation request

Use the header X-Expected-Project-Version: 1.

```json
{
  "title": "Authentication",
  "description": "Implement user authentication",
  "status": "todo",
  "priority": "high",
  "assigned_to": null,
  "start_at": null,
  "due_at": null,
  "duration_minutes": 480
}
```

### Example successful response

```json
{
  "data": {
    "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
    "title": "Authentication",
    "status": "todo",
    "priority": "high",
    "duration_minutes": 480
  },
  "meta": {
    "project_version": 2
  }
}
```

Return HTTP 201 for successful resource creation.

Validate task status, assigned_to, dates and integer duration_minutes. The assignee must be an active manager or contributor in the project workspace. Managers and contributors may write authorized tasks. Cancellation uses PATCH with status set to cancelled. DELETE archives. Search with q over title and description, with optional status, priority and assigned_to filters and bounded deterministic pagination.

The eligible-assignees lookup is available to managers and contributors of an unarchived project. Each row contains only `user_id` and `full_name`. It uses the same active-account, non-revoked manager/contributor criteria as task assignment. Results are ordered by user UUID. Use `limit` (default 50, maximum 100) and `after` (the last UUID from the preceding page). Viewers receive 403 and callers outside the workspace receive 404. The administrative membership endpoint retains its separate administrator grant requirement.

Managers and contributors can also archive tasks. Date fields require an offset and, when both exist, `due_at` must be at or after `start_at`. Entering completed sets `completed_at` on the server, leaving completed clears it, and an unchanged completed status preserves it. Every authorized project or task detail and task list response reports the plan version in `meta.project_version` and `X-Project-Version`. Versioned DELETE responses return the version header.

Authorized manual project edits must follow the same version and concurrency rules as approved proposal changes.

## 8. Dependency endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /projects/{project_id}/dependencies | Create dependency |
| GET | /projects/{project_id}/dependencies | List stored dependencies with cursor pagination |
| DELETE | /projects/{project_id}/dependencies/{dependency_id} | Remove dependency |
| GET | /projects/{project_id}/graph | Retrieve active task nodes and directed edges |
| GET | /projects/{project_id}/tasks/{task_id}/impact | Analyze downstream dependencies |

### Example dependency creation request

Use the header X-Expected-Project-Version: 2.

```json
{
  "prerequisite_task_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  "dependent_task_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
}
```

The prerequisite is the source of the arrow. A relationship from Authentication to Checkout means Checkout depends on Authentication. POST returns 201 with `data.id`, `data.project_id`, both task identifiers and `data.created_at`. DELETE returns 204 with an empty body. Both mutations require browser CSRF and `X-Expected-Project-Version`, increment the plan version once and return it in `X-Project-Version`. POST also includes `meta.project_version`.

Managers and contributors can make changes within their authorized projects. Viewers have read access. POST checks the current stored graph while holding the shared workspace and project write locks. Missing, archived, cross-project and out-of-scope task references all return 422 `INVALID_TASK_REFERENCE`. A self-edge between eligible tasks returns 422 `SELF_DEPENDENCY`. Duplicate edges and cycles return 409 `DUPLICATE_DEPENDENCY` and `CIRCULAR_DEPENDENCY`. An authorized current-version write to an archived project returns 409 `PROJECT_ARCHIVED`. Inaccessible projects and a dependency identifier absent from the route's project return 404 `RESOURCE_NOT_FOUND`.

Dependency lists return `data` and `meta` with `next_cursor` and `project_version`. Use `limit` from 1 to 100 (default 50) and an opaque `cursor`. Order is creation time descending, then dependency ID descending. Archiving a task keeps its incident dependency records in the list. An authorized editor can explicitly remove those records while the project is editable.

GET graph returns `data.nodes` with `id`, `title` and `status`, and `data.edges` with `id`, `source` (prerequisite) and `target` (dependent). Nodes and edges are separately ordered by stable UUID. Archived nodes and their incident edges are excluded. Cancelled and completed tasks remain visible with their execution statuses. The graph permits up to 2,000 active nodes and 10,000 active edges. A larger graph returns 409 `GRAPH_TOO_LARGE` so callers never receive a partial graph.

Dependency listing and graph retrieval return `X-Project-Version` and `meta.project_version` from the same database snapshot as the result. Set `include_archived=true` to read an archived project through these two endpoints. The graph applies its usual node filtering to that archived project's last plan.

### Task impact analysis

`GET /api/v1/projects/{project_id}/tasks/{task_id}/impact` is a read-only analysis of the authorized active graph. Managers, contributors and viewers may call it. The request uses the normal session cookie. The path identifiers must be UUIDs. Archived projects, archived starting tasks, absent resources and tasks outside the requested project return 404 `RESOURCE_NOT_FOUND`.

A successful response returns `data.project_id`, `data.project_version`, `data.starting_task` with its ID, title and execution status, `data.downstream_count`, and `data.potentially_at_risk_count`. The `data.affected_tasks` array contains each reachable task once, in breadth-first discovery order. Each item contains `id`, `title`, `status`, `risk`, `dependency_distance` measured in edges, and `dependency_path` with the ID and title of each step, including the starting task and the affected task. Outgoing neighbor UUID order determines the representative path when multiple paths have the same shortest length. An isolated task returns zero counts and an empty array.

The risk value is `potential` for tasks with `todo` or `in_progress` status. Tasks with `blocked`, `completed` or `cancelled` status are `structural_only` and retain their execution status. Dependencies remain traversable through those tasks while they are active. The response includes assumptions and `data.schedule_assessment.status` is `not_assessed`. This read uses no delay or slack inputs. The backend returns `meta.project_version` and `X-Project-Version` for the analyzed snapshot. It performs no official plan writes or mutation auditing.

The impact endpoint shares the graph's 2,000-node and 10,000-edge limits. An oversized graph returns 409 `GRAPH_TOO_LARGE`. If all returned paths would contain more than 100,000 task-label entries in total, it returns 409 `IMPACT_TOO_LARGE` before generating the path payload. Invalid stored graph state returns 409 `INVALID_GRAPH_STATE`. These errors return the standard error envelope.

The following response was verified on a synthetic project containing Authentication → Checkout → Quality Assurance and an independent Marketing task.

```json
{
  "data": {
    "project_id": "0f48d9a0-176e-42e7-81b4-ff533a5fffde",
    "project_version": 1,
    "starting_task": {
      "id": "a1000000-0000-4000-8000-000000000001",
      "title": "Authentication",
      "status": "blocked"
    },
    "downstream_count": 2,
    "potentially_at_risk_count": 2,
    "affected_tasks": [
      {
        "id": "a1000000-0000-4000-8000-000000000002",
        "title": "Checkout",
        "status": "in_progress",
        "risk": "potential",
        "dependency_distance": 1,
        "dependency_path": [
          {"id": "a1000000-0000-4000-8000-000000000001", "title": "Authentication"},
          {"id": "a1000000-0000-4000-8000-000000000002", "title": "Checkout"}
        ]
      },
      {
        "id": "a1000000-0000-4000-8000-000000000003",
        "title": "Quality Assurance",
        "status": "todo",
        "risk": "potential",
        "dependency_distance": 2,
        "dependency_path": [
          {"id": "a1000000-0000-4000-8000-000000000001", "title": "Authentication"},
          {"id": "a1000000-0000-4000-8000-000000000002", "title": "Checkout"},
          {"id": "a1000000-0000-4000-8000-000000000003", "title": "Quality Assurance"}
        ]
      }
    ],
    "schedule_assessment": {"status": "not_assessed"},
    "assumptions": [
      "Dependency paths describe reachability in the active graph.",
      "Potential risk applies to downstream tasks with todo or in_progress status.",
      "Schedule assessment requires explicit, comparable delay and slack durations."
    ]
  },
  "meta": {"project_version": 1}
}
```

## 9. Document and evidence endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /projects/{project_id}/documents | Create project document |
| GET | /projects/{project_id}/documents | List permitted documents |
| GET | /projects/{project_id}/documents/{document_id} | Retrieve document |
| POST | /projects/{project_id}/documents/{document_id}/versions | Create document version |
| GET | /projects/{project_id}/documents/{document_id}/versions | Retrieve version history |
| GET | /projects/{project_id}/documents/{document_id}/versions/{version_id} | Retrieve specific version |
| DELETE | /projects/{project_id}/documents/{document_id} | Archive a note as a manager |
| POST | /projects/{project_id}/evidence/search | Search permitted current notes and GitHub issues |
| GET | /projects/{project_id}/evidence/capabilities | Discover configured retrieval modes and indexing permission |
| POST | /projects/{project_id}/documents/{document_id}/versions/{version_id}/embeddings | Index an authorized current note version for optional semantic search |

Validate access before returning document metadata, text, versions or excerpts.

The document endpoints accept and expose project notes entered as JSON with `title`, `content` and optional `source_type: "manual_note"`. Managers and contributors can create and append versions. Viewers can read and search. Only managers can archive. Project briefs and blocker reports continue through the planning endpoints. Note content supports 1–16,000 Unicode code points and must contain non-whitespace text. Note titles support up to 250 code points. The evidence routes limit request bodies to 200,000 bytes. File uploads and remote URL fetching are outside this interface.

Create returns 201 with document metadata and the current version identity. If an active note with the same title has exactly the same current content, it returns that note with 200. Append accepts `content` and integer `expected_version` and returns the new version with 201. Sending the current text returns the current version with 200. A conflicting edit returns 409 `DOCUMENT_VERSION_CONFLICT` with `current_version`. Archive preserves rows and returns 204. Subsequent document and historical version reads return 404. Evidence writes do not increment the official plan version.

Search accepts an optional `source_type` of `manual_note` or `github_issue`. Filtering selects keyword retrieval. A GitHub-only search without a current permit returns 403 `GITHUB_NOT_GRANTED`. Omit the filter for mixed keyword results, which exclude inaccessible GitHub records. GitHub sources require current access as described in [section 16](#16-github-issue-import). Search takes `q` (1–256 Unicode code points after trimming) and optional `limit` (1–20, default 10). The server accepts keywords separated by whitespace or punctuation, or an exact current document or version ID. Search text stays in the JSON body. Returns `{ "data": [...] }`, ordered by relevance, document creation time descending and document ID ascending. Each result includes document and version IDs, title, version number, project ID and an optional exact excerpt with offsets. An ID lookup alone returns provenance without offsets. No match returns an empty array. List and version history use `limit` and `cursor`. Evidence responses use `Cache-Control: no-store`.

The optional `mode` accepts `keyword` (default), `semantic`, or `hybrid`. `X-Evidence-Retrieval` identifies the mode used. Exact document and version ID lookups use the keyword path. If the runtime, optional schema, or current model index is unavailable, search uses keyword retrieval. Vector results carry the matching `chunk_id`, along with the same immutable version ID and original-text offsets. Scores are internal ranking signals.

The index endpoint accepts an empty request from a project manager or contributor. It returns `data` containing `document_version_id`, `chunks`, and `created` (201 for a new index, 200 for an existing one). An outdated version returns 409 `DOCUMENT_VERSION_CONFLICT`. An unconfigured, busy or failed runtime returns 503 `SEMANTIC_RETRIEVAL_UNAVAILABLE`. Indexing leaves official plan versions and reviewed proposal data untouched.

The capabilities response is `{"data":{"modes":["keyword"],"indexing":false}}` in the default profile. Semantic and hybrid appear when the embedding runtime is configured and its storage is provisioned. `indexing` additionally requires task-write role access to an unarchived project. The authenticated read performs no embedding calls. Search can still fall back to keyword when there are no current vectors or the runtime fails. Use the response header to identify the mode that actually supplied the results.

Referenced historical evidence must remain traceable.

MVP documents inherit project access. Recheck current project and source eligibility when returning evidence in plans, audit views and retries. References are immutable version IDs with optional zero-based original Unicode code-point ranges, start inclusive and end exclusive. Archival, retention and current permissions govern historical access.

## 10. AI planning endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /plans | Generate initial project plan proposal |
| POST | /updates | Analyze a blocker or project update |
| POST | /plans/retry | Retry planning using a preserved brief source |
| POST | /updates/retry | Retry or clarify analysis using a preserved blocker source |
| GET | /projects/{project_id}/planning-sources/{source_version_id} | Read the authorized original brief or report |

Planning responses expose any cited keyword evidence in `data.evidence` as references without copied excerpts. Draft and review endpoints resolve visible excerpts against the pinned originals with current authorization. If any supplied retrieved text changes materially between generation and draft persistence, the API returns 409 `PLANNING_EVIDENCE_CHANGED` with `source_version_id`. Retry that saved input to retrieve current evidence.

These routes require an active manager or contributor membership. Accept optional source_version_ids scoped to the project. Preserve the exact authorized brief or blocker report before outbound processing. Require Idempotency-Key for these AI operations, with retry semantics in §22. A plan generation response contains a draft for inspection and explicit submission.

Briefs and reports accept up to 16,000 characters and 19 distinct selected source IDs. The source response returns `data.source_version_id`, `project_id`, `kind` and exact `content`, including leading and trailing whitespace. The preserved source stays available to permitted planners after project archive. Planning actions on archived projects return `PROJECT_ARCHIVED`. The original input endpoint is limited to project briefs and blocker reports.

### Example plan request

```json
{
  "project_id": "11111111-1111-4111-8111-111111111111",
  "brief": "Build an e-commerce application with authentication, checkout and testing.",
  "source_version_ids": []
}
```

### Example plan response

```json
{
  "data": {
    "status": "draft",
    "intent": "project_plan",
    "proposal_id": "88888888-8888-4888-8888-888888888888",
    "state": "draft",
    "base_version": 4,
    "source_version_id": "99999999-9999-4999-8999-999999999999"
  }
}
```

Return HTTP 201 when a proposal is successfully created.

The generated plan remains a proposal until approved.

On provider failure return HTTP 503 AI_PROVIDER_UNAVAILABLE with the authorized source_version_id in error.details when the original was saved. Use POST /plans/retry or POST /updates/retry with the original source_version_id and a new Idempotency-Key for a deliberate retry of a failed run. Recheck source and project access and reuse the stored original. For manual fallback, open the preserved input and use authorized task/dependency editing or create a manual draft through §12. None of these actions applies an AI proposal.

A retry body requires `source_version_id`. It can replace `source_version_ids`. Blocker retries also accept `task_id`, `reported_delay` and `create_proposal` overrides. Omitted fields retain the previous attempt's values. A matching key replays the original generation status and response. Read `GET /plans/{proposal_id}` for the proposal's current state. Retrying a successful source with a fresh key returns HTTP 409 `PLANNING_ALREADY_COMPLETED`.

Planning and retry requests also accept an optional `evidence_mode` of `keyword`, `semantic` or `hybrid`. The requested mode participates in idempotency checks and is retained across retries unless explicitly changed. When omitted, the backend retains its configured default for new inputs and compatibility with existing receipts. The planner uses keyword fallback when optional retrieval is unavailable. `data.evidence_mode` reports the delivered mode. These endpoints use the offline mock planning provider.

Invalid structured output returns HTTP 422 `INVALID_AI_OUTPUT`. Unknown or restricted evidence returns `INVALID_SOURCE_REFERENCE`. Invalid task references, unsupported operations and circular dependencies return HTTP 422 with their corresponding validation codes and the saved original reference. An edit during generation returns HTTP 409 `VERSION_CONFLICT` with the authorized current version and saved source reference. Retry that source to analyze the current plan. Use linked proposal refresh when an edit makes an existing draft or review stale.

## 11. Blocker reporting and impact analysis

### Endpoint

POST /updates

### Example request

```json
{
  "project_id": "11111111-1111-4111-8111-111111111111",
  "task_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  "note": "Authentication is delayed by three calendar days because OAuth integration is incomplete.",
  "reported_delay": {"value": 3, "unit": "calendar_days", "source": "user_reported"},
  "source_version_ids": [],
  "create_proposal": true
}
```

Omit task_id to resolve the reference from natural language. Optional reported_delay carries a positive integer value, unit (calendar_days, working_days or minutes) and source. Explicit values use user_reported. Values extracted from the preserved report use extracted_from_report. If the unit cannot be determined, preserve the wording and report uncertainty. Dates are conditional on approved calendar rules.

### Example response

```json
{
  "data": {
    "status": "draft",
    "intent": "blocker_report",
    "event_type": "delay",
    "reason": "OAuth integration is incomplete.",
    "schedule_assessment": "not_assessed",
    "proposal_id": "88888888-8888-4888-8888-888888888888",
    "base_version": 4,
    "blocked_task": {
      "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
      "title": "Authentication",
      "reported_delay": {"value": 3, "unit": "calendar_days", "source": "user_reported"}
    },
    "affected_tasks": [
      {
        "id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
        "title": "Checkout",
        "risk": "potential",
        "dependency_path": [
          {"id":"aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa","title":"Authentication"},
          {"id":"bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb","title":"Checkout"}
        ]
      },
      {
        "id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
        "title": "Quality Assurance",
        "risk": "potential",
        "dependency_path": [
          {"id":"aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa","title":"Authentication"},
          {"id":"bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb","title":"Checkout"},
          {"id":"cccccccc-cccc-4ccc-8ccc-cccccccccccc","title":"Quality Assurance"}
        ]
      }
    ],
    "source_version_id": "99999999-9999-4999-8999-999999999999",
    "state": "draft"
  }
}
```

The example is HTTP 201 because it creates a draft. With create_proposal false, return HTTP 200 with the analysis and original source reference only. Return HTTP 200 with outcome status clarification_required, authorized candidates and the preserved source_version_id when the task is ambiguous. Resolve by calling POST /updates/retry with that source version, the selected authorized task_id, and a new idempotency key. Dependency paths always use stable task IDs with display labels.

Blocker results use `status` values `draft`, `analysis` or `clarification_required`. The response includes the recognized `event_type`, optional verbatim reason, blocked task and reported delay when available, affected tasks with dependency paths, and an unassessed schedule. Each path segment has `id` and `title`, matching the existing graph impact API.

### Ambiguous task response

```json
{
  "data": {
    "status": "clarification_required",
    "source_version_id": "99999999-9999-4999-8999-999999999999",
    "message": "Select the affected task and describe what is blocked or delayed.",
    "candidates": [
      {
        "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        "title": "User Authentication"
      },
      {
        "id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
        "title": "Admin Authentication"
      }
    ]
  }
}
```

Clarification must not apply project changes.

Persist original blocker input when AI processing fails, and return its authorized source reference for retry or manual review.

## 12. Proposal management endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /projects/{project_id}/proposals | List authorized proposals, optionally filtered by state |
| GET | /projects/{project_id}/proposals/{proposal_id}/review | Read the proposal, comparison and permitted decision in one project-scoped snapshot |
| POST | /projects/{project_id}/proposals | Create a manual draft |
| GET | /plans/{proposal_id} | Retrieve proposal |
| GET | /plans/{proposal_id}/diff | Retrieve reviewed or draft differences and evidence |
| PATCH | /plans/{proposal_id} | Correct draft or invalid pre-review payload |
| POST | /plans/{proposal_id}/validate | Validate an editable payload against current project and evidence |
| POST | /plans/{proposal_id}/submit | Submit a validated proposal and freeze the reviewed payload |
| POST | /plans/{proposal_id}/approve | Approve a proposal in review |
| POST | /plans/{proposal_id}/reject | Reject a proposal in review |
| POST | /plans/{proposal_id}/request-changes | Record the manager's reason and close this revision as changes_requested |
| POST | /plans/{proposal_id}/revisions | Create a linked draft successor to a proposal with changes requested |
| POST | /plans/{proposal_id}/refresh | Create a linked draft successor to a stale proposal against the current version |

Use state for lifecycle values draft, validated, in_review, applied, invalid, rejected, stale and changes_requested. Authorized managers or contributors create, validate, edit eligible drafts and submit. An edit to a validated pre-review proposal returns it to draft. Only authorized managers decide proposals in review. A request for changes takes a nonblank reason. A revision accepts corrected changes and evidence; refresh derives a new draft from the preserved input and current project context. Both create a new ID and predecessor_proposal_id, and require validation, submission and a fresh manager decision. Reviewed payload and source references remain immutable. An invalid reviewed revision cannot be edited in place; its input can seed a new, linked manual draft through the project proposals endpoint.

Return 201 for a new draft or successor, and 200 for successful state transitions. Require Idempotency-Key on draft creation, revision, refresh and submit. An authorized replay returns the existing outcome; incompatible repeated terminal decisions return 409 PROPOSAL_ALREADY_REVIEWED. Use 409 INVALID_PROPOSAL_STATE for other illegal transitions and 409 STALE_PROPOSAL for a pending stale revision. These operations leave the official project plan version unchanged except for approval.

### Draft and review submission policy

Managers can inspect and manage proposals in their projects. Contributors can manage their own proposals and read other proposals that have entered review in the project. Proposal access is limited to managers and contributors. Draft creation accepts `proposal_type`, `title`, `summary`, `schema_version: 1`, `operations` and optional `sources`. Use `predecessor_proposal_id` to correct an invalid revision that has already entered review. Alternatively submit `{"fixture":"authentication_blocker","task_id":"<uuid>"}` to create a synthetic blocker draft and its pinned source together.

Operations use the `operation` discriminator. `create_task` takes `temporary_id` and a `task` payload. `update_task` takes `task_id` and `changes`. `archive_task` takes `task_id`. `add_dependency` takes `prerequisite_task_id` and `dependent_task_id` as UUIDs or reserved `temp:<name>` identifiers. `remove_dependency` takes a stored `dependency_id`. Patches can replace fields of the editable draft, including the operation and source lists. A revision takes the full corrected manual payload. Refresh uses the predecessor's preserved payload and sources. Synthetic blocker creation accepts no client-generated risk or impact values.

Source input uses `document_version_id`, optional `is_required`, and optional paired `excerpt_start` and `excerpt_end` offsets. Validation returns the proposal with `state: invalid` and structured issue codes for a semantic validation failure. Malformed operations and invalid evidence links are request errors. The server captures the project version and derives stale state from it. A stale diff exposes only its saved historical comparison, if one exists, and labels it as historical. A valid submission freezes the comparison, payload and source links. Idempotency replays return the same proposal resource with current authorized visibility.

Visible source entries include `source_type` and `is_synthetic` for the review interface. They retain the exact document version ID and any permitted excerpt. An unavailable source contributes to the required-evidence count where applicable. A pinned whole version without offsets has no excerpt in this interface.

Supported transitions are draft to validated or invalid, editable invalid or validated to draft on correction, and validated to in_review after revalidation. Submission can return an invalid outcome if an assignment or required source is no longer available. Pending drafts and reviews based on an older project version are stale. `refresh` creates a linked draft from a stale predecessor, carries the latest permitted source versions and clears excerpt offsets when the text has changed. `revisions` accepts a corrected payload from a `changes_requested` predecessor. A reviewed invalid predecessor can also be linked through manual creation. Each successor needs its own validation, submission and decision.

The proposal type vocabulary includes `initial_project_plan`, `task_update`, `blocker_impact`, `dependency_change`, and `schedule_adjustment`. Schedule adjustment returns `UNSUPPORTED_SCHEDULE_ADJUSTMENT` during validation. Manual task creation and updates accept the existing explicit scheduling fields. A blocker-impact draft requires one proposed status change to blocked and a required source. The diff shows this change separately from its deterministic impact and scheduling uncertainty.

Proposal lists use `limit` and `cursor` with an optional `state` filter. The response includes `meta.project_version`. Use one 1–128-character `Idempotency-Key` consisting of letters, digits, dots, underscores, colons or hyphens. Missing or malformed keys return 422. A concurrent duplicate in flight returns 409 `REQUEST_IN_PROGRESS`. A completed key with a different canonical payload or target returns 409 `IDEMPOTENCY_KEY_CONFLICT`.

Proposal summaries and details include `author_name`, the display name of the proposal author. The project-scoped review response returns `data.proposal`, `data.diff` and nullable `data.review_decision`. The proposal and comparison share one authorized database snapshot. The manager and proposal author can read the decision and reason. Other contributors retain their existing visibility of proposals that entered review. React reads this endpoint for the review comparison and decision controls.

The live synthetic smoke test submitted an `in_review` proposal at `base_version: 7`. Its pinned source version was `ac0c0b84-f394-4b75-a1ff-3acf100d2f3f` for the synthetic authentication blocker note. The `update_task` diff showed Authentication moving from `todo` to proposed `blocked`, with paths Authentication → Checkout and Authentication → Checkout → Quality Assurance. Scheduling was `not_assessed`. The official task remained `todo`, project version remained 7, and both dependencies were retained.

## 13. Approval contract

### Endpoint

POST /plans/{proposal_id}/approve

### Request

Send `X-Expected-Project-Version` with the reviewed plan version. Omit the body or send an empty JSON object. The authenticated actor, persisted proposal and scoped project determine the changes and reviewer. Approval returns HTTP 200 and `X-Project-Version` with the applied version.

### Successful response from the synthetic walkthrough

```json
{
  "data": {
    "proposal_id": "050ef253-9314-4da6-8915-94d37ff95a20",
    "state": "applied",
    "previous_version": 7,
    "project_version": 8,
    "audit_event_id": "0f603f62-373e-4621-99c6-8323edc63d71",
    "review_decision": {
      "id": "f64f349d-baf0-42b1-a6d9-fde1189bbd04",
      "proposal_id": "050ef253-9314-4da6-8915-94d37ff95a20",
      "decided_by": "2d42a831-25c9-4095-b641-9a285c7aeaa7",
      "decision": "approved",
      "reason": null,
      "reviewed_project_version": 7,
      "created_at": "2026-12-21T08:23:25.889074Z"
    },
    "resolved_task_ids": {}
  },
  "meta": { "project_version": 8 }
}
```

### Approval rules

- Managers and active workspace administrators can decide proposals. Browser writes use the established session and CSRF checks. The transaction locks the workspace, project and proposal in that order and rechecks current permissions.
- The project version and reviewed base must agree. A stale base returns `STALE_PROPOSAL`. For a current review, an incorrect expected version returns `VERSION_CONFLICT`.
- Approval applies `create_task`, `update_task`, `archive_task`, `add_dependency` and `remove_dependency`. It resolves temporary IDs into the UUIDs shown in `resolved_task_ids`. Combined graph and assignment revalidation occurs before official writes.
- Task and dependency changes, one version increment, the decision, applied state and audit event commit together. An unchanged proposal returns 409 `NO_MEANINGFUL_PROPOSAL_CHANGES` and remains in review. A failed operation revalidation returns 409 `INVALID_PROPOSAL_OPERATIONS` with safe issue codes. The original comparison and payload remain historical.
- Unavailable required evidence returns 409 `REQUIRED_EVIDENCE_UNAVAILABLE`. Changed pins or newer required sources with different text return 409 `PROPOSAL_EVIDENCE_CHANGED` and close the review as stale. Identical source text is immaterial. Reviews submitted before evidence snapshots were introduced require refresh and fresh review.
- The decision and its linked audit event form the review receipt. A retry must match proposal, reviewer, decision and canonical input. Approval compares the original request version and rechecks access to the pinned evidence. A newer source version alone does not invalidate a completed receipt. Replay returns the same response and historical applied version, even after later plan writes. Clients can identify an identical outcome by the unchanged decision and audit IDs. Review actions use proposal-scoped receipts and require no `Idempotency-Key` header.
- A request that differs from an existing terminal decision returns 409 `PROPOSAL_ALREADY_REVIEWED`. Pending stale or invalid transitions are recorded with an audit event under the review locks before official changes are staged.
- The native review confirmation sends the frozen base version as the precondition. If the response is interrupted, it retries the same decision and precondition. The interface announces success once the API confirms the receipt and its applied project version.

### Stale proposal response

HTTP 409 Conflict.

```json
{
  "error": {
    "code": "STALE_PROPOSAL",
    "message": "Conflict",
    "details": {
      "proposal_base_version": 8,
      "current_project_version": 9
    }
  }
}
```

## 14. Rejection contract

### Endpoint

POST /plans/{proposal_id}/reject

### Request

```json
{
  "reason": "Available scheduling information is insufficient."
}
```

Rejection and requests for changes both require a trimmed reason of 1–5,000 characters. A new decision requires an `in_review` proposal with a base that still matches the locked current version. These decisions use the server-side version and leave the plan unchanged. The response includes the original proposal with its terminal state, `review_decision`, `audit_event_id` and the current `meta.project_version`.

Equivalent retries by the same authorized reviewer return the original decision and audit IDs. Rejection uses `rejected`. The route `POST /plans/{proposal_id}/request-changes` uses `changes_requested`. An eligible author or manager can send the corrected draft payload, including `operations` and `sources`, to `POST /plans/{proposal_id}/revisions`. The linked draft has a new ID and a fresh review lifecycle.

## 15. Dashboard and reporting endpoints

| Method | Endpoint | Purpose | Release |
|---|---|---|---|
| GET | /projects/{project_id}/dashboard | Project overview | MVP |
| GET | /projects/{project_id}/risk | Dependency and risk overview | MVP |
| GET | /projects/{project_id}/audit | Authorized audit history | MVP |
| POST | /projects/{project_id}/questions | Evidence-backed project Q&A | Enhanced |
| POST | /projects/{project_id}/reports | Generate the current report on demand | Enhanced |
| GET | /projects/{project_id}/reports | Read the current report | Enhanced |

The aggregate `GET /projects/{project_id}/risk` entry is planned and currently has no registered route. The frontend shell does not call it. Use the existing `GET /projects/{project_id}/tasks/{task_id}/impact` for task-scoped impact when that workflow is authorized.

### Read-only project intelligence (4.3)

Use the standard `/api/v1` prefix, authenticated session, active project and current membership. Both POST routes require the normal CSRF token and allowed browser origin. Successful responses return 200 with a single `data` object and `Cache-Control: no-store`. Each includes `project_id`, `project_version`, `as_of`, `schedule: "not_assessed"`, `impacts`, `activity` and `evidence`. There is no persistence or history of these responses.

- **Reports** take no parameters or request body. Both methods return the same shape. `statuses` maps `todo`, `in_progress`, `blocked`, `completed` and `cancelled` to non-archived task counts. `blockers` lists up to 20 blocked tasks. `downstream_count` excludes blocker roots. `potential_count` counts reachable to-do and in-progress tasks. `in_review` counts visible proposals in review at this version, or null for viewers. `notes` counts active manual notes. `issues` is null without a current permit, otherwise it contains `open`, `closed`, nullable `synced_at` and `has_more` for the last sync.
- **Questions** accept only `{"question":"What happens if Authentication remains blocked?"}` with a nonblank string of 1–256 code points. The answer echoes the question and returns `interpretation: "offline_mock"`, `kind` (blocked, impact, why, github, evidence, reviews, changes or unclear), `outcome` (answered, clarify, insufficient or restricted), `explanation`, `tasks` and nullable `downstream_count`. Review or audit questions outside the role return restricted without values. Unsupported or ambiguous inputs request clarification.
- **Details** use task IDs, titles and statuses. Each impact has a task, a path of ID/title pairs and a risk of `potential` or `structural_only`. Up to 20 paths and 2,000 total path entries are shown. Use the task impact endpoint for more detail. Up to five evidence matches follow the existing search contract, including immutable version IDs, exact excerpt ranges and authorized GitHub metadata. Reopen with the exact document version endpoint.
- **Activity** is null outside manager reports and manager change answers. Otherwise it groups allowed audit actions by `action` with `count` and `latest` over the seven days ending at `as_of`. Reports include `week_start`. No event payload, reviewer text or actor detail is returned.

Standard errors include 401 for session expiry, 403 for CSRF, 404 for hidden or archived projects, 409 for invalid or oversized graphs, 413 for oversized requests and 422 for invalid questions. Offline interpretation can return 502 `INVALID_QUESTION_INTERPRETATION`, 503 `QUESTION_UNAVAILABLE` or 504 `QUESTION_TIMEOUT`. Retry by resubmitting. Missing GitHub access removes issue evidence and counts. It does not prevent an authorized graph answer.

Project audit history is manager-only and remains available for archived projects. `GET /api/v1/projects/{project_id}/audit` includes manual project and task changes, membership-driven task unassignment, dependency changes, and proposal lifecycle events. Dependency events identify the edge and include its endpoints and creation timestamp in the applicable before or after state. Proposal events expose lifecycle state, base version, predecessor and issue count where applicable. The official project version remains the same before and after proposal-only events. Filter by `action`, `actor_id`, `from` and `to` with bounded cursor pagination. The API returns actor, workspace and project IDs, safe before-and-after values, both project versions, timestamp and correlation identifier.

Review events include `proposal_id` and `decision_id`, and a `review_reason` when supplied. `proposal.applied` includes the affected entities, operation indexes, and safe official before-and-after values in `operations`. Applied audit history excludes source text. An optional `proposal_id` filter matches the scoped proposal reference, including older proposal lifecycle events whose entity ID was the proposal ID. It combines with the existing action, actor and date filters.

## 16. GitHub issue import

Use `/api/v1/projects/{project_id}/integrations/github` on an active project. All endpoints require an active session. Every non-GET requires the standard browser origin and CSRF token. Responses are non-cacheable JSON under `data`. GitHub identifiers and issue numbers are decimal strings. Internal resource identifiers are UUIDs except for numeric sync run IDs. All operations except the availability check also require an explicit operator grant for the workspace, project, repository and local user.

| Method and suffix | Authorized caller and input | Successful result (200) |
| --- | --- | --- |
| GET base | Project member | Status with `available`, `simulated`, `repository`, `repository_id`, `connection_id`, `connected_at`, `can_configure`, `can_import` and nullable `last_sync` for this connection generation. Unavailable hides repository data. Only the offline test factory marks its data as simulated. Verification checks current access separately. |
| POST /verify | Manager, `{"repository_id":"77"}` | Status after checking metadata and issue access. No local write. |
| PUT /connection | Workspace administrator, same body | Verified status. Connecting the same binding again is idempotent. |
| DELETE /connection/{connection_id} | Workspace administrator | Disconnected status. Retains snapshots but blocks reads. |
| POST /imports | Manager, `{"connection_id":"<uuid>","request_id":"<uuid>","page":1}` | Receipt with those fields and `scanned`, `imported`, `skipped`, `next_page`, `imported_at`. Pages 1–1000, default 1. Up to two 25-entry pages, newest created first. Pull requests and duplicates count as skipped. A full batch may offer another page that returns no issues. |
| GET /issues | Granted member, optional `state=open\|closed`, `limit` 1–100 (default 50), `cursor` | Array of `id`, `number`, `title`, `state`, `imported_at`. Continue with `meta.next_cursor` and unchanged filters. |
| GET /issues/{issue_id} | Granted member, local issue UUID | Summary plus `repository`, `repository_id`, `external_id`, `source_url`, nullable `body`, string arrays `labels` and `assignees`, source `created_at` and `updated_at`. |
| POST /sync | Manager, `{"connection_id":"<uuid>","request_id":"<uuid>"}` | Receipt with both UUIDs, integer `id`, `synced_at`, `scanned`, `imported`, `updated`, `unchanged` and boolean `has_more`. Scanned includes skipped pull requests. |
| GET /sync | Granted member, optional positive `before` run ID | Up to 20 project receipts, newest ID first, excluding the boundary. |
| GET /issues/{issue_id}/versions | Granted member, optional positive `before` version number | Up to 10 saved details with `version`, `document_version_id` and `captured_at`, descending and excluding the boundary. |

For sync, retry the same UUID pair as the same actor after a lost response. Use a fresh request UUID for each continuation. A full batch of 50 raw entries can set `has_more` even when the next batch contains only previously seen issues. On 409 `GITHUB_SYNC_CONFLICT`, reload the latest receipt before resuming. A full final page at the 1,000-page cap fails with 502 `GITHUB_PAGE_LIMIT`. Failed batches commit no cursor or partial counts.

Authorized issue search results include `source_type: "github_issue"`. Search results and exact version inspection can include a `github` object with `repository`, `repository_id`, `external_id`, `number`, `title`, `state`, `source_url` and `updated_at`. Use the pinned version UUID for inspection. The source URL points to GitHub's current issue. The note write API cannot create or edit this source type.

Replay the same request UUID, connection generation and page to recover a lost receipt. A fresh UUID requests another manual import. These operations never update the official plan version. Imported text is data only.

The standard error envelope carries a stable code. Expect 401 for expired sessions, 403 for CSRF, role, grant or upstream access denial, 404 for inaccessible projects or unknown snapshots, 409 for stale bindings, disconnected projects, identity or replay conflicts, 422 for invalid inputs, 429 for throttling (optional `details.retry_after` seconds), 502 for invalid provider data, 503 for unavailability and 504 for timeouts. No provider response bodies or credentials are returned.

## 17. Response conventions

Use consistent response envelopes for ordinary JSON endpoints:

```json
{
  "data": {},
  "meta": {}
}
```

Use structured errors:

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable explanation",
    "details": {}
  }
}
```

Do not expose internal stack traces, database connection information or confidential payloads.

The backend foundation returns `X-Correlation-ID` on responses, including handled errors. The backend generates the identifier and includes it in the corresponding structured operational log. Request validation errors return HTTP 422 with `VALIDATION_ERROR` and an error count, without echoing rejected values. Unexpected request failures return HTTP 500 with `INTERNAL_ERROR` and a generic message.

Health-check endpoints and standard protocol responses may use explicitly documented alternative formats.

## 18. HTTP status codes

| Status | Meaning |
|---|---|
| 200 | Successful retrieval or operation |
| 201 | New resource created |
| 202 | Background operation accepted |
| 204 | Successful operation without response body |
| 400 | Invalid business operation |
| 401 | Authentication required |
| 403 | Forbidden operation on an accessible resource |
| 404 | Resource not found or intentionally concealed |
| 409 | State, dependency or version conflict |
| 422 | Request validation failed |
| 429 | Rate limit exceeded |
| 500 | Unexpected internal error |
| 503 | Required service temporarily unavailable |

Define precise route-level status codes during implementation.

Do not reveal resource existence across unauthorized workspace boundaries.

## 19. Error codes

Support consistent application-level error identifiers:

- AUTHENTICATION_REQUIRED.
- ACCESS_DENIED.
- RESOURCE_NOT_FOUND.
- VALIDATION_ERROR.
- INVALID_TASK_REFERENCE.
- INVALID_SOURCE_REFERENCE.
- DUPLICATE_DEPENDENCY.
- CIRCULAR_DEPENDENCY.
- SELF_DEPENDENCY (422).
- GRAPH_TOO_LARGE (409 for an active graph exceeding the retrieval limit).
- IMPACT_TOO_LARGE (409 for explanation paths exceeding the response limit).
- INVALID_GRAPH_STATE (409 for invalid dependency graph data).
- MISSING_PROJECT_VERSION / INVALID_PROJECT_VERSION (422).
- VERSION_CONFLICT (409 for an official write against the wrong version).
- LAST_WORKSPACE_ADMIN (409).
- REQUIRED_EVIDENCE_UNAVAILABLE (409 for an authorized caller, with redacted details).
- IDEMPOTENCY_KEY_CONFLICT / REQUEST_IN_PROGRESS (409).
- STALE_PROPOSAL.
- INVALID_PROPOSAL_STATE.
- PROPOSAL_ALREADY_REVIEWED.
- AI_PROVIDER_UNAVAILABLE.
- INSUFFICIENT_EVIDENCE.
- RATE_LIMIT_EXCEEDED.

Treat clarification as an explicit workflow outcome rather than an internal server error.

## 20. Pagination and filtering

List endpoints must support bounded pagination.

Proposed parameters:

- limit.
- cursor.
- status.
- priority.
- assigned_to.
- sort.

Use deterministic ordering and enforce a maximum page size.

Filters must not bypass authorization or expose inaccessible resources.

## 21. API security

- Authenticate every protected request.
- Enforce workspace and resource ownership.
- Apply role-based permissions.
- Validate UUID identifiers and request payloads.
- Restrict cross-origin requests.
- Apply CSRF protection to state-changing requests authenticated by the browser session cookie.
- Implement appropriate rate limits.
- Enforce maximum payload sizes.
- Protect sensitive AI and integration endpoints.
- Avoid sensitive information in logs and error messages.

## 22. Concurrency and idempotency

Send X-Expected-Project-Version on every write to an existing official plan, including project metadata/lifecycle, task/assignment and dependency changes, and proposal approval. The value is one positive decimal integer within signed BIGINT range. Return HTTP 422 with MISSING_PROJECT_VERSION when absent or INVALID_PROJECT_VERSION when malformed or out of range. After authorization, return HTTP 409 VERSION_CONFLICT when a manual write or supplied precondition fails, or STALE_PROPOSAL when a pending proposal's review base is stale. A UI treats only STALE_PROPOSAL as a stale proposal outcome.

All applicable writes lock the same project boundary, recheck permissions and validate against current data. While locked, repeat graph cycle checks and ensure assignment eligibility. A successful versioned transaction increments the counter once. State-only review actions, ordinary documents and reads do not increment it.

Manual writes validate the supplied version even for a no-op. An unchanged PATCH or repeated archive with the current version preserves the version, modification timestamp and audit rows. Version conflicts expose the current version only after authorization. Manual project and task writes acquire the workspace row before the project row, matching membership-driven assignment cleanup.

For designated operations, accept Idempotency-Key scoped to authenticated actor, workspace, project and operation. Reserve the key before provider execution and store a canonical request fingerprint and safe outcome with source/proposal references. Matching completed calls replay the outcome after current authorization checks. Concurrent in-flight duplicates return HTTP 409 REQUEST_IN_PROGRESS. Reusing a key with a different request returns HTTP 409 IDEMPOTENCY_KEY_CONFLICT. An explicit retry of a failed or ambiguous AI attempt uses its original source reference and a fresh key; it reuses that source. Do not deduplicate unrelated requests based solely on similar text.

Planning reservations use a 45-second provider deadline and a two-minute expiry. An expired reservation replays a safe provider-unavailable outcome without re-executing the provider. An explicit retry uses a fresh key. Draft creation and completion of the request receipt commit together.

### Workflow execution (4.4)

The existing planning and retry POSTs, reports and questions run the [local graph](AGENT_ORCHESTRATION.md). An optional `X-Orchestrix-Workflow` response header contains compact JSON. The original response body and status remain authoritative. A replay has its own correlation ID and measured lookup. The frontend ignores absent, mismatched or malformed telemetry.

| Field | Contract |
|---|---|
| `correlation_id` | Request UUID, never a credential or a resume key |
| `route` | `brief`, `blocker`, `question` or `report` |
| `provider` | `offline_mock` for interpretation or `deterministic` for reports |
| `ms` | Elapsed graph time in milliseconds |
| `events` | At most 20 entries in start order. Each has an allowlisted `tool`, `status` of `ok`, `attention` or `failed`, elapsed `ms` and an optional nonnegative `count`. Nested durations overlap. |

Responses use `no-store`. Selected provider errors include count-free execution events. Access denials omit the header. Citation data stays in authorized result bodies and version endpoints.

Retry requires the same actor, original source and operation family. An unrelated actor receives 404. An out-of-list candidate returns 422. A stale clarification returns 409 `VERSION_CONFLICT` and requires fresh input. After eight total attempts for one original, 409 `PLANNING_RETRY_LIMIT` requires manual review or new input. A 504 `WORKFLOW_TIMEOUT` can mean an uncertain delivery. Replay the same request and key first. While reserved it returns 409 `REQUEST_IN_PROGRESS`. An expired reservation returns a safe failure with the source ID for a deliberate retry.

For approval, match proposal, authenticated reviewer and original version precondition on repeat. After reauthorizing the caller and rechecking current source access, an identical authorized retry returns the original applied version and audit event. The original precondition may be older than the current project version. Never apply it again or replay restricted evidence.

## 23. Operational endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /health | Application liveness |
| GET | /ready | Application readiness |

These paths are at the root, outside `/api/v1`. `/health` checks process liveness. `/ready` returns HTTP 200 with `status: ready` and `application` and `database` checks after startup and a successful PostgreSQL `SELECT 1`. It returns HTTP 503 with `SERVICE_UNAVAILABLE` when startup or PostgreSQL connectivity is unavailable. The database probe has a three-second request deadline. Optional AI providers are outside standard readiness.

Operational endpoints must not expose credentials, private documents or internal configuration.

## 24. API documentation requirements

During implementation, every endpoint must define:

- HTTP method and route.
- Authentication requirements.
- Required permissions.
- Request schema.
- Response schema.
- Status codes.
- Error conditions.
- Validation rules.
- Example payloads.
- Concurrency behavior where applicable.

Maintain the OpenAPI specification alongside the implemented FastAPI routes.

## 25. API acceptance criteria

- API routes follow documented contracts.
- Invalid payloads are rejected.
- Unauthorized requests cannot access protected information.
- Project and task data remains workspace-scoped.
- Dependency conflicts are handled correctly.
- AI-generated proposals cannot bypass human approval.
- Duplicate approvals do not repeat project changes.
- Stale changes return a conflict.
- All critical endpoints have automated integration tests.
- API documentation accurately reflects implementation.

---

## SaaS extensions

All routes below are under `/api/v1/beta`. Require an active verified session. Disabled mode returns 404. Existing CSRF and exact-origin checks cover writes. Responses use the existing error envelope.

| Route | Scope and contract |
| --- | --- |
| GET /inbox | Own pending invitations and the separate platform-read flag |
| POST /spaces/{space}/invite or /cancel | Workspace administrator. Body contains email and role. Returns 204 without confirming registration. |
| POST /join/{invite_id} | Matching verified recipient. Send an empty JSON object. Returns 204 once. |
| DELETE /account or /spaces/{space} | JSON password confirmation or `{ "google": true }` with a fresh session-bound proof. Space closure also requires workspace administrator. Returns 204. See [retention](SECURITY.md#controlled-saas-boundary). |
| GET /analytics?days=30 | Platform grant required. Adding `space` selects only that workspace and requires its administrator. Days must be 7, 30 or 90. [Measurements](SAAS_BETA.md#measurement-dictionary-v1) |
| POST /spaces/{space}/pilot | Current member. Send consent=true, UUID key, task category, rating 1-5, and manual and assisted objects each with seconds, correct and corrections. Returns 204. Same actor, workspace and key deduplicate. |

Conflict codes include BETA_FULL, MEMBERS_LIMIT, WORKSPACES_LIMIT, PROJECTS_LIMIT, TASKS_LIMIT and EVIDENCE_LIMIT. The original project write version and approval policies still apply.
