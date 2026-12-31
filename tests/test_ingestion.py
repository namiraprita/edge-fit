import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from edgefit.application.workouts import ImportResult, import_workouts
from edgefit.domain.workout import Sport, Workout
from edgefit.infrastructure.sqlite import SQLiteWorkoutRepository
from edgefit.interfaces.cli.__main__ import main

SAMPLE = Path(__file__).resolve().parents[1] / "examples/synthetic.json"


def test_cli_reimport_and_list(tmp_path, capsys):
    db = tmp_path / "local" / "test.sqlite"
    args = ["--db", str(db)]
    for expected in ["Inserted 6, skipped 0", "Inserted 0, skipped 6"]:
        main([*args, "import", str(SAMPLE)])
        assert capsys.readouterr().out.strip() == expected
    main([*args, "list"])
    lines = capsys.readouterr().out.splitlines()
    assert [line.split()[1] for line in lines] == [
        record["sport"] for record in json.loads(SAMPLE.read_text())
    ]
    assert lines[0].startswith("2025-01-01T01:00:00+00:00")


def test_round_trip_and_order(tmp_path):
    path = tmp_path / "workouts.db"
    repo = SQLiteWorkoutRepository(path)
    first = Workout(
        Sport.YOGA,
        datetime.fromisoformat("2025-01-01T10:00+08:00"),
        timedelta(microseconds=1234567),
    )
    second = Workout(Sport.RUNNING, datetime(2025, 1, 1, 3, tzinfo=UTC), timedelta(hours=1))
    assert import_workouts(repo, [second, first, first]) == ImportResult(2, 1)
    assert SQLiteWorkoutRepository(path).list_all() == [first, second]
    utc_first = replace(first, started_at=first.started_at.astimezone(UTC))
    assert repo.insert_batch([utc_first]) == 0


def test_conflict_rolls_back_earlier_rows(tmp_path):
    repo = SQLiteWorkoutRepository(tmp_path / "workouts.db")
    original = Workout(Sport.BOXING, datetime(2025, 1, 1, tzinfo=UTC), timedelta(minutes=20))
    repo.insert_batch([original])
    new = Workout(Sport.RUNNING, original.started_at, original.duration)
    with pytest.raises(ValueError, match="Conflicting workout ID"):
        repo.insert_batch([new, replace(original, sport=Sport.YOGA)])
    assert repo.list_all() == [original]


@pytest.mark.parametrize(
    "field,value",
    [
        ("duration_seconds", True),
        ("duration_seconds", 0),
        ("sport", "unknown"),
        ("started_at", "2025-01-01T12:00"),
        ("id", "invalid"),
    ],
)
def test_invalid_batch_never_writes(tmp_path, capsys, field, value):
    rows = json.loads(SAMPLE.read_text())
    rows[1][field] = value
    source = tmp_path / "invalid.json"
    source.write_text(json.dumps(rows))
    db = tmp_path / "test.db"
    with pytest.raises(SystemExit) as error:
        main(["--db", str(db), "import", str(source)])
    assert error.value.code == 2
    assert "Workout 2" in capsys.readouterr().err
    assert not db.exists()
