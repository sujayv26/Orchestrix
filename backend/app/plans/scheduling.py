"""Slack calculations for explicit, comparable durations."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal


class DurationUnit(StrEnum):
    MINUTES = "minutes"
    CALENDAR_DAYS = "calendar_days"
    WORKING_DAYS = "working_days"


@dataclass(frozen=True)
class ScheduleDuration:
    value: int
    unit: DurationUnit

    def __post_init__(self) -> None:
        if type(self.value) is not int or self.value < 0:
            raise ValueError("Schedule durations require nonnegative integers")
        if not isinstance(self.unit, DurationUnit):
            raise ValueError("Unsupported schedule duration unit")


@dataclass(frozen=True)
class SlackAssessment:
    status: Literal["calculated", "insufficient_information"]
    remaining_delay: ScheduleDuration | None


def assess_slack(delay: ScheduleDuration | None, slack: ScheduleDuration | None) -> SlackAssessment:
    """Subtract explicit slack from delay in the same unit, without deriving dates."""
    if delay is None or slack is None:
        return SlackAssessment("insufficient_information", None)
    if delay.unit != slack.unit:
        raise ValueError("Delay and slack must use the same unit")
    return SlackAssessment(
        "calculated", ScheduleDuration(max(0, delay.value - slack.value), delay.unit)
    )
