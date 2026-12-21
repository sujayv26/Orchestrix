"""Load synthetic project and dependency fixtures into a local or test database."""

from argparse import ArgumentParser
from secrets import token_urlsafe
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth import Passwords
from app.core.config import Settings
from app.core.database import create_migration_engine
from app.models import Membership, Project, Task, TaskDependency, User, Workspace

_DEMO_TASKS = (
    ("authentication", "Authentication", "high"),
    ("checkout", "Checkout", "high"),
    ("qa", "Quality Assurance", "medium"),
    ("marketing", "Marketing", "low"),
)
_DEMO_ROLES = ("manager", "contributor", "viewer")


def _fixture_id(name: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"urn:orchestrix:development-fixture:{name}")


def seed_demo(session: Session) -> None:
    """Insert the synthetic initial plan in the caller's transaction."""
    manager = _fixture_id("user:manager")
    contributor = _fixture_id("user:contributor")
    viewer = _fixture_id("user:viewer")
    alpha = _fixture_id("workspace:alpha")
    beta = _fixture_id("workspace:beta")
    project = _fixture_id("project:ecommerce")

    session.execute(
        insert(User).on_conflict_do_nothing(index_elements=[User.id]),
        [
            {
                "id": user_id,
                "full_name": f"Demo {role.title()}",
                "email": f"{role}@orchestrix.invalid",
            }
            for user_id, role in (
                (manager, "manager"),
                (contributor, "contributor"),
                (viewer, "viewer"),
            )
        ],
    )
    session.execute(
        insert(Workspace).on_conflict_do_nothing(index_elements=[Workspace.id]),
        [
            {"id": alpha, "name": "Workspace Alpha", "created_by": manager},
            {"id": beta, "name": "Workspace Beta", "created_by": contributor},
        ],
    )
    workspace = session.scalars(
        select(Workspace).where(Workspace.id == alpha).with_for_update()
    ).one()
    session.execute(
        insert(Membership).on_conflict_do_nothing(
            index_elements=[Membership.workspace_id, Membership.user_id]
        ),
        [
            {"workspace_id": workspace, "user_id": user, "role": role, "is_workspace_admin": admin}
            for workspace, user, role, admin in (
                (alpha, manager, "manager", True),
                (alpha, contributor, "contributor", False),
                (alpha, viewer, "viewer", False),
                (beta, contributor, "manager", True),
            )
        ],
    )
    session.execute(
        insert(Project).on_conflict_do_nothing(index_elements=[Project.id]),
        {
            "id": project,
            "workspace_id": alpha,
            "name": "Sample E-commerce",
            "status": "active",
            "created_by": manager,
        },
    )
    plan = session.scalars(select(Project).where(Project.id == project).with_for_update()).one()
    if (
        workspace.archived_at is not None
        or plan.workspace_id != alpha
        or plan.archived_at is not None
        or plan.version != 1
    ):
        return

    task_ids = {key: _fixture_id(f"task:{key}") for key, _, _ in _DEMO_TASKS}
    session.execute(
        insert(Task).on_conflict_do_nothing(index_elements=[Task.id]),
        [
            {
                "id": task_ids[key],
                "workspace_id": alpha,
                "project_id": project,
                "title": title,
                "status": "todo",
                "priority": priority,
                "assigned_to": contributor,
                "created_by": manager,
            }
            for key, title, priority in _DEMO_TASKS
        ],
    )
    # Only initialize an empty graph at the seed baseline, including legacy seed rows.
    # Later edits and any preexisting edges are left as the project owner set them.
    active_ids = set(
        session.scalars(
            select(Task.id).where(
                Task.id.in_(task_ids.values()),
                Task.project_id == project,
                Task.workspace_id == alpha,
                Task.archived_at.is_(None),
            )
        )
    )
    if (
        active_ids != set(task_ids.values())
        or session.scalar(
            select(TaskDependency.id).where(TaskDependency.project_id == project).limit(1)
        )
        is not None
    ):
        return
    session.add_all(
        TaskDependency(
            id=_fixture_id(f"dependency:{source}:{target}"),
            project_id=project,
            prerequisite_task_id=task_ids[source],
            dependent_task_id=task_ids[target],
        )
        for source, target in (("authentication", "checkout"), ("checkout", "qa"))
    )


def provision_demo_logins(session: Session) -> dict[str, str]:
    """Provision only active, credentialless seed identities inside the caller's transaction."""
    passwords = Passwords()
    created: dict[str, str] = {}
    for role in _DEMO_ROLES:
        email = f"{role}@orchestrix.invalid"
        user = session.get(User, _fixture_id(f"user:{role}"), with_for_update=True)
        if (
            user is not None
            and user.email == email
            and user.is_active
            and user.password_hash is None
        ):
            password = token_urlsafe(24)
            user.password_hash = passwords.hash(SecretStr(password))
            created[email] = password
    return created


def main() -> None:
    """Run the seed transaction against the configured development or test target."""
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "--with-logins", action="store_true", help="Generate one-time demo credentials"
    )
    options = parser.parse_args()
    settings = Settings()
    if settings.environment == "production":
        raise SystemExit("Demo fixtures are available in local and testing environments.")
    if settings.database_password is None:
        raise SystemExit("Configure the PostgreSQL password before loading demo fixtures.")

    engine = create_migration_engine(settings)
    credentials: dict[str, str] = {}
    try:
        with Session(engine) as session, session.begin():
            seed_demo(session)
            if options.with_logins:
                credentials = provision_demo_logins(session)
    except SQLAlchemyError as exc:
        raise SystemExit(f"Demo fixture loading failed ({type(exc).__name__}).") from None
    finally:
        engine.dispose()
    print("Demo fixtures are available.")
    if options.with_logins and not credentials:
        print("No new demo passwords were created. Existing passwords were preserved.")
    for email, password in credentials.items():
        print(f"{email}  {password}")


if __name__ == "__main__":
    main()
