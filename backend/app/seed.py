"""Load synthetic Milestone 1.3 fixtures into a local or test database."""

from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import create_migration_engine
from app.models import Membership, Project, Task, User, Workspace


def _fixture_id(name: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"urn:orchestrix:development-fixture:{name}")


def seed_demo(session: Session) -> None:
    """Insert a fixed set of identities, workspaces and tasks in the caller's transaction."""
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
    session.execute(
        insert(Task).on_conflict_do_nothing(index_elements=[Task.id]),
        [
            {
                "id": _fixture_id(f"task:{key}"),
                "workspace_id": alpha,
                "project_id": project,
                "title": title,
                "status": "todo",
                "priority": priority,
                "assigned_to": contributor,
                "created_by": manager,
            }
            for key, title, priority in (
                ("authentication", "Authentication", "high"),
                ("checkout", "Checkout", "high"),
                ("qa", "Quality Assurance", "medium"),
                ("marketing", "Marketing", "low"),
            )
        ],
    )


def main() -> None:
    """Run the seed transaction against the configured development or test target."""
    settings = Settings()
    if settings.environment == "production":
        raise SystemExit("Demo fixtures are available in local and testing environments.")
    if settings.database_password is None:
        raise SystemExit("Configure the PostgreSQL password before loading demo fixtures.")

    engine = create_migration_engine(settings)
    try:
        with Session(engine) as session, session.begin():
            seed_demo(session)
    except SQLAlchemyError as exc:
        raise SystemExit(f"Demo fixture loading failed ({type(exc).__name__}).") from None
    finally:
        engine.dispose()
    print("Demo fixtures are available.")


if __name__ == "__main__":
    main()
