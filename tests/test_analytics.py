import json
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from edgefit.domain.analytics import Totals, weekly_report
from edgefit.domain.workout import Sport, Workout
from edgefit.interfaces.cli.__main__ import main


def session(start, sport=Sport.YOGA):
    return Workout(sport, datetime.fromisoformat(start), timedelta(minutes=30))


def test_local_monday_boundaries_and_active_days():
    sessions = [
        session("2024-12-29T16:59Z"),
        session("2024-12-29T17:00Z"),
        session("2025-01-05T16:59Z"),
        session("2025-01-05T17:00Z"),
        session("2025-01-05T18:00Z"),
        session("2025-01-05T19:00Z", Sport.BOXING),
        session("2025-01-12T17:00Z"),
    ]
    result = weekly_report(sessions, date(2025, 1, 8), ZoneInfo("Asia/Jakarta"))
    assert result.week_start == "2025-01-06"
    assert result.current == Totals(3, 1, 5400)
    assert result.previous == Totals(2, 2, 3600)
    assert result.change == Totals(1, -1, 1800)
    assert result.by_sport[Sport.YOGA] == Totals(2, 1, 3600)


def test_spring_dst_week_ends_after_167_hours():
    sessions = [session("2025-03-10T03:59Z"), session("2025-03-10T04:00Z")]
    result = weekly_report(sessions, date(2025, 3, 9), ZoneInfo("America/New_York"))
    assert result.current == Totals(1, 1, 1800)


def test_empty_history():
    result = weekly_report([], date(2025, 1, 1), ZoneInfo("UTC"))
    assert result.current == result.previous == result.change == Totals(0, 0, 0)
    assert result.by_sport == {}


def test_demo_report(tmp_path, capsys):
    args = ["--db", str(tmp_path / "demo.sqlite")]
    sample = Path(__file__).resolve().parents[1] / "examples/synthetic.json"
    main([*args, "import", str(sample)])
    capsys.readouterr()
    main([*args, "summary", "--week", "2025-01-06"])
    output = capsys.readouterr().out
    report = json.loads(output)
    assert report["timezone"] == "UTC"
    assert report["previous"]["duration_seconds"] == 10500
    assert report["change"]["duration_seconds"] == -7500
    assert report["by_sport"] == {"muay_thai": report["current"]}
    assert "started_at" not in output and '"id"' not in output


def test_unknown_zone(tmp_path, capsys):
    with pytest.raises(SystemExit) as error:
        main(
            [
                "--db",
                str(tmp_path / "demo.db"),
                "summary",
                "--week",
                "2025-01-06",
                "--timezone",
                "Unknown/Zone",
            ]
        )
    assert error.value.code == 2
    assert "Unknown/Zone" in capsys.readouterr().err
