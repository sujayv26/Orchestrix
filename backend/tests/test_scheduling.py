"""Verify comparable delay and slack without inventing calendar conversions."""

import pytest

from app.plans.scheduling import DurationUnit, ScheduleDuration, assess_slack


@pytest.mark.parametrize(
    ("delay", "slack", "remaining"), [(5, 10, 0), (10, 10, 0), (20, 10, 10), (0, 0, 0)]
)
def test_calculates_floor_at_zero(delay: int, slack: int, remaining: int) -> None:
    unit = DurationUnit.MINUTES
    assessment = assess_slack(ScheduleDuration(delay, unit), ScheduleDuration(slack, unit))
    assert assessment.status == "calculated"
    assert assessment.remaining_delay == ScheduleDuration(remaining, unit)


def test_preserves_day_unit_and_rejects_incomparable_units() -> None:
    delay = ScheduleDuration(3, DurationUnit.WORKING_DAYS)
    slack = ScheduleDuration(2, DurationUnit.WORKING_DAYS)
    assert assess_slack(delay, slack).remaining_delay == ScheduleDuration(
        1, DurationUnit.WORKING_DAYS
    )
    for other in (DurationUnit.CALENDAR_DAYS, DurationUnit.MINUTES):
        with pytest.raises(ValueError, match="same unit"):
            assess_slack(delay, ScheduleDuration(2, other))


def test_reports_incomplete_inputs_and_rejects_invalid_duration() -> None:
    duration = ScheduleDuration(4, DurationUnit.MINUTES)
    for delay, slack in ((None, duration), (duration, None), (None, None)):
        assessment = assess_slack(delay, slack)
        assert assessment.status == "insufficient_information"
        assert assessment.remaining_delay is None

    for value in (-3, True):
        with pytest.raises(ValueError, match="nonnegative integers"):
            ScheduleDuration(value, DurationUnit.MINUTES)
    with pytest.raises(ValueError, match="Unsupported"):
        ScheduleDuration(1, "hours")  # type: ignore[arg-type]
