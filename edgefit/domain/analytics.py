from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from edgefit.domain.workout import Sport, Workout


@dataclass(frozen=True)
class Totals:
    sessions: int
    active_days: int
    duration_seconds: float

    def change_from(self, previous: "Totals") -> "Totals":
        return Totals(
            self.sessions - previous.sessions,
            self.active_days - previous.active_days,
            self.duration_seconds - previous.duration_seconds,
        )


@dataclass(frozen=True)
class WeeklyReport:
    week_start: str
    timezone: str
    current: Totals
    by_sport: dict[Sport, Totals]
    previous: Totals
    change: Totals


def weekly_report(workouts: Iterable[Workout], day: date, zone: ZoneInfo) -> WeeklyReport:
    """Compare Monday calendar weeks, assigning full sessions by local start."""
    monday = day - timedelta(days=day.weekday())
    week = timedelta(weeks=1)
    current, previous = [], []
    groups: dict[Sport, list[Workout]] = {}
    for session in workouts:
        local_day = session.started_at.astimezone(zone).date()
        offset = local_day - monday
        if timedelta(0) <= offset < week:
            current.append(session)
            groups.setdefault(session.sport, []).append(session)
        elif -week <= offset < timedelta(0):
            previous.append(session)

    def totals(sessions: list[Workout]) -> Totals:
        days = {s.started_at.astimezone(zone).date() for s in sessions}
        duration = sum((s.duration for s in sessions), timedelta())
        return Totals(len(sessions), len(days), duration.total_seconds())

    now, prior = totals(current), totals(previous)
    return WeeklyReport(
        monday.isoformat(),
        zone.key,
        now,
        {sport: totals(groups[sport]) for sport in sorted(groups)},
        prior,
        now.change_from(prior),
    )
