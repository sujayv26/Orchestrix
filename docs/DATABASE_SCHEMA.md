# Orchestrix — Database Schema

## 1. Database overview

Orchestrix uses PostgreSQL as the primary relational database.

The database stores authorized users, workspaces, projects, tasks, dependency relationships, source documents, AI-generated proposals, approval decisions and audit history.

PostgreSQL is the authoritative source of committed project information.

SQLAlchemy will manage application persistence, Alembic will manage schema migrations, and pgvector may be added through an optional semantic-retrieval migration.

## 2. Database design principles

- Use UUIDs for primary entity identifiers.
- Maintain referential integrity using foreign keys.
- Enforce workspace and project isolation.
- Normalize core relational data.
- Use JSONB for structured proposal payloads and appropriate metadata.
- Store timestamps using timezone-aware PostgreSQL timestamp types.
- Use UTC for persisted timestamps.
- Preserve immutable source versions and structured project change history. Full reconstruction of arbitrary project snapshots is outside the MVP.
- Apply transactional consistency to critical operations.
- Index frequently queried relationships.
- Never store plaintext passwords or application secrets.
- Avoid storing embeddings before selecting an embedding model and dimension.

## 3. Database conventions

| Item | Convention |
|---|---|
| Table names | snake_case, plural |
| Column names | snake_case |
| Primary keys | UUID |
| Foreign keys | entity_id |
| Timestamps | TIMESTAMPTZ |
| Boolean values | BOOLEAN |
| Structured proposal payloads | JSONB |
| Project version | BIGINT |
| Text information | TEXT |

Use explicitly named database constraints and indexes.

## 4. Core database tables

### 4.1 users

Stores application user identities.

| Column | Type | Constraints |
|---|---|---|
| id | UUID | Primary key |
| full_name | VARCHAR(150) | Not null |
| email | VARCHAR(255) | Not null, unique, lowercase and trimmed |
| password_hash | TEXT | Nullable for identities without local credentials. Present values must have the Argon2id prefix. |
| auth_provider | VARCHAR(50) | Nullable |
| external_subject | TEXT | Nullable |
| is_active | BOOLEAN | NOT NULL, Default true |
| created_at | TIMESTAMPTZ | Not null |
| updated_at | TIMESTAMPTZ | Not null |

Provider and external subject are either both absent or both populated. The pair is unique when populated.

Local email and password authentication uses Argon2id and server-managed opaque sessions. The identity service lowercases and trims ASCII email addresses. PostgreSQL enforces normalized uniqueness. An identity with a null hash is ineligible for local sign-in. Seed identities have null hashes. Provider fields reserve space for future integrations.

#### Authentication sessions

Revision `20261231_0011` adds email proof. The `email_challenges` key combines a digest of the normalized address with its purpose. The row holds the random code digest, expiry and optional recovery user reference. Expired rows are removed on subsequent issuance. `verified_emails` records user ID, address and verification time in the same transaction as account creation. Recovery requires the recorded and current addresses to match. Legacy and synthetic identities receive no inferred verification. A downgrade drops both tables and loses verification history. Prefer a forward fix or restore from a protected backup before re-enabling email access.

Revision `20261220_0002` adds `auth_sessions` with a UUID key, restrictive user foreign key, unique 32-byte token digest, UTC creation and activity timestamps, fixed expiration and optional revocation timestamp and reason. The user and expiration indexes support session management. Session tokens remain in the browser cookie. Downgrading this revision removes sessions and requires a fresh login after upgrading.

### 4.2 workspaces

Stores isolated organizational environments.

| Column | Type | Constraints |
|---|---|---|
| id | UUID | Primary key |
| name | VARCHAR(150) | Not null |
| description | TEXT | Nullable |
| created_by | UUID | NOT NULL, Foreign key to users |
| created_at | TIMESTAMPTZ | Not null |
| updated_at | TIMESTAMPTZ | Not null |
| archived_at | TIMESTAMPTZ | Nullable |

### 4.3 memberships

Associates users with authorized workspaces.

| Column | Type | Constraints |
|---|---|---|
| workspace_id | UUID | NOT NULL, Foreign key to workspaces |
| user_id | UUID | NOT NULL, Foreign key to users |
| role | VARCHAR(30) | NOT NULL, manager, contributor or viewer |
| revoked_at | TIMESTAMPTZ | Nullable, retained membership when revoked |
| is_workspace_admin | BOOLEAN | NOT NULL, default false, separate grant |
| created_at | TIMESTAMPTZ | Not null |

Primary key: workspace_id and user_id.

A user may belong to multiple workspaces with different roles.

Workspace membership does not grant access to unrelated workspaces.

A row is active when revoked_at is null and its user is active. Enforce a row check allowing the administrator grant only for an unrevoked manager. Services enforce user activity and serialize workspace creation, membership changes, grants and user deactivation affecting administrators. Bootstrap the creator atomically and reject any operation that would leave an affected workspace without an active administrator. Retain revoked memberships for history and clear the grant on revocation or demotion. See SECURITY.md §4.

### 4.4 projects

Stores project information.

| Column | Type | Constraints |
|---|---|---|
| id | UUID | Primary key |
| workspace_id | UUID | NOT NULL, Foreign key to workspaces |
| name | VARCHAR(200) | Not null |
| description | TEXT | Nullable |
| status | VARCHAR(30) | NOT NULL, Valid project status |
| version | BIGINT | NOT NULL, Default 1 |
| created_by | UUID | NOT NULL, Foreign key to users |
| created_at | TIMESTAMPTZ | Not null |
| updated_at | TIMESTAMPTZ | Not null |
| archived_at | TIMESTAMPTZ | Nullable |

Project status values:

- `planned`.
- `active`.
- `on_hold`.
- `completed`.
- `archived`.

Add a unique constraint on workspace_id and id for scoped foreign key relationships.

The database defaults new projects to version 1, rejects nonpositive versions and requires `archived_at` exactly when status is `archived`. Services enforce monotonic increments and transaction boundaries as defined in §9.

### 4.5 tasks

Stores individual project tasks.

| Column | Type | Constraints |
|---|---|---|
| id | UUID | Primary key |
| project_id | UUID | NOT NULL, project identifier |
| workspace_id | UUID | NOT NULL, scope for project and assignee foreign keys |
| title | VARCHAR(250) | Not null |
| description | TEXT | Nullable |
| status | VARCHAR(30) | NOT NULL, Valid task status |
| priority | VARCHAR(20) | NOT NULL, Valid priority |
| assigned_to | UUID | Nullable, member of the task workspace |
| start_at | TIMESTAMPTZ | Nullable |
| due_at | TIMESTAMPTZ | Nullable |
| duration_minutes | INTEGER | Nullable, positive when present |
| completed_at | TIMESTAMPTZ | Nullable |
| created_by | UUID | NOT NULL, Foreign key to users |
| created_at | TIMESTAMPTZ | Not null |
| updated_at | TIMESTAMPTZ | Not null |
| archived_at | TIMESTAMPTZ | Nullable |

Task statuses:

- `todo`.
- `in_progress`.
- `blocked`.
- `completed`.
- `cancelled`.

Priority values:

- `low`.
- `medium`.
- `high`.
- `critical`.

Add a unique constraint on project_id and id.

Record task archival with `archived_at` while preserving its execution status. All five tables use timezone-aware timestamps. The UUID entity tables receive identifiers and creation times from PostgreSQL. ORM updates maintain `updated_at` on timestamped entities.

Use a composite foreign key from (workspace_id, project_id) to projects(workspace_id, id) and from (workspace_id, assigned_to) to memberships(workspace_id, user_id) when assigned. In the transaction, verify that the assignee is an active manager or contributor. Revoke eligibility and clear current non-archived task assignments in the same controlled operation, incrementing each affected project once and recording before-and-after audit data.

A calculated at-risk indicator must remain distinguishable from the task's official execution status.

Use positive integer minutes for task estimates. Preserve reported delays separately with their value, unit and source in validated blocker proposals. Keep due-date recommendations conditional on adequate estimates and approved calendar and timezone rules.

### 4.6 task_dependencies

Stores directed task relationships.

| Column | Type | Constraints |
|---|---|---|
| id | UUID | Primary key |
| project_id | UUID | NOT NULL, Foreign key to projects |
| prerequisite_task_id | UUID | NOT NULL, Project-scoped foreign key |
| dependent_task_id | UUID | NOT NULL, Project-scoped foreign key |
| created_at | TIMESTAMPTZ | Not null |

Constraints:

- Unique project_id, prerequisite_task_id and dependent_task_id combination.
- A task cannot depend on itself.
- Both referenced tasks must belong to the same project.
- Circular dependencies must be rejected through graph validation.

PostgreSQL generates the UUID and timezone-aware creation timestamp. Restrictive foreign keys reference `projects(id)` and, for each endpoint, `tasks(project_id, id)`. The unique edge constraint doubles as the outgoing lookup index on `(project_id, prerequisite_task_id)`. A separate index supports incoming lookups on `(project_id, dependent_task_id)`.

The database enforces identity, scope, uniqueness and distinct endpoints. The versioned service checks task eligibility and graph acyclicity inside the shared project mutation transaction. Task archival leaves these rows available for history. The active graph only includes edges whose endpoints are both non-archived.

### 4.7 documents

Stores logical project evidence sources.

| Column | Type | Constraints |
|---|---|---|
| id | UUID | Primary key |
| workspace_id | UUID | NOT NULL, Foreign key to workspaces |
| project_id | UUID | NOT NULL, Project-scoped foreign key |
| title | VARCHAR(250) | Not null |
| source_type | VARCHAR(30) | NOT NULL, Valid source type |
| external_source_id | TEXT | Nullable |
| source_url | TEXT | Nullable |
| created_by | UUID | NOT NULL, Foreign key to users |
| created_at | TIMESTAMPTZ | Not null |
| archived_at | TIMESTAMPTZ | Nullable |

Source types may include:

- Manual note.
- Project brief.
- Blocker report.
- GitHub issue.
- Uploaded document.

Only supported source types should be enabled during the corresponding release.

Validate the workspace and project relationship using a composite foreign key.

Documents inherit current project visibility in the MVP. Persist authorized project briefs and blocker reports before external processing. An operation-scoped retry record can refer to the original version rather than creating additional source documents.

Milestone 3.3 opens `manual_note` for direct ingestion. Document and version creators plus timestamps provide provenance for paste-in notes. The current version is the row with the highest version number. The current version's timestamp provides the note's last update time. `archived_at` ends access through note, search and review views while version rows and proposal references remain stored.

### 4.8 document_versions

Preserves source document history.

| Column | Type | Constraints |
|---|---|---|
| id | UUID | Primary key |
| document_id | UUID | NOT NULL, document identifier |
| project_id | UUID | NOT NULL, scope inherited from the document |
| version | INTEGER | NOT NULL, positive |
| content | TEXT | Not null |
| content_hash | TEXT | Not null |
| created_by | UUID | NOT NULL, Foreign key to users |
| created_at | TIMESTAMPTZ | Not null |

Unique constraint: document_id and version.

Source versions remain immutable. Enforce (project_id, document_id) against documents(project_id, id), with corresponding scoped unique keys, and expose a unique (project_id, id) on document_versions. Store the original accepted Unicode text. Excerpts use zero-based Unicode code-point offsets with an inclusive start and exclusive end. Normalization must preserve an offsets map back to the original; stored excerpts resolve against the original text.

Revision `20261222_0008` adds the GIN expression index `ix_document_versions_keywords` over bounded, normalized text and the partial B-tree `ix_documents_active_project_notes` on project, creation time and ID for active notes. Search excerpts use the original text. Downgrading this revision removes the indexes and preserves existing data and proposal links. Creating the indexes on an existing deployment requires a migration window appropriate to its table size.

### Optional Milestone 3.4 vector storage

The `alembic-semantic.ini` track has its own history in `orchestrix_vectors`. Revision `20261222_s001` creates `orchestrix_vectors.embeddings` after core migrations and administrator provisioning of `public.vector` and the optional schema. It stores `vector(384)`, original code-point ranges, chunk UUID and position, model name and revision, and preprocessing identity. The composite project and version foreign key binds each row to an immutable `document_versions` record, from which the document ID is resolved. A unique version, model configuration and chunk position prevents duplicate writes. Downgrade removes the derived table and index while preserving core versions, proposal citations and the administrator-provisioned extension.

### 4.9 document_chunks

Stores retrievable sections of document versions.

| Column | Type | Constraints |
|---|---|---|
| id | UUID | Primary key |
| document_version_id | UUID | NOT NULL, Foreign key to document_versions |
| chunk_index | INTEGER | NOT NULL, Non-negative |
| content | TEXT | Not null |
| start_offset | INTEGER | NOT NULL, Non-negative |
| end_offset | INTEGER | NOT NULL, Greater than start_offset |
| embedding | VECTOR | Nullable, only in an approved semantic-retrieval migration |
| embedding_model | VARCHAR(150) | Nullable |
| created_at | TIMESTAMPTZ | Not null |

Unique constraint: document_version_id and chunk_index.

Also make (document_version_id, id) unique for scoped evidence references. Chunk offsets are original-text code-point ranges. Validate bounds against the immutable source before writing.

The embedding dimension must match the selected embedding model.

All retrieval queries must filter authorized source documents before returning content.

### 4.10 proposals

Stores structured proposed project changes.

| Column | Type | Constraints |
|---|---|---|
| id | UUID | Primary key |
| project_id | UUID | NOT NULL, Foreign key to projects |
| proposal_type | VARCHAR(40) | NOT NULL, Valid proposal type |
| title | VARCHAR(250) | Not null |
| summary | TEXT | Not null |
| proposed_changes | JSONB | Not null |
| schema_version | INTEGER | NOT NULL, positive payload schema version |
| base_version | BIGINT | NOT NULL, positive |
| predecessor_proposal_id | UUID | Nullable, same-project predecessor for a revision or refresh |
| state | VARCHAR(30) | NOT NULL, Valid proposal state |
| created_by | UUID | NOT NULL, Foreign key to users |
| created_at | TIMESTAMPTZ | Not null |
| updated_at | TIMESTAMPTZ | Not null |
| entered_review_at | TIMESTAMPTZ | Nullable only before first review |
| applied_at | TIMESTAMPTZ | Nullable |
| applied_version | BIGINT | Nullable |
| validation_issues | JSONB | NOT NULL, validation outcome |
| comparison | JSONB | Nullable, last validated diff and frozen review snapshot |
| reviewed_sources | JSONB | Nullable before review and on legacy rows. Frozen source links, excerpt coordinates and content digests for review. |

Proposal types:

- Initial project plan.
- Task update.
- Blocker impact.
- Dependency change.
- Schedule adjustment.

Proposal states:

- Draft.
- Validated.
- In review.
- Applied.
- Invalid.
- Rejected.
- Stale.
- Changes requested.

The proposed_changes payload must satisfy a versioned application schema before validation and approval.

Enforce (project_id, predecessor_proposal_id) against proposals(project_id, id) with a scoped unique key and reject self-links. Services create only new, forward-linked revisions. Check that applied_at and applied_version are both present exactly in the applied state and both absent otherwise, with applied_version equal to base_version plus one. Freeze the payload and evidence associations at entry into review. State transitions and invalidation follow ARCHITECTURE.md §12.

### 4.11 proposal_sources

Associates proposals with supporting evidence.

| Column | Type | Constraints |
|---|---|---|
| id | UUID | Primary key |
| proposal_id | UUID | NOT NULL, project-scoped proposal |
| project_id | UUID | NOT NULL, shared proposal and evidence scope |
| document_version_id | UUID | NOT NULL, project-scoped immutable version |
| chunk_id | UUID | Nullable, chunk from the same document version |
| is_required | BOOLEAN | NOT NULL, default true |
| excerpt_start | INTEGER | Nullable |
| excerpt_end | INTEGER | Nullable |
| created_at | TIMESTAMPTZ | Not null |

Use composite foreign keys from (project_id, proposal_id) and (project_id, document_version_id) to the corresponding scoped unique keys. When chunk_id is present, (document_version_id, chunk_id) must reference the same version. Check that excerpt offsets are both present or both absent and that present ranges are ordered and nonnegative. Services verify bounds, actual excerpt content, current authorization and evidence materiality.

Milestone 2.3 keeps `chunk_id` null and uses whole versions or Unicode excerpts. The `proposal_requests` table stores completed mutation receipts keyed by project, actor, operation and idempotency key. Its output proposal foreign key includes the project. A canonical request fingerprint detects an incompatible key reuse.

Milestone 3.2 adds `planning_attempts` in revision `20261221_0007`. Its key is the project, actor, operation and idempotency key. Each row stores a canonical request fingerprint, a project-scoped foreign key to the original document version, the base plan version, request options, reservation expiry and an optional replay outcome. PostgreSQL commits the source and reservation before model execution. It commits the validated draft and replay outcome together afterward. Existing source and proposal records are preserved when upgrading.

Downgrade to `20261221_0006` is supported while `planning_attempts` is empty. Recorded attempts block downgrade to preserve saved-input retries and idempotent draft creation.

### 4.12 approval_decisions

Stores human review decisions.

| Column | Type | Constraints |
|---|---|---|
| id | UUID | Primary key |
| project_id | UUID | NOT NULL, part of the scoped proposal reference |
| proposal_id | UUID | NOT NULL, unique. Foreign key with project_id to proposals |
| decided_by | UUID | NOT NULL, Foreign key to users |
| decision | VARCHAR(30) | NOT NULL, approved, rejected or changes_requested |
| reason | TEXT | Nullable |
| reviewed_project_version | BIGINT | Not null |
| created_at | TIMESTAMPTZ | Not null |

Only authorized managers may record decisions for current in-review proposals. Rejection and changes requested require a nonblank reason. The reason is null on approval. The reviewed version is positive. Each type is terminal for the proposal identifier.

Enforce one terminal decision per proposal through database constraints and transactional validation.

Revised proposals must receive new identifiers.

### 4.13 audit_events

Stores traceable system and project actions.

Revision `20261220_0003` creates `workspace_audit_events`. Manual project and task events use its project-scoped foreign key and JSONB `details`. Revision `20261221_0006` adds `approval_decisions`, `proposals.reviewed_sources`, and scoped proposal and decision references on the same audit table. Older lifecycle rows continue to identify their proposal through `entity_id`. Assignment-cleanup reads support both the original resulting version and the newer before-and-after representation.

| Column | Type | Constraints |
|---|---|---|
| id | UUID | Primary key |
| workspace_id | UUID | NOT NULL, Foreign key to workspaces |
| project_id | UUID | Nullable project-scoped foreign key |
| actor_id | UUID | NOT NULL, foreign key to users |
| proposal_id | UUID | Nullable, project-scoped proposal reference |
| decision_id | UUID | Nullable, proposal- and project-scoped decision reference |
| action | VARCHAR(50) | Not null |
| entity_id | UUID | Not null |
| details | JSONB | Not null |
| correlation_id | UUID | Not null |
| created_at | TIMESTAMPTZ | Not null |

Audit records must be append-only for ordinary application operations.

For proposal application events, enforce uniqueness so one proposal cannot produce multiple applied audit events.

Use composite foreign keys for `(workspace_id, project_id)` to projects, `(project_id, proposal_id)` to proposals and `(project_id, proposal_id, decision_id)` to approval decisions. Review events require both references. A partial unique index limits applied events to one per proposal, and a unique decision reference prevents duplicate review events. The applied event stores before-and-after versions, actual operation values, and the temporary-to-persistent task ID mapping. Operational security logs are separate from this table.

Upgrade from `20261221_0005` preserves existing proposal and project data. A legacy in-review proposal can be closed by a manager or refreshed for approval, which requires a current frozen source snapshot. Downgrade to `20261221_0005` is supported while the decision table is empty. Once decisions exist, downgrade is refused to preserve the review history and durable applied outcomes.

Do not store credentials, tokens or unnecessary private document contents in audit metadata.

## 5. Future integration tables

Introduce only when the associated features are approved:

- integration_connections.
- external_resource_mappings.
- background_jobs.
- ai_execution_records.
- project_reports.

Store integration credentials using an approved secret-management mechanism rather than unrestricted database text fields.

## 6. Entity relationship diagram

The diagram shows the intended relationships. A circle means zero is allowed, a bar means one, and a crow’s foot means many. The two links from tasks to task_dependencies distinguish the prerequisite from the dependent task.

Links without an explicit nullable or optional designation are shown as required on the referencing row. The actor and chunk links are logical references. Section 4 describes the composite constraints and the conditions for applying proposals.

```mermaid
erDiagram
    users ||..o{ workspaces : creates
    users ||--o{ memberships : holds
    workspaces ||--o{ memberships : includes
    workspaces ||..o{ projects : contains
    users ||..o{ projects : creates
    projects ||..o{ tasks : contains
    users ||..o{ tasks : creates
    memberships |o..o{ tasks : "is eligible assignee"
    projects ||..o{ task_dependencies : scopes
    tasks ||..o{ task_dependencies : "is prerequisite"
    tasks ||..o{ task_dependencies : "is dependent"
    workspaces ||..o{ documents : scopes
    projects ||..o{ documents : contains
    users ||..o{ documents : creates
    documents ||..o{ document_versions : has
    users ||..o{ document_versions : authors
    document_versions ||..o{ document_chunks : contains
    projects ||..o{ proposals : receives
    proposals |o..o{ proposals : "precedes revision"
    users ||..o{ proposals : creates
    proposals ||..o{ proposal_sources : cites
    document_versions ||..o{ proposal_sources : supports
    document_chunks |o..o{ proposal_sources : "optionally anchors"
    proposals ||..o| approval_decisions : "receives final decision"
    users ||..o{ approval_decisions : decides
    workspaces ||..o{ audit_events : scopes
    projects |o..o{ audit_events : concerns
    users |o..o{ audit_events : "acts in"
    proposals |o..o{ audit_events : "is referenced by"

    users {
        UUID id PK
        VARCHAR(150) full_name
        VARCHAR(255) email
        TEXT password_hash
        VARCHAR(50) auth_provider
        TEXT external_subject
        BOOLEAN is_active
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
    }

    workspaces {
        UUID id PK
        VARCHAR(150) name
        TEXT description
        UUID created_by FK
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
        TIMESTAMPTZ archived_at
    }

    memberships {
        UUID workspace_id PK, FK
        UUID user_id PK, FK
        VARCHAR(30) role
        TIMESTAMPTZ revoked_at
        BOOLEAN is_workspace_admin
        TIMESTAMPTZ created_at
    }

    projects {
        UUID id PK
        UUID workspace_id FK
        VARCHAR(200) name
        TEXT description
        VARCHAR(30) status
        BIGINT version
        UUID created_by FK
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
        TIMESTAMPTZ archived_at
    }

    tasks {
        UUID id PK
        UUID project_id FK
        UUID workspace_id FK
        VARCHAR(250) title
        TEXT description
        VARCHAR(30) status
        VARCHAR(20) priority
        UUID assigned_to FK
        TIMESTAMPTZ start_at
        TIMESTAMPTZ due_at
        INTEGER duration_minutes
        TIMESTAMPTZ completed_at
        UUID created_by FK
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
        TIMESTAMPTZ archived_at
    }

    task_dependencies {
        UUID id PK
        UUID project_id FK
        UUID prerequisite_task_id FK
        UUID dependent_task_id FK
        TIMESTAMPTZ created_at
    }

    documents {
        UUID id PK
        UUID workspace_id FK
        UUID project_id FK
        VARCHAR(250) title
        VARCHAR(30) source_type
        TEXT external_source_id
        TEXT source_url
        UUID created_by FK
        TIMESTAMPTZ created_at
        TIMESTAMPTZ archived_at
    }

    document_versions {
        UUID id PK
        UUID document_id FK
        UUID project_id FK
        INTEGER version
        TEXT content
        TEXT content_hash
        UUID created_by FK
        TIMESTAMPTZ created_at
    }

    document_chunks {
        UUID id PK
        UUID document_version_id FK
        INTEGER chunk_index
        TEXT content
        INTEGER start_offset
        INTEGER end_offset
        VECTOR embedding "Retrieval phase only"
        VARCHAR(150) embedding_model
        TIMESTAMPTZ created_at
    }

    proposals {
        UUID id PK
        UUID project_id FK
        VARCHAR(40) proposal_type
        VARCHAR(250) title
        TEXT summary
        JSONB proposed_changes
        BIGINT base_version
        UUID predecessor_proposal_id FK
        VARCHAR(30) state
        UUID created_by FK
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
        TIMESTAMPTZ entered_review_at
        TIMESTAMPTZ applied_at
        BIGINT applied_version
    }

    proposal_sources {
        UUID id PK
        UUID proposal_id FK
        UUID project_id FK
        BOOLEAN is_required
        UUID document_version_id FK
        UUID chunk_id "Optional link to document_chunks"
        INTEGER excerpt_start
        INTEGER excerpt_end
        TIMESTAMPTZ created_at
    }

    approval_decisions {
        UUID id PK
        UUID proposal_id FK, UK
        UUID decided_by FK
        VARCHAR(30) decision
        TEXT reason
        BIGINT reviewed_project_version
        TIMESTAMPTZ created_at
    }

    audit_events {
        UUID id PK
        UUID workspace_id FK
        UUID project_id FK
        UUID actor_id "Optional user actor"
        UUID proposal_id FK
        VARCHAR(100) action
        VARCHAR(50) entity_type
        UUID entity_id
        JSONB metadata
        UUID correlation_id
        TIMESTAMPTZ created_at
    }
```

## 7. Indexing strategy

Create indexes based on query requirements, including:

- memberships(user_id, workspace_id).
- projects(workspace_id, status).
- tasks(project_id, status).
- tasks(project_id, assigned_to).
- task_dependencies(project_id, prerequisite_task_id) via the unique edge index.
- task_dependencies(project_id, dependent_task_id).
- documents(workspace_id, project_id).
- document_versions(document_id, version).
- document_chunks(document_version_id).
- proposals(project_id, state).
- audit_events(workspace_id, created_at).

Unique constraints may already provide suitable indexes. Avoid redundant indexes.

Introduce vector indexes only after selecting the embedding model and evaluating retrieval workloads.

## 8. Workspace isolation strategy

- Resolve workspace access from authenticated membership.
- Scope all project and task queries to authorized workspaces.
- Validate composite workspace and project foreign keys.
- Prevent cross-project dependency references.
- Filter document retrieval before AI context construction.
- Validate proposal evidence ownership.
- Test both direct identifier access and search-based access.

Evaluate PostgreSQL row-level security as an additional defense layer if justified by the security architecture.

## 9. Transaction management

The project plan version starts at 1 and increments once per committed mutation transaction per affected project. Versioned mutations include project metadata and lifecycle, task creation, edits, archival and assignments, dependency creation and removal, and proposal application. Reads, ordinary document ingestion and retrieval, proposal drafts, rejection, clarification and audit queries leave it unchanged.

For manual versioned writes and proposal application, use the API's X-Expected-Project-Version header and one shared project write boundary. Synchronize with workspace permission changes, lock affected projects in stable ID order before proposal records, and recheck current membership, eligibility and version under the transaction. Revalidate proposed task references and dependency cycles against the locked, current graph. Membership-driven assignment cleanup follows the same project write boundary using locked server-side versions.

Synchronize updates to current evidence versions, archival and authorized purges with final approval evidence checks. Use the same project lock for those writes without incrementing the plan version for ordinary evidence changes. Approval observes current source eligibility and materiality within that boundary.

An approval commits the official changes, increment, applied state, decision and audit event together. On failure roll back the whole application attempt. After reauthorization an identical already-applied retry may return its stored outcome without repeating changes, subject to current evidence access. When appropriate, record stale or invalid separately after rollback in a new transaction that rechecks current state. Keep immutable reviewed payloads and exact evidence references.

Database constraints enforce required values, scoped identity, referential integrity, safe deletion and same-row invariants. Transactional application validation enforces active permissions, last-admin protection, graph acyclicity, eligibility, terminal state transitions, current source access and exactly-once application. Use durable operation metadata for scoped retry keys, payload fingerprints and result references when introducing AI endpoints. Protect it with the same workspace rules.

Official project and task writes lock the existing workspace row before the current project row. Task edits also lock the task row within that scope. Assignment eligibility and the version precondition are checked while those locks are held. The application validates merged task dates on PATCH and assigns or clears `completed_at` on status transitions. Task and project models retain their existing database columns and constraints.

## 10. Data retention and deletion

- Prefer archiving projects and tasks over destructive deletion.
- Preserve referenced document versions.
- Restrict deletion of approval and audit history.
- Apply explicit retention policies for sensitive documents and AI execution records.
- Avoid uncontrolled cascading deletion.
- Define backup restoration and authorized purge procedures.

Final retention periods remain an open product and security decision.

Use restrictive foreign key deletion for referenced memberships, official records, documents, proposals and audit history. Archive workspace, project and task records through their supported operations. No broad cascading physical deletes. Authorized purge must explicitly handle dependencies, evidence availability and audit retention.

## 11. Migration strategy

- Manage schema changes using Alembic.
- Review migration scripts before execution.
- Test migrations against empty and existing test databases.
- Keep migration history under Git version control.
- Enable pgvector before introducing vector columns.
- Do not modify production database schemas manually.
- Back up relevant databases before significant migrations.
- Document rollback and restoration procedures.

Revision `20261220_0001` creates users, workspaces, memberships, projects and tasks. Its downgrade drops those tables and their data. Run the downgrade/re-upgrade check only on the scratch database created by the integration suite.

Revision `20261221_0004` upgrades `20261220_0003` by creating `task_dependencies` and its indexes. It leaves existing rows intact. Downgrading removes the dependency table and its edges. The migration suite exercises that downgrade only in a disposable database.

Revision `20261221_0005` upgrades `20261221_0004` with proposals, documents, immutable source versions, scoped citations and proposal request receipts. It preserves official project, task and dependency rows. Downgrade removes the five new tables in dependency order and is tested only on disposable PostgreSQL.

## 12. Initial seed data

Run `python -m app.seed` after applying the migrations in the local or testing environment. One transaction inserts:

- Workspace Alpha with manager, contributor and viewer memberships.
- Workspace Beta with the same contributor acting as its manager and administrator.
- An Alpha administrator grant for its manager.
- One e-commerce project in Alpha at version 1.
- Authentication, Checkout, Quality Assurance and Marketing tasks.
- Authentication → Checkout → Quality Assurance, with Marketing independent.

The identities use synthetic emails reserved for testing and have no local credentials. The dependency seed initializes only an empty graph on the version-1 fixture project after verifying the workspace, project and four active fixture tasks. It preserves every existing graph and skips plans with an advanced version, including those where an editor removed all edges. Fixture initialization leaves the initial version at 1. Normal dependency writes use the versioned API and audit workflow.

## 13. Database acceptance criteria

- Migrations create all required tables.
- Primary and foreign keys enforce relational integrity.
- Cross-workspace access is rejected.
- Cross-project dependencies are rejected.
- Duplicate dependencies are rejected.
- Invalid dependency cycles cannot be committed.
- Document versions preserve historical evidence.
- Stale approvals cannot overwrite current project state.
- Concurrent approvals produce one applied change.
- Audit history is preserved.
- Relevant indexes are validated against actual queries.

## 14. Open database decisions

- Embedding model and vector dimensions.
- Advanced per-document permissions, if justified beyond project-inherited MVP visibility.
- Scheduling calendar and duration conventions.
- Retention periods.
- Hosting and backup strategy.
- Whether PostgreSQL row-level security will supplement application authorization.

Resolve these decisions before implementing the affected modules.

## GitHub issue snapshots (4.1)

Revision `20261229_0009` follows `20261222_0008`. A composite workspace/project foreign key scopes `github_connections`. Each project and numeric repository has one binding. Disconnection clears the active generation UUID. Reconnecting the same binding restores access with a new generation. Moving a repository between projects is deliberately unsupported.

`github_issues` references the project and repository pair. Unique repository/issue-ID and repository/number pairs prevent duplicate or conflicting snapshots. At 0009, issues store the first observed text, labels and assignee logins, source timestamps and import time. Source URLs are reconstructed from the verified repository and number. The project, import time and ID index supports cursor pagination. `github_imports` stores receipts by project, actor and request UUID. Imports, receipts and audit events commit together. No task, proposal or evidence rows change. Downgrading to 0008 removes these three tables and all their data. Back up first and use disposable databases for round trips.

### Synchronization and evidence (4.2)

Revision `20261229_0010` backfills the existing imported issues as version 1 using the matching import receipt. Each `github_issues.id` also identifies one project document of type `github_issue`. The issue row holds the latest saved state. Every accepted revision appends an immutable `document_versions` row with a content hash and one `github_revisions` JSONB payload keyed by version UUID with a project-scoped foreign key. That payload retains the source metadata as observed, including labels and assignees. Proposal pins continue to reference exact document versions.

`github_sync_runs` has an indexed project and run ID, a unique project/actor/request key, connection generation, bounded counters, sync time and the next time/page cursor. The projection, versions, receipt and audit commit under the same locks. A failed write rolls all of them back. The migration refuses a populated downgrade that could lose evidence or sync history. Test empty round trips on disposable databases and preserve a pre-upgrade backup for recovery.

---

## Phase 6 migrations

Apply in order with a migration role. Revision 0011 adds email challenges and separately verified identities without backfilling old accounts. Revision 0012 adds invitations unique by workspace and recipient digest. Revision 0013 adds indexed usage reservations with UTC timestamps and unique IDs. Revision 0014 associates usage with projects, adds paired pilot JSON and an audit-time index, and records synthetic project IDs in a separate relation. Historic sample detection uses both the original name and description. Review old accounts manually. Never migrate the hosted portfolio as part of beta activation.

Grant the beta runtime only required application DML. Preserve append-only audit, decision and document-version controls. Keep schema ownership, migration history and privileged database maintenance separate. Before rollback use an isolated restore and compatible application image. Downgrading these migrations discards new data.
