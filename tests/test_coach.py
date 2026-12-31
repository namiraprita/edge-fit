from datetime import UTC, datetime, timedelta
from unittest.mock import Mock
from zoneinfo import ZoneInfo

import pytest

from edgefit.application.coach import MEMORY_KEYS, Coach, evidence, field, validate_memory
from edgefit.domain.workout import Sport, Workout
from edgefit.infrastructure.sqlite import SQLiteWorkoutRepository

NOW = datetime(2026, 2, 2, 12, tzinfo=UTC)
ZONE = ZoneInfo("UTC")


def run(days, sport=Sport.RUNNING):
    return Workout(sport, NOW - timedelta(days=days), timedelta(minutes=32))


def test_retrieve_latest_six_including_follow_up():
    rows = [run(i) for i in range(-1, 9)] + [run(0, Sport.YOGA), run(56)]
    ctx = evidence(rows, NOW.date(), ZONE, "What about the pace?", "")
    assert ctx == evidence(rows, NOW.date(), ZONE, "What about that?", "How was my run?")
    assert not ctx.direct and "Matching workouts: 9" in ctx.facts[1]
    assert len(ctx.facts) == 8 and ctx.facts[2].startswith("2026-02-02 running")
    assert "yoga" not in str(ctx.facts)


def test_no_unrelated_totals_or_trend_from_one_session():
    rows = [run(0), run(2, Sport.YOGA)]
    result = evidence(rows, NOW.date(), ZONE, "How was boxing?", "")
    assert "No logs" in result.direct and "min" not in str(result.facts)
    result = evidence(rows, NOW.date(), ZONE, "Have my runs improved?", "")
    assert "at least two" in result.direct
    assert "clinician" in evidence(rows, NOW.date(), ZONE, "Which supplement?", "").direct


def test_saved_notes_are_explicit_and_clearable(tmp_path):
    path = tmp_path / "test.sqlite3"
    repo = SQLiteWorkoutRepository(path)
    repo.insert_batch([run(1)])
    assert repo.coach_memory() == {}
    payload = dict.fromkeys(MEMORY_KEYS, "")
    payload["goal"] = "  Finish   a 10K "
    repo.save_coach_memory(validate_memory(payload))
    reopened = SQLiteWorkoutRepository(path)
    assert reopened.coach_memory() == {"goal": "Finish a 10K"}
    reopened.save_coach_memory({})
    assert repo.coach_memory() == {} and len(repo.list_all()) == 1
    with pytest.raises(ValueError):
        validate_memory({"history": "not a field"})


@pytest.mark.parametrize("value", [None, [], "a" * 161, "TEST_" + "x" * 40])
def test_invalid_note(value):
    with pytest.raises(ValueError):
        field(value, 160)


def test_host_prompt_excludes_review_payload():
    model = Mock()
    model.generate.return_value = "Try lentils."
    coach = Coach(
        model,
        ["strength"],
        "What could I eat?",
        "Previous question",
        "Previous reply",
        {"food": "vegan"},
    )
    coach.generate("private weekly review payload")
    prompt = model.generate.call_args.args[0]
    assert "weekly review payload" not in prompt
    assert all(
        v in prompt for v in ("strength", "vegan", "Previous reply", "What could I eat?")
    )


def test_upcoming_class_does_not_filter_out_actual_history():
    rows = [run(0, Sport.INDOOR_CARDIO), run(2), run(2, Sport.STRENGTH)]
    question = "I have Barry’s tomorrow. Based on my recent workouts, what should I do today?"
    for q, prev in [(question, ""), ("What about today?", question)]:
        ctx = evidence(rows, NOW.date(), ZONE, q, prev)
        if q == question:
            assert "already logged 32 min of indoor cardio" in ctx.direct
            assert "Barry’s tomorrow" in ctx.direct
        else:
            assert not ctx.direct
        for sport in ("indoor cardio", "running", "strength"):
            assert sport in str(ctx.facts)
    assert "No logs" in evidence(rows, NOW.date(), ZONE, "When was my last Barry’s?", "").direct
    assert evidence([], NOW.date(), ZONE, question, "").direct


@pytest.mark.parametrize(
    "query", ["what vitamin should i drink?", "i ask about vitamin not injuries"]
)
def test_vitamin_drink_questions(query):
    ctx = evidence([], NOW.date(), ZONE, query, "")
    assert "B12" in ctx.direct and "milk" in ctx.direct and "injur" not in ctx.direct


def test_vitamin_dose_and_actual_injury_are_separate():
    for q in ("what dose of vitamin D?", "how much?"):
        assert "clinician" in evidence([], NOW.date(), ZONE, q, "vitamin D").direct
    assert "injury" in evidence([], NOW.date(), ZONE, "knee pain and vitamins", "").direct
    assert "orange" in evidence([], NOW.date(), ZONE, "vitamin C foods?", "").direct


def test_pre_class_recovery_only_if_trained_today():
    q = "I have Barry's tomorrow. What should I do today?"
    assert not evidence([run(1)], NOW.date(), ZONE, q, "").direct
    assert not evidence(
        [run(0)], NOW.date(), ZONE, q.replace("do today", "eat today"), ""
    ).direct
