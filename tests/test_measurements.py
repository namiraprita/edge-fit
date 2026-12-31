from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest

from edgefit.application.workouts import import_device_sessions
from edgefit.domain.workout import Measurements, Sport, Workout
from edgefit.infrastructure.garmin import fetch_activities, read_csv
from edgefit.infrastructure.sqlite import SQLiteWorkoutRepository


def test_backfill_preserves_other_fields_and_conflicts_are_atomic(tmp_path):
    db = SQLiteWorkoutRepository(tmp_path / "test.db")
    base = Workout(Sport.RUNNING, datetime(2026, 1, 1, tzinfo=UTC), timedelta(hours=1))
    db.insert_batch([base])
    measured = replace(base, measurements=Measurements(5000, 1800))
    assert import_device_sessions(db, [measured]).inserted == 0
    extra = replace(base, measurements=Measurements(zones_s=(10, 20, 30, 40, 50)))
    import_device_sessions(db, [extra])
    import_device_sessions(db, [base])
    result = db.list_all()
    assert result[0].measurements == Measurements(5000, 1800, None, (10, 20, 30, 40, 50))
    with pytest.raises(ValueError):
        db.insert_batch(
            [replace(base, measurements=Measurements(42)), replace(base, sport=Sport.YOGA)]
        )
    assert db.list_all() == result


def test_import_respects_distance_unit_and_ambiguous_track(tmp_path):
    file = tmp_path / "test.csv"
    file.write_text(
        "Activity Type,Date,Elapsed Time,Distance,Time,Avg Pace\n"
        "Running,2026-01-01 10:00:00,00:10:00,1,00:09:00,9:00\n"
        'Track Running,2026-01-02 10:00:00,00:10:00,"1,609",00:10:00,10:00\n'
        'Track Running,2026-01-03 10:00:00,00:10:00,"3,000",00:10:00,10:00\n'
    )
    zone = ZoneInfo("UTC")
    assert read_csv(file, zone)[0].measurements.distance_m is None
    assert read_csv(file, zone, "km")[0].measurements.distance_m == 1000
    a, b, c = read_csv(file, zone, "mi")
    assert a.measurements == Measurements(1609.344, 540)
    assert b.measurements.distance_m == 1609
    assert c.measurements.distance_m is None


def test_garmin_summary_zone_coverage():
    activity = {
        "activityType": {"typeKey": "running"},
        "startTimeGMT": "2026-01-01 00:00:00",
        "elapsedDuration": 620,
        "distance": 1200,
        "duration": 600,
        **{f"hrTimeInZone_{n}": n * 20 for n in range(1, 6)},
    }
    with patch(
        "edgefit.infrastructure.garmin._request",
        side_effect=[{"access_token": "test"}, [activity, dict(activity, hrTimeInZone_1=None)]],
    ):
        workouts, _ = fetch_activities("synthetic")
    assert workouts[0].measurements == Measurements(1200, 600, None, (20, 40, 60, 80, 100))
    assert workouts[1].measurements.zones_s is None


@pytest.mark.parametrize("value", [-1, float("nan"), float("inf"), True])
def test_measurement_validation(value):
    with pytest.raises(ValueError):
        Measurements(timer_s=value)
