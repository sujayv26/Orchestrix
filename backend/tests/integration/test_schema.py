"""Exercise the real PostgreSQL schema and its Alembic history."""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from alembic.util import CommandError
from psycopg import IntegrityError as DriverIntegrityError
from sqlalchemy import insert, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import create_migration_engine
from app.github.models import Connection, Receipt, RevisionData, Snapshot
from app.models import Membership, Project, Task, TaskDependency, User, Workspace
from app.planning.models import PlanningAttempt
from app.proposal_models import (
    ApprovalDecision,
    Document,
    DocumentVersion,
    Proposal,
    ProposalSource,
)
from app.workspace_models import WorkspaceAuditEvent


@dataclass(frozen=True)
class ProjectScope:
    user: User
    workspace: Workspace
    other_workspace: Workspace
    project: Project
    membership: Membership


@pytest.fixture
def scope(db_session: Session) -> ProjectScope:
    return add_scope(db_session)


def add_scope(db_session: Session) -> ProjectScope:
    user = User(full_name="Synthetic Manager", email="manager@schema.example")
    db_session.add(user)
    db_session.flush()
    workspace = Workspace(name="Alpha", created_by=user.id)
    other_workspace = Workspace(name="Beta", created_by=user.id)
    db_session.add_all([workspace, other_workspace])
    db_session.flush()
    membership = Membership(
        workspace_id=workspace.id, user_id=user.id, role="manager", is_workspace_admin=True
    )
    project = Project(
        workspace_id=workspace.id, name="Example store", status="planned", created_by=user.id
    )
    db_session.add_all([membership, project])
    db_session.flush()
    return ProjectScope(user, workspace, other_workspace, project, membership)


def assert_constraint(error: IntegrityError, name: str) -> None:
    assert isinstance(error.orig, DriverIntegrityError)
    assert error.orig.diag.constraint_name == name


def test_fresh_migration_and_round_trip(
    empty_database: Settings, empty_migration_config: Config
) -> None:
    engine = create_migration_engine(empty_database)
    expected_indexes = {
        "memberships": {"ix_memberships_user_workspace"},
        "projects": {"ix_projects_workspace_status"},
        "tasks": {"ix_tasks_project_assignee", "ix_tasks_project_status"},
        "task_dependencies": {"ix_task_dependencies_project_dependent"},
        "proposals": {"ix_proposals_project_state", "ix_proposals_project_created"},
        "planning_attempts": {"ix_planning_attempt_source"},
        "documents": {"ix_documents_active_project_notes"},
        "document_versions": {"ix_document_versions_keywords"},
        "proposal_sources": {
            "ix_proposal_sources_project_proposal",
            "ix_proposal_sources_project_version",
        },
    }
    try:
        assert inspect(engine).get_table_names() == []
        command.upgrade(empty_migration_config, "head")
        assert set(inspect(engine).get_table_names()) == {
            "alembic_version",
            "auth_sessions",
            "verified_emails",
            "email_challenges",
            "workspace_invitations",
            "product_activity",
            "sample_projects",
            "users",
            "workspaces",
            "workspace_audit_events",
            "memberships",
            "projects",
            "tasks",
            "task_dependencies",
            "documents",
            "document_versions",
            "proposals",
            "proposal_sources",
            "proposal_requests",
            "approval_decisions",
            "planning_attempts",
            "github_connections",
            "github_issues",
            "github_imports",
            "github_sync_runs",
            "github_revisions",
        }
        for table, names in expected_indexes.items():
            indexes = inspect(engine).get_indexes(table)
            assert {index["name"] for index in indexes if not index["unique"]} == names
        indexes = inspect(engine).get_indexes("task_dependencies")
        assert {index["name"]: index["column_names"] for index in indexes} == {
            "ix_task_dependencies_project_dependent": ["project_id", "dependent_task_id"],
            "uq_task_dependencies_edge": [
                "project_id",
                "prerequisite_task_id",
                "dependent_task_id",
            ],
        }
        command.check(empty_migration_config)

        command.downgrade(empty_migration_config, "base")
        assert inspect(engine).get_table_names() == ["alembic_version"]
        command.upgrade(empty_migration_config, "head")
        command.check(empty_migration_config)
        assert inspect(engine).has_table("task_dependencies")
    finally:
        engine.dispose()


def test_upgrade_preserves_previous_foundation(
    empty_database: Settings, empty_migration_config: Config
) -> None:
    engine = create_migration_engine(empty_database)
    try:
        command.upgrade(empty_migration_config, "20261220_0003")
        with Session(engine) as db, db.begin():
            user = User(full_name="Legacy manager", email="legacy@schema.example")
            db.add(user)
            db.flush()
            workspace = Workspace(name="Legacy workspace", created_by=user.id)
            db.add(workspace)
            db.flush()
            db.add(
                Membership(
                    workspace_id=workspace.id,
                    user_id=user.id,
                    role="manager",
                    is_workspace_admin=True,
                )
            )
            project = Project(
                workspace_id=workspace.id, name="Legacy plan", status="active", created_by=user.id
            )
            tasks = [
                Task(
                    title=title,
                    project=project,
                    status="todo",
                    priority="medium",
                    created_by=user.id,
                )
                for title in ("Existing prerequisite", "Existing dependent")
            ]
            db.add_all(tasks)
            db.flush()
            project_id = project.id
            task_ids = [task.id for task in tasks]
        command.upgrade(empty_migration_config, "head")
        command.check(empty_migration_config)
        with Session(engine) as db, db.begin():
            assert set(db.scalars(select(Task.id))) == set(task_ids)
            assert len(db.scalars(select(Membership)).all()) == 1
            assert db.scalars(select(Project)).one().version == 1
            assert all(user.password_hash is None for user in db.scalars(select(User)))
            db.add(
                TaskDependency(
                    project_id=project_id,
                    prerequisite_task_id=task_ids[0],
                    dependent_task_id=task_ids[1],
                )
            )
        command.downgrade(empty_migration_config, "20261221_0004")
        assert not inspect(engine).has_table("proposals")
        assert not inspect(engine).has_table("document_versions")
        with Session(engine) as db:
            assert len(db.scalars(select(TaskDependency.id)).all()) == 1
        command.upgrade(empty_migration_config, "head")
        command.check(empty_migration_config)
        with Session(engine) as db:
            assert len(db.scalars(select(TaskDependency.id)).all()) == 1
        command.downgrade(empty_migration_config, "20261220_0003")
        assert not inspect(engine).has_table("task_dependencies")
        assert inspect(engine).has_table("workspace_audit_events")
        command.upgrade(empty_migration_config, "head")
        command.check(empty_migration_config)
        with Session(engine) as db:
            assert set(db.scalars(select(Task.id))) == set(task_ids)
            assert db.scalars(select(TaskDependency)).all() == []
        command.downgrade(empty_migration_config, "20261220_0001")
        assert not inspect(engine).has_table("auth_sessions")
        assert not inspect(engine).has_table("workspace_audit_events")
        command.upgrade(empty_migration_config, "head")
        command.check(empty_migration_config)
        with Session(engine) as db:
            assert set(db.scalars(select(Task.id))) == set(task_ids)
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    ("fields", "constraint"),
    [
        ({"email": "manager@schema.example"}, "uq_users_email"),
        ({"email": " Manager@schema.example "}, "ck_users_email_normalized"),
        ({"password_hash": "synthetic-plaintext"}, "ck_users_argon2id_hash"),
        ({"auth_provider": "future-provider"}, "ck_users_external_identity_pair"),
    ],
)
def test_user_identity_constraints(
    db_session: Session, scope: ProjectScope, fields: dict[str, str], constraint: str
) -> None:
    values = {"full_name": "Synthetic User", "email": "other@schema.example", **fields}
    with pytest.raises(IntegrityError) as error:
        db_session.execute(insert(User).values(**values))
    assert_constraint(error.value, constraint)


def test_external_identity_pair_is_unique(db_session: Session, scope: ProjectScope) -> None:
    scope.user.auth_provider = "future-provider"
    scope.user.external_subject = "subject-1"
    db_session.flush()
    with pytest.raises(IntegrityError) as error:
        db_session.execute(
            insert(User).values(
                full_name="Other User",
                email="other@schema.example",
                auth_provider="future-provider",
                external_subject="subject-1",
            )
        )
    assert_constraint(error.value, "uq_users_external_identity")


def test_membership_is_unique_per_workspace(db_session: Session, scope: ProjectScope) -> None:
    db_session.execute(
        insert(Membership).values(
            workspace_id=scope.other_workspace.id, user_id=scope.user.id, role="viewer"
        )
    )
    with pytest.raises(IntegrityError) as error:
        db_session.execute(
            insert(Membership).values(
                workspace_id=scope.workspace.id, user_id=scope.user.id, role="viewer"
            )
        )
    assert_constraint(error.value, "pk_memberships")


@pytest.mark.parametrize(
    ("fields", "constraint"),
    [
        ({"role": "owner", "is_workspace_admin": False}, "ck_memberships_role"),
        ({"role": "contributor"}, "ck_memberships_active_admin"),
        ({"revoked_at": datetime(2026, 12, 20, tzinfo=UTC)}, "ck_memberships_active_admin"),
    ],
)
def test_membership_roles_and_admin_grants(
    db_session: Session, scope: ProjectScope, fields: dict[str, object], constraint: str
) -> None:
    for field, value in fields.items():
        setattr(scope.membership, field, value)
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert_constraint(error.value, constraint)


@pytest.mark.parametrize(
    ("field", "value", "constraint"),
    [
        ("workspace_id", uuid4(), "fk_projects_workspace"),
        ("created_by", uuid4(), "fk_projects_created_by_users"),
        ("status", "invalid", "ck_projects_status"),
        ("status", "archived", "ck_projects_archive_state"),
        ("version", 0, "ck_projects_positive_version"),
    ],
)
def test_project_constraints(
    db_session: Session, scope: ProjectScope, field: str, value: object, constraint: str
) -> None:
    setattr(scope.project, field, value)
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert_constraint(error.value, constraint)


def test_project_defaults_and_scoped_task_relationship(
    db_session: Session, scope: ProjectScope
) -> None:
    task = Task(
        title="Check out",
        status="todo",
        priority="high",
        project=scope.project,
        assigned_to=scope.user.id,
        created_by=scope.user.id,
    )
    db_session.add(task)
    db_session.flush()
    assert isinstance(task.id, UUID)
    assert task.workspace_id == scope.workspace.id
    assert task.project_id == scope.project.id
    assert scope.project.tasks == [task]
    assert scope.project.version == 1
    assert task.created_at.utcoffset() is not None
    assert scope.project.updated_at.utcoffset() is not None
    assert task.archived_at is None
    scope.project.status = "archived"
    scope.project.archived_at = datetime.now(UTC)
    task.archived_at = datetime.now(UTC)
    db_session.flush()
    assert task.status == "todo"

    with pytest.raises(IntegrityError) as error:
        db_session.delete(scope.project)
        db_session.flush()
    assert_constraint(error.value, "fk_tasks_workspace_project")


@pytest.mark.parametrize(
    ("field", "value", "constraint"),
    [
        ("project_id", uuid4(), "fk_tasks_workspace_project"),
        ("workspace_id", "other_workspace", "fk_tasks_workspace_project"),
        ("assigned_to", "other_workspace_user", "fk_tasks_workspace_assignee"),
        ("status", "archived", "ck_tasks_status"),
        ("priority", "urgent", "ck_tasks_priority"),
        ("duration_minutes", 0, "ck_tasks_positive_duration"),
    ],
)
def test_invalid_tasks(
    db_session: Session, scope: ProjectScope, field: str, value: object, constraint: str
) -> None:
    other_user = User(full_name="Synthetic Viewer", email="viewer@schema.example")
    db_session.add(other_user)
    db_session.flush()
    db_session.add(
        Membership(workspace_id=scope.other_workspace.id, user_id=other_user.id, role="viewer")
    )
    db_session.flush()
    if value == "other_workspace":
        value = scope.other_workspace.id
    elif value == "other_workspace_user":
        value = other_user.id
    values = {
        "workspace_id": scope.workspace.id,
        "project_id": scope.project.id,
        "created_by": scope.user.id,
        "title": "Check out",
        "status": "todo",
        "priority": "high",
        field: value,
    }
    with pytest.raises(IntegrityError) as error:
        db_session.execute(insert(Task).values(**values))
    assert_constraint(error.value, constraint)


def test_dependency_integrity_and_savepoint_rollback(
    db_session: Session, scope: ProjectScope
) -> None:
    other_project = Project(
        workspace_id=scope.workspace.id,
        name="Other plan",
        status="active",
        created_by=scope.user.id,
    )
    task_defaults = {"status": "todo", "priority": "medium", "created_by": scope.user.id}
    prerequisite = Task(title="Prerequisite", project=scope.project, **task_defaults)
    dependent = Task(title="Dependent", project=scope.project, **task_defaults)
    other_task = Task(title="Other", project=other_project, **task_defaults)
    db_session.add_all([prerequisite, dependent, other_task])
    db_session.flush()
    values = {
        "project_id": scope.project.id,
        "prerequisite_task_id": prerequisite.id,
        "dependent_task_id": dependent.id,
    }
    edge = TaskDependency(**values)
    db_session.add(edge)
    db_session.flush()
    assert isinstance(edge.id, UUID)
    assert edge.created_at.utcoffset() is not None

    for overrides, constraint in (
        ({}, "uq_task_dependencies_edge"),
        ({"dependent_task_id": prerequisite.id}, "ck_task_dependencies_distinct_tasks"),
        ({"prerequisite_task_id": other_task.id}, "fk_task_dependencies_prerequisite"),
        ({"dependent_task_id": other_task.id}, "fk_task_dependencies_dependent"),
    ):
        with pytest.raises(IntegrityError) as error, db_session.begin_nested():
            db_session.execute(insert(TaskDependency).values(**(values | overrides)))
        assert_constraint(error.value, constraint)

    assert db_session.scalars(select(TaskDependency.id)).all() == [edge.id]


def test_proposal_and_evidence_constraints(db_session: Session, scope: ProjectScope) -> None:
    user_id = scope.user.id
    scoped = scope.project.id
    other = Project(
        workspace_id=scope.workspace.id, name="Another plan", status="active", created_by=user_id
    )
    db_session.add(other)
    db_session.flush()
    values = {
        "project_id": scoped,
        "proposal_type": "task_update",
        "title": "Test draft",
        "summary": "Example",
        "schema_version": 1,
        "base_version": 1,
        "proposed_changes": [],
        "state": "draft",
        "created_by": user_id,
    }
    proposal = Proposal(**values)
    document = Document(
        workspace_id=scope.workspace.id,
        project_id=scoped,
        title="Test note",
        source_type="manual_note",
        created_by=user_id,
    )
    db_session.add_all([proposal, document])
    db_session.flush()
    version = DocumentVersion(
        document_id=document.id,
        project_id=scoped,
        version=1,
        content="Example",
        content_hash="example",
        created_by=user_id,
    )
    db_session.add(version)
    db_session.flush()
    values_with_source = {
        "project_id": scoped,
        "proposal_id": proposal.id,
        "document_version_id": version.id,
    }
    db_session.execute(insert(ProposalSource).values(**values_with_source))
    for overrides, constraint in (
        ({"project_id": uuid4()}, "fk_proposals_project"),
        ({"proposal_type": "unknown"}, "ck_proposals_type"),
        ({"state": "unknown"}, "ck_proposals_state"),
        ({"base_version": 0}, "ck_proposals_base_version"),
        ({"schema_version": 0}, "ck_proposals_schema_version"),
        ({"proposed_changes": {"operation": "task"}}, "ck_proposals_operations_array"),
        ({"state": "in_review"}, "ck_proposals_review_entry"),
        ({"applied_at": datetime.now(UTC)}, "ck_proposals_applied_state"),
        (
            {"project_id": other.id, "predecessor_proposal_id": proposal.id},
            "fk_proposals_predecessor",
        ),
    ):
        with pytest.raises(IntegrityError) as error, db_session.begin_nested():
            db_session.execute(insert(Proposal).values(**(values | overrides)))
        assert_constraint(error.value, constraint)
    other_proposal = Proposal(**(values | {"project_id": other.id}))
    db_session.add(other_proposal)
    db_session.flush()
    for overrides, constraint in (
        ({"project_id": other.id, "proposal_id": other_proposal.id}, "fk_proposal_sources_version"),
        ({"proposal_id": other_proposal.id}, "fk_proposal_sources_proposal"),
        ({"excerpt_end": 7}, "ck_proposal_sources_excerpt"),
    ):
        with pytest.raises(IntegrityError) as error, db_session.begin_nested():
            db_session.execute(insert(ProposalSource).values(**(values_with_source | overrides)))
        assert_constraint(error.value, constraint)


def test_approval_upgrade_and_round_trip_preserve_existing_review(
    empty_database: Settings, empty_migration_config: Config
) -> None:
    engine = create_migration_engine(empty_database)
    try:
        command.upgrade(empty_migration_config, "20261221_0005")
        with Session(engine) as db, db.begin():
            user = User(full_name="Existing reviewer", email="review@schema.example")
            db.add(user)
            db.flush()
            workspace = Workspace(name="Existing workspace", created_by=user.id)
            db.add(workspace)
            db.flush()
            project = Project(
                workspace_id=workspace.id,
                name="Existing project",
                created_by=user.id,
                status="active",
            )
            db.add(project)
            db.flush()
            task = Task(
                project=project,
                title="Existing task",
                status="todo",
                priority="medium",
                created_by=user.id,
            )
            document = Document(
                workspace_id=workspace.id,
                project_id=project.id,
                title="Existing evidence",
                source_type="manual_note",
                created_by=user.id,
            )
            db.add_all([task, document])
            db.flush()
            version = DocumentVersion(
                document_id=document.id,
                project_id=project.id,
                version=1,
                content="Synthetic evidence",
                content_hash="fixture",
                created_by=user.id,
            )
            db.add(version)
            db.flush()
            task_id = task.id
            operations = [
                {
                    "operation": "update_task",
                    "task_id": str(task_id),
                    "changes": {"status": "blocked"},
                }
            ]
            proposal_id = db.execute(
                insert(Proposal)
                .values(
                    project_id=project.id,
                    title="Existing review",
                    summary="Frozen proposal",
                    proposal_type="task_update",
                    proposed_changes=operations,
                    schema_version=1,
                    base_version=project.version,
                    state="in_review",
                    created_by=user.id,
                    entered_review_at=datetime.now(UTC),
                )
                .returning(Proposal.id)
            ).scalar_one()
            db.add(
                ProposalSource(
                    project_id=project.id,
                    proposal_id=proposal_id,
                    document_version_id=version.id,
                )
            )
            db.execute(
                insert(WorkspaceAuditEvent).values(
                    workspace_id=workspace.id,
                    project_id=project.id,
                    actor_id=user.id,
                    action="proposal.submitted",
                    entity_id=proposal_id,
                    correlation_id=uuid4(),
                    details={"project_version_before": 1, "project_version_after": 1},
                )
            )
            version_id = version.id

        for _ in range(2):
            command.upgrade(empty_migration_config, "head")
            command.check(empty_migration_config)
            with Session(engine) as db:
                proposal = db.get(Proposal, proposal_id)
                assert proposal is not None and proposal.state == "in_review"
                assert proposal.proposed_changes == operations and proposal.reviewed_sources is None
                assert db.scalars(select(ProposalSource)).one().document_version_id == version_id
                assert db.scalars(select(WorkspaceAuditEvent)).one().entity_id == proposal_id
                assert db.scalars(select(Project)).one().version == 1
                task_row = db.get(Task, task_id)
                assert task_row is not None and task_row.status == "todo"
            command.downgrade(empty_migration_config, "20261221_0005")
            assert not inspect(engine).has_table("approval_decisions")

        command.upgrade(empty_migration_config, "20261221_0006")
        assert not inspect(engine).has_table("planning_attempts")
        command.upgrade(empty_migration_config, "head")
        command.downgrade(empty_migration_config, "20261221_0006")
        assert not inspect(engine).has_table("planning_attempts")
        assert inspect(engine).has_table("approval_decisions")
        with Session(engine) as db:
            source = db.get(DocumentVersion, version_id)
            assert source is not None and source.content == "Synthetic evidence"
            assert db.get(Proposal, proposal_id) is not None

        command.upgrade(empty_migration_config, "head")
        with Session(engine) as db, db.begin():
            proposal = db.get(Proposal, proposal_id)
            assert proposal is not None
            proposal.state = "rejected"
            db.add(
                ApprovalDecision(
                    project_id=proposal.project_id,
                    proposal_id=proposal.id,
                    decided_by=proposal.created_by,
                    decision="rejected",
                    reason="Synthetic migration guard",
                    reviewed_project_version=1,
                )
            )
        with pytest.raises(CommandError, match="PostgreSQL migration failed"):
            command.downgrade(empty_migration_config, "20261221_0005")
        with Session(engine) as db:
            assert db.scalars(select(ApprovalDecision)).one().decision == "rejected"
    finally:
        engine.dispose()


def test_planning_downgrade_preserves_recorded_attempts(
    empty_database: Settings, empty_migration_config: Config
) -> None:
    command.upgrade(empty_migration_config, "head")
    engine = create_migration_engine(empty_database)
    try:
        with Session(engine) as db, db.begin():
            user = User(full_name="Planner", email="planner@schema.example")
            db.add(user)
            db.flush()
            workspace = Workspace(name="Planning workspace", created_by=user.id)
            db.add(workspace)
            db.flush()
            project = Project(
                workspace_id=workspace.id,
                name="Planning project",
                status="planned",
                created_by=user.id,
            )
            db.add(project)
            db.flush()
            document = Document(
                workspace_id=workspace.id,
                project_id=project.id,
                title="Original project brief",
                source_type="project_brief",
                created_by=user.id,
            )
            db.add(document)
            db.flush()
            source = DocumentVersion(
                document_id=document.id,
                project_id=project.id,
                version=1,
                content="Create tasks: Checkout.",
                content_hash="fixture",
                created_by=user.id,
            )
            db.add(source)
            db.flush()
            key = (project.id, user.id, "plan", "planning-migration")
            db.add(
                PlanningAttempt(
                    project_id=project.id,
                    actor_id=user.id,
                    operation="plan",
                    key=key[-1],
                    fingerprint="fixture",
                    source_version_id=source.id,
                    base_version=project.version,
                    expires_at=datetime.now(UTC),
                    options={},
                )
            )
        with pytest.raises(CommandError, match="PostgreSQL migration failed") as error:
            command.downgrade(empty_migration_config, "20261221_0006")
        assert "Cannot downgrade planning history" in str(error.value.__context__)
        with Session(engine) as db:
            assert db.get(PlanningAttempt, key) is not None
        command.check(empty_migration_config)
    finally:
        engine.dispose()


def test_backfill_github_import(empty_database: Settings, empty_migration_config: Config) -> None:
    command.upgrade(empty_migration_config, "20261229_0009")
    engine = create_migration_engine(empty_database)
    try:
        with Session(engine) as db, db.begin():
            scope = add_scope(db)
            cid = uuid4()
            now = datetime.now(UTC)
            db.add(
                Connection(
                    project_id=scope.project.id,
                    workspace_id=scope.workspace.id,
                    connection_id=cid,
                    connected_at=now,
                    repository="example/orbit",
                    repository_id=77,
                )
            )
            db.flush()
            db.add(
                Receipt(
                    project_id=scope.project.id,
                    actor_id=scope.user.id,
                    connection_id=cid,
                    request_id=uuid4(),
                    page=1,
                    imported=1,
                    skipped=0,
                    scanned=1,
                )
            )
            db.add(
                Snapshot(
                    project_id=scope.project.id,
                    repository_id=77,
                    number=42,
                    external_id=100,
                    title="Blocker",
                    body="OAuth",
                    state="open",
                    labels=[],
                    assignees=[],
                    created_at=now,
                    updated_at=now,
                )
            )
        command.upgrade(empty_migration_config, "head")
        with Session(engine) as db:
            version = db.scalars(select(DocumentVersion)).one()
            assert version.content == "Blocker\n\nOAuth\n\nState: open"
            assert db.scalars(select(RevisionData)).one().version_id == version.id
        with pytest.raises((CommandError, RuntimeError)):
            command.downgrade(empty_migration_config, "20261229_0009")
        command.check(empty_migration_config)
    finally:
        engine.dispose()


def test_keyword_index_upgrade_and_downgrade_preserve_note_history(
    empty_database: Settings, empty_migration_config: Config
) -> None:
    command.upgrade(empty_migration_config, "20261221_0007")
    engine = create_migration_engine(empty_database)
    original = "  📝 Authentication test notes\r\n"
    try:
        with Session(engine) as db, db.begin():
            data = add_scope(db)
            note = Document(
                project_id=data.project.id,
                workspace_id=data.workspace.id,
                created_by=data.user.id,
                title="Keyword migration",
                source_type="manual_note",
            )
            db.add(note)
            db.flush()
            for number, content in enumerate((original, "Updated notes"), 1):
                db.add(
                    DocumentVersion(
                        document_id=note.id,
                        project_id=data.project.id,
                        created_by=data.user.id,
                        version=number,
                        content=content,
                        content_hash=f"history-{number}",
                    )
                )
        for revision in ("20261222_0008", "20261221_0007", "20261222_0008"):
            if revision == "20261221_0007":
                command.downgrade(empty_migration_config, revision)
            else:
                command.upgrade(empty_migration_config, revision)
                # Metadata includes later revisions. Compare it only at the current head.
                command.upgrade(empty_migration_config, "head")
                command.check(empty_migration_config)
            indexes = {index["name"] for index in inspect(engine).get_indexes("document_versions")}
            assert ("ix_document_versions_keywords" in indexes) == (revision == "20261222_0008")
            with Session(engine) as db:
                versions = db.scalars(
                    select(DocumentVersion).order_by(DocumentVersion.version)
                ).all()
                assert [(item.version, item.content, item.content_hash) for item in versions] == [
                    (1, original, "history-1"),
                    (2, "Updated notes", "history-2"),
                ]
    finally:
        engine.dispose()


def test_review_decision_and_audit_constraints(db_session: Session, scope: ProjectScope) -> None:
    project_id = scope.project.id
    actor_id = scope.user.id
    common = {
        "project_id": project_id,
        "proposal_type": "task_update",
        "title": "Test review",
        "summary": "Synthetic review",
        "schema_version": 1,
        "base_version": 1,
        "proposed_changes": [],
        "state": "in_review",
        "created_by": actor_id,
        "entered_review_at": datetime.now(UTC),
    }
    proposal, other = Proposal(**common), Proposal(**common)
    db_session.add_all([proposal, other])
    db_session.flush()
    values = {
        "project_id": project_id,
        "proposal_id": proposal.id,
        "decided_by": actor_id,
        "decision": "approved",
        "reviewed_project_version": 1,
    }
    for overrides, constraint in (
        ({"decision": "unknown"}, "ck_approval_decisions_type_reason"),
        ({"decision": "changes_requested", "reason": " "}, "ck_approval_decisions_type_reason"),
        ({"decision": "rejected"}, "ck_approval_decisions_type_reason"),
        ({"reviewed_project_version": 0}, "ck_approval_decisions_version"),
        ({"decided_by": uuid4()}, "fk_approval_decisions_actor"),
        ({"project_id": uuid4()}, "fk_approval_decisions_proposal"),
    ):
        with pytest.raises(IntegrityError) as failure, db_session.begin_nested():
            db_session.execute(insert(ApprovalDecision).values(**(values | overrides)))
        assert_constraint(failure.value, constraint)
    decision_id = db_session.execute(
        insert(ApprovalDecision).values(**values).returning(ApprovalDecision.id)
    ).scalar_one()
    with pytest.raises(IntegrityError) as failure, db_session.begin_nested():
        db_session.execute(
            insert(ApprovalDecision).values(
                **(
                    values
                    | {
                        "decision": "rejected",
                        "reason": "Duplicate terminal outcome",
                    }
                )
            )
        )
    assert_constraint(failure.value, "uq_approval_decisions_proposal")

    audit = {
        "workspace_id": scope.workspace.id,
        "project_id": project_id,
        "actor_id": actor_id,
        "entity_id": proposal.id,
        "proposal_id": proposal.id,
        "decision_id": decision_id,
        "action": "proposal.applied",
        "correlation_id": uuid4(),
        "details": {},
    }
    for audit_overrides, constraint in (
        ({"proposal_id": None}, "ck_workspace_audit_review_scope"),
        ({"project_id": None}, "ck_workspace_audit_review_scope"),
        ({"proposal_id": other.id, "entity_id": other.id}, "fk_workspace_audit_decision"),
        ({"workspace_id": scope.other_workspace.id}, "fk_workspace_audit_scoped_project"),
    ):
        with pytest.raises(IntegrityError) as failure, db_session.begin_nested():
            db_session.execute(insert(WorkspaceAuditEvent).values(**(audit | audit_overrides)))
        assert_constraint(failure.value, constraint)
    db_session.execute(insert(WorkspaceAuditEvent).values(**audit))
    with pytest.raises(IntegrityError) as failure, db_session.begin_nested():
        db_session.execute(insert(WorkspaceAuditEvent).values(**audit))
    assert isinstance(failure.value.orig, DriverIntegrityError)
    assert failure.value.orig.diag.constraint_name in {
        "uq_workspace_audit_applied_proposal",
        "uq_workspace_audit_decision",
    }
    connection = db_session.connection()
    index = next(
        item
        for item in inspect(connection).get_indexes("workspace_audit_events")
        if item["name"] == "uq_workspace_audit_applied_proposal"
    )
    assert index["unique"] and index["column_names"] == ["proposal_id"]
    assert "proposal.applied" in str(index["dialect_options"]["postgresql_where"])
