from datetime import UTC, date, datetime, timedelta
from unittest.mock import Mock
from zoneinfo import ZoneInfo

from edgefit.application.inference import RecapFormatter, weekly_insights
from edgefit.domain.analytics import weekly_report
from edgefit.domain.workout import Sport, Workout
from edgefit.infrastructure.garmin import SPORTS
from edgefit.interfaces.dashboard.server import snapshot


def test_display_uses_local_time_and_no_ids():
    workout = Workout(
        Sport.INDOOR_CARDIO, datetime(2026, 1, 5, 1, tzinfo=UTC), timedelta(minutes=45)
    )
    repo = Mock()
    repo.list_all.return_value = [workout]
    assert snapshot(repo, ZoneInfo("America/New_York"))["sessions"] == [
        {"sport": "indoor_cardio", "start": "2026-01-04T20:00:00-05:00", "seconds": 2700}
    ]


def test_formatted_recap_uses_rounded_durations():
    workout = Workout(
        Sport.RUNNING, datetime(2025, 1, 3, tzinfo=UTC), timedelta(seconds=4229.5)
    )
    report = weekly_report([workout], date(2025, 1, 3), ZoneInfo("UTC"))
    model = Mock()
    weekly_insights(report, RecapFormatter(model, partial=True))
    prompt = model.generate.call_args.args[0]
    assert "1h 10m" in prompt and "4229" not in prompt
    assert "partial week" in prompt and "running" in prompt
    assert str(workout.id) not in prompt


def test_garmin_maps_distinct_indoor_and_water_sports():
    assert SPORTS["indoor_cardio"] is Sport.INDOOR_CARDIO
    assert SPORTS["indoor_cycling"] is Sport.INDOOR_CYCLING
    assert SPORTS["open_water_swimming"] is Sport.OPEN_WATER_SWIMMING


def test_followups_use_selected_context_without_week_metadata():
    workout = Workout(Sport.BOXING, datetime(2025, 1, 3, tzinfo=UTC), timedelta(minutes=45))
    report = weekly_report([workout], date(2025, 1, 3), ZoneInfo("UTC"))
    model = Mock()
    model.generate.return_value = "How did your footwork feel?"
    result = weekly_insights(
        report, RecapFormatter(model, True, "workout", "Selected workout: boxing, 45 minutes.")
    )
    assert result == model.generate.return_value
    prompt = model.generate.call_args.args[0]
    assert "boxing, 45 minutes" in prompt and "reflection" in prompt
    assert "2025" not in prompt and "UTC" not in prompt and "partial week" not in prompt


def test_reject_observed_off_topic_suggestions():
    model = Mock()
    for mode, text in [
        ("meal", "Try protein powder."),
        ("plan", "Combine your workouts."),
        ("workout", "You felt tired."),
    ]:
        model.generate.return_value = text
        result = RecapFormatter(model, True, mode).generate('{"report": {}}')
        assert result.startswith("Suggestion withheld")


def test_model_cannot_restate_draft_with_wrong_day():
    model = Mock()
    model.generate.return_value = "Strength is on the fourth day."
    answer = RecapFormatter(model, True, "plan").generate('{"report": {}}')
    assert answer.startswith("Timing omitted")
