from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Protocol

from edgefit.domain.workout import Workout


class WorkoutRepository(Protocol):
    def insert_batch(self, workouts: Sequence[Workout]) -> int:
        """Atomically insert new sessions, skipping identical IDs and rejecting conflicts."""
        ...

    def list_all(self) -> list[Workout]:
        """Return sessions in chronological order."""
        ...


@dataclass(frozen=True)
class ImportResult:
    inserted: int
    skipped: int


def import_workouts(repository: WorkoutRepository, workouts: Sequence[Workout]) -> ImportResult:
    inserted = repository.insert_batch(workouts)
    return ImportResult(inserted, len(workouts) - inserted)


def import_device_sessions(
    repository: WorkoutRepository, workouts: Sequence[Workout]
) -> ImportResult:
    """CSV elapsed times can lose subsecond precision compared with FIT and API data."""
    existing = {w.id: w for w in repository.list_all()}
    reconciled = []
    for workout in workouts:
        old = existing.get(workout.id)
        if (
            old
            and old.sport == workout.sport
            and old.started_at == workout.started_at
            and abs((old.duration - workout.duration).total_seconds()) < 1
        ):
            reconciled.append(replace(old, measurements=workout.measurements))
        else:
            reconciled.append(workout)
    return import_workouts(repository, reconciled)
