from unittest.mock import Mock

import pytest

from edgefit.application.coach import TASKS, Coach, check_answer, evidence
from edgefit.application.intent import Intent
from edgefit.interfaces.evaluate import NOW, ZONE, cases, sessions

SUITE = cases()


def test_suite_is_complete():
    assert len(SUITE) == len({row["question"] for row in SUITE}) == 50
    assert {row["intent"] for row in SUITE} == set(Intent)


@pytest.mark.parametrize("row", SUITE, ids=[r["question"] for r in SUITE])
def test_route(row):
    context = evidence(sessions(), NOW.date(), ZONE, row["question"], row["previous"])
    assert context.intent == row["intent"]
    assert context.direct or context.intent in TASKS
    if context.intent in (Intent.SAFETY, Intent.CLARIFY, Intent.RECOVERY):
        assert context.direct


def test_time_ranges_do_not_count_other_weeks_or_sports():
    def ask(question):
        return evidence(sessions(), NOW.date(), ZONE, question, "").direct

    assert "115 min total" in ask("What was my total training time this week?")
    assert "3.11 mi" in ask("How far did I run last week?")
    assert "20 min total" in ask("What did I do yesterday?")


@pytest.mark.parametrize(
    "answer",
    [
        "You ran 500 minutes.",
        "Try 7 mg of iron.",
        "You slept well.",
        "No rest is needed.",
        "Your workout was on 2025-01-01.",
        "Run for 3 minutes.",
    ],
)
def test_withheld_output_never_reaches_chat(answer):
    provider = Mock()
    provider.generate.return_value = answer
    coach = Coach(
        provider,
        ["Matching workouts: 3.", "2026-02-04 running · 30 min"],
        "What should I do?",
        "",
        "",
        {},
        Intent.PLANNING,
    )
    result = coach.generate("reviewed")
    assert coach.rejection and answer not in result


def test_recorded_numbers_are_allowed():
    assert not check_answer(
        "On 2026-02-04 you ran for 30 minutes.", ["2026-02-04 running · 30 min"]
    )


def test_plan_omitting_fixed_weekday_uses_local_alternative():
    provider = Mock()
    provider.generate.return_value = "Train on Thursday instead."
    coach = Coach(
        provider, [], "Build a plan around Sunday running.", "", "", {}, Intent.PLANNING
    )
    answer = coach.generate("reviewed")
    assert coach.rejection == "requested weekday missing"
    assert all(d in answer for d in ("Saturday", "Sunday", "Monday"))
    assert "Thursday" not in answer
