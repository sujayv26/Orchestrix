"""Structured operational logs for the Orchestrix API."""

import json
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import ClassVar

logger = logging.getLogger("orchestrix")


class JsonFormatter(logging.Formatter):
    """Serialize a bounded set of operational log fields."""

    event_fields: ClassVar[tuple[str, ...]] = (
        "correlation_id",
        "method",
        "route",
        "status_code",
        "duration_ms",
        "exception_type",
        "error_code",
        "provider",
        "model",
        "attempt",
        "outcome",
        "input_tokens",
        "output_tokens",
    )

    def format(self, record: logging.LogRecord) -> str:
        data = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }
        for field in self.event_fields:
            if field in record.__dict__:
                data[field] = record.__dict__[field]
        return json.dumps(data, ensure_ascii=True)


@contextmanager
def application_logging(level: str) -> Iterator[None]:
    """Configure the application logger for the lifespan of the API."""
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    previous_level, previous_propagation = logger.level, logger.propagate
    logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
    try:
        yield
    finally:
        logger.removeHandler(handler)
        handler.close()
        logger.setLevel(previous_level)
        logger.propagate = previous_propagation
