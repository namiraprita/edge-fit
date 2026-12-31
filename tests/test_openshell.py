import json
import subprocess
from datetime import date, datetime, timedelta
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

import pytest

from edgefit.application.inference import InferenceError, weekly_prompt
from edgefit.domain.analytics import weekly_report
from edgefit.domain.workout import Sport, Workout
from edgefit.infrastructure.openshell import OpenShellReview
from edgefit.infrastructure.weekly_worker import review


def prompt(empty=False):
    zone = ZoneInfo("UTC")
    session = Workout(Sport.BOXING, datetime(2025, 1, 6, tzinfo=zone), timedelta(minutes=30))
    return weekly_prompt(weekly_report([] if empty else [session], date(2025, 1, 6), zone))


@pytest.mark.parametrize("part", ["current", "change"])
def test_reviewer_rejects_inconsistent_totals(part):
    data = json.loads(prompt())
    data["report"][part]["duration_seconds"] += 1
    with pytest.raises(ValueError):
        review(json.dumps(data))


@pytest.mark.parametrize("empty", [True, False])
def test_broker_uses_original_prompt_or_skips(empty, monkeypatch):
    monkeypatch.setenv("OPENSHELL_GATEWAY_ENDPOINT", "https://invalid.example")
    provider = Mock()
    payload = prompt(empty)
    with patch("edgefit.infrastructure.openshell.subprocess.run") as run:
        run.return_value.stdout = review(payload) + "\n"
        result = OpenShellReview(provider).generate(payload)
        assert run.call_args.kwargs["input"] == payload + "\n"
        assert "OPENSHELL_GATEWAY_ENDPOINT" not in run.call_args.kwargs["env"]
    if empty:
        provider.generate.assert_not_called()
        assert "No sessions" in result
    else:
        provider.generate.assert_called_once_with(payload)


@pytest.mark.parametrize(
    "failure",
    [
        None,
        subprocess.TimeoutExpired("openshell", 25),
        subprocess.CalledProcessError(1, "openshell"),
    ],
)
def test_broker_fails_closed(failure):
    provider = Mock()
    with patch("edgefit.infrastructure.openshell.subprocess.run", side_effect=failure) as run:
        run.return_value.stdout = "generate_recap\nextra"
        with pytest.raises(InferenceError):
            OpenShellReview(provider).generate(prompt())
    provider.generate.assert_not_called()
