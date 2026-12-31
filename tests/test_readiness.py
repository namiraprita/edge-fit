from datetime import UTC, date, datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest

from edgefit.domain.readiness import DailyReading, readiness
from edgefit.domain.workout import Measurements, Sport, Workout
from edgefit.infrastructure.garmin import fetch_readings
from edgefit.infrastructure.sqlite import SQLiteWorkoutRepository

TODAY = date(2025, 4, 3)
ZONE = ZoneInfo("UTC")


def prior(n=10):
    return [DailyReading(TODAY - timedelta(days=i), 28800, 60, 55) for i in range(1, n + 1)]


def workout(days_ago, sport=Sport.RUNNING, high=0):
    start = datetime(2025, 4, 3, 1, tzinfo=UTC) - timedelta(days=days_ago)
    return Workout(
        sport,
        start,
        timedelta(hours=1),
        measurements=Measurements(zones_s=(600, 600, 600, high, 0)),
    )


def test_missing_today_is_not_forward_filled():
    report = readiness(
        prior(30) + [DailyReading(TODAY + timedelta(days=1), 600)], [], TODAY, ZONE
    )
    assert report["latest"] == "2025-04-02"
    sleep = report["metrics"]["sleep_s"]
    assert sleep["value"] is None and sleep["count"] == 28
    assert sleep["typical"] == 28800 and not sleep["flag"]
    assert report["plans"]["rested"][0] == "Keep it easy"


def test_sparse_and_empty_history():
    assert readiness([], [], TODAY, ZONE)["latest"] is None
    metric = readiness(prior(6) + [DailyReading(TODAY, 10000)], [], TODAY, ZONE)["metrics"][
        "sleep_s"
    ]
    assert metric["typical"] is None and not metric["flag"]


def test_personal_comparison_and_checkin_precedence():
    report = readiness(prior() + [DailyReading(TODAY, 20000, 70, 55)], [], TODAY, ZONE)
    assert report["metrics"]["sleep_s"]["flag"]
    assert report["metrics"]["resting_bpm"]["flag"]
    assert not report["metrics"]["hrv_ms"]["flag"]
    assert report["plans"]["rested"][0] == "Consider a rest day"
    assert report["plans"]["pain"][0] == "Pause training"
    assert report["plans"]["tired"][0] == "Make today a rest day"


def test_recent_training_and_local_calendar():
    readings = prior() + [DailyReading(TODAY, 28800, 60, 55)]

    def plan(sessions, zone=ZONE):
        return readiness(readings, sessions, TODAY, zone)["plans"]["rested"][0]

    assert plan([]) == "Follow your usual plan"
    assert plan([workout(0, Sport.STRENGTH)]) == "Keep it easy"
    assert (
        plan([workout(0, Sport.STRENGTH)], ZoneInfo("America/New_York")) == "Vary your session"
    )
    assert plan([workout(1, Sport.MUAY_THAI)]) == "Keep it easy"
    assert plan([workout(i) for i in range(7)]) == "Consider a rest day"
    assert plan([workout(1, high=600)] + [workout(i) for i in range(2, 10)]) == "Keep it easy"


def test_garmin_daily_merge_and_replay(tmp_path):
    stamp = TODAY.isoformat()
    with patch(
        "edgefit.infrastructure.garmin._request",
        side_effect=[
            {"access_token": "fake"},
            [{}, {"calendarDate": stamp, "sleepTimeSeconds": 28800, "napTimeSeconds": 300}],
            {"data": [{"calendarDate": stamp, "heartRate": {"restingValue": 56}}]},
            {"hrvSummaries": [{"calendarDate": stamp, "lastNightAvg": 45, "weeklyAvg": 70}]},
        ],
    ) as request:
        readings = fetch_readings("synthetic", TODAY)
        assert "startDate=2025-03-06&endDate=2025-04-03" in request.call_args_list[1].args[1]
    assert readings == [DailyReading(TODAY, 28800, 56, 45)]
    store = SQLiteWorkoutRepository(tmp_path / "test.db")
    store.save_readings(readings)
    store.save_readings([DailyReading(TODAY, resting_bpm=58)])
    assert store.daily_readings() == [DailyReading(TODAY, 28800, 58, 45)]


def test_garmin_empty_endpoints():
    with patch(
        "edgefit.infrastructure.garmin._request",
        side_effect=[{"access_token": "fake"}, [], {"data": []}, None],
    ):
        assert fetch_readings("synthetic", TODAY) == []


@pytest.mark.parametrize("seconds", [0, -1, True, 86401])
def test_reject_invalid_sleep(seconds):
    with pytest.raises(ValueError):
        DailyReading(TODAY, seconds)
