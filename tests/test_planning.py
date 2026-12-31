from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from edgefit.domain.planning import draft_week
from edgefit.domain.workout import Sport, Workout

TODAY = datetime(2026, 1, 5, 12, tzinfo=UTC)


def workout(offset, sport=Sport.RUNNING):
    return Workout(sport, TODAY + timedelta(days=offset), timedelta(minutes=30))


def plan(rows):
    return draft_week(rows, TODAY.date(), ZoneInfo("UTC"))


def test_requires_distinct_recent_days_and_excludes_future():
    rows = [workout(i) for i in (-62, -6, -6, 1)]
    assert not any(r["sport"] for r in plan(rows))
    draft = plan(rows + [workout(-13)])
    assert len(draft) == 7
    assert draft[0] == {"day": "2026-01-06", "sport": "running", "matches": 2}


def test_spaces_sessions_including_today_and_limits_frequency():
    draft = plan([workout(-i) for i in range(28)])
    assert not draft[0]["sport"]
    assert all(not (a["sport"] and b["sport"]) for a, b in zip(draft, draft[1:], strict=False))
    walks = plan([workout(-i, Sport.WALKING) for i in range(28)])
    assert sum(bool(r["sport"]) for r in walks) == 4
