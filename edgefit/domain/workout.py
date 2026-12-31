from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum
from math import isfinite
from uuid import UUID, uuid4


class Sport(StrEnum):
    RUNNING = "running"
    WALKING = "walking"
    INDOOR_CARDIO = "indoor_cardio"
    INDOOR_CYCLING = "indoor_cycling"
    OPEN_WATER_SWIMMING = "open_water_swimming"
    BARRYS = "barrys"
    STRENGTH = "strength"
    YOGA = "yoga"
    BOXING = "boxing"
    MUAY_THAI = "muay_thai"


@dataclass(frozen=True, slots=True)
class Measurements:
    distance_m: float | None = None
    timer_s: float | None = None
    load: float | None = None
    zones_s: tuple[float, ...] | None = None

    def __post_init__(self):
        if self.zones_s is not None and len(self.zones_s) != 5:
            raise ValueError("Expected five heart-rate zones")
        for value in (self.distance_m, self.timer_s, self.load, *(self.zones_s or ())):
            if value is not None and (
                type(value) not in (int, float) or not isfinite(value) or value < 0
            ):
                raise ValueError("Expected a finite nonnegative measurement")
        if self.zones_s is not None and None in self.zones_s:
            raise ValueError("Incomplete heart-rate zones")


@dataclass(frozen=True, slots=True)
class Workout:
    """A completed session with an identity independent of its data source."""

    sport: Sport
    started_at: datetime
    duration: timedelta
    id: UUID = field(default_factory=uuid4)
    measurements: Measurements = Measurements()

    def __post_init__(self) -> None:
        if not isinstance(self.sport, Sport):
            raise TypeError("sport must be a Sport")
        if not isinstance(self.id, UUID):
            raise TypeError("id must be a UUID")
        if not isinstance(self.started_at, datetime):
            raise TypeError("started_at must be a datetime")
        if self.started_at.utcoffset() is None:
            raise ValueError("started_at must be timezone-aware")
        if not isinstance(self.duration, timedelta):
            raise TypeError("duration must be a timedelta")
        if self.duration <= timedelta(0):
            raise ValueError("duration must be positive")
