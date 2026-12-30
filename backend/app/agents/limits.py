"""Limit transaction waits and keep the request session alive until its worker exits."""

from asyncio import CancelledError, create_task, shield
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import ParamSpec, TypeVar

from sqlalchemy import Connection, event
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, SessionTransaction
from starlette.concurrency import run_in_threadpool

from app.api.errors import APIError

P = ParamSpec("P")
T = TypeVar("T")


async def call(function: Callable[P, T], *args: P.args, **kwargs: P.kwargs) -> T:
    """An asyncio cancellation cannot stop a synchronous SQLAlchemy transaction."""
    worker = create_task(run_in_threadpool(function, *args, **kwargs))
    try:
        return await shield(worker)
    except CancelledError:
        # Do not let FastAPI close the connection underneath an in-flight worker.
        try:
            await worker
        finally:
            raise


def _limit(session: Session, transaction: SessionTransaction, connection: Connection) -> None:
    if not transaction.nested:
        connection.exec_driver_sql("SET LOCAL lock_timeout = '5s'")
        connection.exec_driver_sql("SET LOCAL statement_timeout = '10s'")


@contextmanager
def transaction_limits(db: Session) -> Iterator[None]:
    """Install bounds only on this request's workflow transactions."""
    event.listen(db, "after_begin", _limit)
    try:
        yield
    except DBAPIError as error:
        if getattr(error.orig, "sqlstate", None) in ("55P03", "57014"):
            raise APIError(504, "WORKFLOW_TIMEOUT") from None
        raise
    finally:
        event.remove(db, "after_begin", _limit)
