"""Verify repeatable fixtures without enabling local password authentication."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Membership, Project, Task, User, Workspace
from app.seed import seed_demo


def test_seed_is_repeatable_and_preserves_edits(db_session: Session) -> None:
    seed_demo(db_session)
    db_session.commit()

    original_tasks = {task.title: task for task in db_session.scalars(select(Task))}
    assert set(original_tasks) == {"Authentication", "Checkout", "Quality Assurance", "Marketing"}
    task_ids = {task.id for task in original_tasks.values()}
    original_tasks["Marketing"].priority = "medium"
    db_session.commit()

    seed_demo(db_session)
    db_session.commit()
    tasks = list(db_session.scalars(select(Task)))
    assert len(tasks) == 4
    assert {task.id for task in tasks} == task_ids
    assert next(task.priority for task in tasks if task.title == "Marketing") == "medium"

    users = list(db_session.scalars(select(User).where(User.email.endswith("@orchestrix.invalid"))))
    assert {user.email for user in users} == {
        "contributor@orchestrix.invalid",
        "manager@orchestrix.invalid",
        "viewer@orchestrix.invalid",
    }
    assert all(user.is_active and user.password_hash is None for user in users)
    workspaces = list(db_session.scalars(select(Workspace)))
    assert {workspace.name for workspace in workspaces} == {"Workspace Alpha", "Workspace Beta"}
    names = {workspace.id: workspace.name for workspace in workspaces}
    emails = {user.id: user.email for user in users}
    memberships = list(db_session.scalars(select(Membership)))
    assert {
        (
            names[membership.workspace_id],
            emails[membership.user_id],
            membership.role,
            membership.is_workspace_admin,
        )
        for membership in memberships
    } == {
        ("Workspace Alpha", "manager@orchestrix.invalid", "manager", True),
        ("Workspace Alpha", "contributor@orchestrix.invalid", "contributor", False),
        ("Workspace Alpha", "viewer@orchestrix.invalid", "viewer", False),
        ("Workspace Beta", "contributor@orchestrix.invalid", "manager", True),
    }
    assert len(memberships) == 4
    project = db_session.scalars(select(Project)).one()
    assert project.name == "Sample E-commerce"
    assert project.version == 1
    assert names[project.workspace_id] == "Workspace Alpha"
    assert all(
        task.project_id == project.id and task.workspace_id == project.workspace_id
        for task in tasks
    )
