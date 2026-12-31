"""One bounded sample in a newly created project. No external data or actions."""

from sqlalchemy.orm import Session

from app.models import Project, Task
from app.plans.dependency_schemas import DependencyCreate
from app.plans.dependency_service import dependency_values, stage_add_dependency
from app.plans.service import record_plan_change
from app.plans.task_schemas import TaskCreate, TaskStatus
from app.plans.task_service import stage_create_task, task_values
from app.workspaces import WorkspaceChange


def populate_sample(db: Session, project: Project, change: WorkspaceChange) -> None:
    tasks: list[Task] = []
    for title in ("Authentication", "Checkout", "Account", "Release", "Update release notes"):
        task = stage_create_task(
            db,
            project,
            change.actor_id,
            TaskCreate(title=title, status=TaskStatus.BLOCKED if not tasks else TaskStatus.TODO),
        )
        record_plan_change(db, change, project, "task.created", task.id, None, task_values(task))
        tasks.append(task)
    for before, after in ((0, 1), (0, 2), (1, 3), (2, 3)):
        edge = stage_add_dependency(
            db,
            project,
            DependencyCreate(
                prerequisite_task_id=tasks[before].id, dependent_task_id=tasks[after].id
            ),
        )
        record_plan_change(
            db, change, project, "dependency.created", edge.id, None, dependency_values(edge)
        )
