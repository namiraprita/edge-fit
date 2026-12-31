from datetime import date
from zoneinfo import ZoneInfo

from edgefit.application.workouts import WorkoutRepository
from edgefit.domain.analytics import WeeklyReport, weekly_report


def summarize_week(repository: WorkoutRepository, day: date, zone: ZoneInfo) -> WeeklyReport:
    return weekly_report(repository.list_all(), day, zone)
