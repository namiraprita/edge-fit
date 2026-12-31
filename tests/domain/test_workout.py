from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from edgefit.domain.workout import Sport, Workout

START = datetime(2025, 1, 1, 9, tzinfo=UTC)
DURATION = timedelta(minutes=30)


@pytest.mark.parametrize("sport", list(Sport))
def test_completed_session(sport):
    workout = Workout(sport, START, DURATION)
    assert (workout.sport, workout.started_at, workout.duration) == (sport, START, DURATION)
    assert isinstance(workout.id, UUID)


def test_identity_can_be_restored():
    original = Workout(Sport.YOGA, START, DURATION)
    assert original.id != Workout(Sport.YOGA, START, DURATION).id
    assert original == Workout(Sport.YOGA, START, DURATION, id=original.id)


def test_session_is_immutable():
    with pytest.raises(FrozenInstanceError):
        Workout(Sport.BOXING, START, DURATION).duration = timedelta(0)


@pytest.mark.parametrize("seconds", [0, -1])
def test_rejects_nonpositive_duration(seconds):
    with pytest.raises(ValueError, match="positive"):
        Workout(Sport.STRENGTH, START, timedelta(seconds=seconds))


def test_rejects_ambiguous_local_time():
    with pytest.raises(ValueError, match="timezone-aware"):
        Workout(Sport.RUNNING, START.replace(tzinfo=None), DURATION)


@pytest.mark.parametrize(
    ("field", "invalid"),
    [("sport", "running"), ("duration", 30), ("started_at", "09:00"), ("id", 42)],
)
def test_rejects_unparsed_fields(field, invalid):
    fields = dict(sport=Sport.MUAY_THAI, started_at=START, duration=DURATION)
    fields[field] = invalid
    with pytest.raises(TypeError, match=field):
        Workout(**fields)
