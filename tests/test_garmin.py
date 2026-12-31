import json
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from zipfile import ZipFile
from zoneinfo import ZoneInfo

import pytest
from garmin_fit_sdk import Encoder, Profile

from edgefit.application.workouts import ImportResult, import_device_sessions
from edgefit.domain.workout import Sport
from edgefit.infrastructure.fit import decode_activity, read_fit
from edgefit.infrastructure.garmin import fetch_activities, read_csv
from edgefit.infrastructure.sqlite import SQLiteWorkoutRepository
from edgefit.interfaces.cli.__main__ import main

START = datetime(2025, 1, 3, 15, tzinfo=UTC)


def synthetic_fit(sport="running", sub_sport="generic", sessions=1):
    encoder = Encoder()
    encoder.on_mesg(
        Profile["mesg_num"]["FILE_ID"],
        {
            "type": "activity",
            "manufacturer": "development",
            "product": 1,
            "serial_number": 1,
            "time_created": START,
        },
    )
    for i in range(sessions):
        start = START + timedelta(hours=i)
        encoder.on_mesg(
            Profile["mesg_num"]["SESSION"],
            {
                "start_time": start,
                "timestamp": start + timedelta(minutes=30),
                "sport": sport,
                "sub_sport": sub_sport,
                "total_elapsed_time": 1800,
                "total_timer_time": 1700,
            },
        )
    return encoder.close()


def test_real_fit_codec_and_archive(tmp_path):
    path = tmp_path / "sample.FIT"
    path.write_bytes(synthetic_fit(sessions=2))
    workouts = read_fit(path)
    assert len(workouts) == 2 and workouts[0].id != workouts[1].id
    assert workouts[0].duration == timedelta(minutes=30)
    archive = tmp_path / "sample.zip"
    with ZipFile(archive, "w") as z:
        z.write(path, "folder/test.fit")
    assert read_fit(archive) == workouts
    assert not (tmp_path / "folder").exists()


def test_rejects_bad_crc_and_ambiguous_sports():
    data = bytearray(synthetic_fit("training", "yoga"))
    assert decode_activity(data)[0].sport == Sport.YOGA
    data[-1] ^= 1
    with pytest.raises(ValueError):
        decode_activity(data)
    generic = synthetic_fit("training")
    with pytest.raises(ValueError):
        decode_activity(generic)
    assert decode_activity(generic, Sport.BARRYS)[0].sport == Sport.BARRYS


def test_api_csv_fit_reconcile(tmp_path):
    path = tmp_path / "sample.csv"
    path.write_text(
        "Activity Type,Date,Elapsed Time,Title\n"
        "Track Running,2025-01-03 10:00:00,00:30:00,Discard this\n"
    )
    sessions = read_csv(path, ZoneInfo("America/New_York"))
    assert sessions == decode_activity(synthetic_fit())
    response = [
        {
            "activityType": {"typeKey": "running"},
            "startTimeGMT": "2025-01-03 15:00:00",
            "elapsedDuration": 1800.25,
            "activityName": "Discard this",
        },
        {"activityType": {"typeKey": "other"}},
    ]
    with patch("edgefit.infrastructure.garmin.HTTPSConnection") as https:
        client = https.return_value
        client.getresponse.return_value.status = 200
        client.getresponse.return_value.read.side_effect = [
            b'{"access_token":"fake"}',
            json.dumps(response).encode(),
        ]
        rows, skipped = fetch_activities("synthetic")
        assert skipped == 1
        assert (
            client.request.call_args_list[0].kwargs["headers"]["Authorization"]
            == "ApiKey synthetic"
        )
        assert client.request.call_args.kwargs["headers"]["Authorization"] == "Bearer fake"
        assert "limit=30" in client.request.call_args.args[1]
    repo = SQLiteWorkoutRepository(tmp_path / "sessions.db")
    assert import_device_sessions(repo, sessions) == ImportResult(1, 0)
    assert import_device_sessions(repo, rows) == ImportResult(0, 1)
    assert repo.list_all() == sessions
    assert b"Discard this" not in repo.path.read_bytes()


@pytest.mark.parametrize("date", ["2025-11-02 01:30:00", "2025-03-09 02:30:00"])
def test_ambiguous_dates_fail_before_writes(tmp_path, date):
    path = tmp_path / "input.csv"
    path.write_text(f"Date,Activity Type,Elapsed Time\n{date},Walking,00:02:30.5\n")
    with pytest.raises(ValueError, match="row 2"):
        read_csv(path, ZoneInfo("America/New_York"))


def test_private_db_outside_project(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    path = tmp_path / "sample.fit"
    path.write_bytes(synthetic_fit())
    main(["import-fit", str(path)])
    (db,) = tmp_path.rglob("workouts.sqlite3")
    assert db.parent.stat().st_mode & 0o077 == 0
    assert len(SQLiteWorkoutRepository(db).list_all()) == 1


def test_http_errors_hide_secrets():
    with patch("edgefit.infrastructure.garmin.HTTPSConnection") as client:
        client.return_value.getresponse.return_value.status = 401
        with pytest.raises(ConnectionError, match="401") as error:
            fetch_activities("synthetic")
        assert "synthetic" not in str(error.value)
        assert client.return_value.request.call_count == 1


def test_empty_python_trust_store_and_plain_token():
    with (
        patch("edgefit.infrastructure.garmin.ssl.create_default_context") as create,
        patch("edgefit.infrastructure.garmin.HTTPSConnection") as https,
    ):
        context = create.return_value
        context.cert_store_stats.return_value = {"x509_ca": 0}
        client = https.return_value
        response = client.getresponse.return_value
        response.status = 200
        response.headers.get_content_type.return_value = "text/plain"
        response.read.side_effect = [b"synthetic-token\n", b"[]"]
        assert fetch_activities("fake") == ([], 0)
        context.load_verify_locations.assert_called()
        assert https.call_args.kwargs["context"] is context
        first, second = client.request.call_args_list
        assert first.kwargs["headers"]["Accept"] == "*/*"
        assert second.kwargs["headers"]["Authorization"] == "Bearer synthetic-token"
        assert second.kwargs["headers"]["Accept"] == "application/json"


def test_certificate_failure_has_specific_safe_error():
    import ssl

    with patch("edgefit.infrastructure.garmin.HTTPSConnection") as https:
        https.return_value.request.side_effect = ssl.SSLCertVerificationError("sensitive")
        with pytest.raises(ConnectionError, match="TLS certificate") as error:
            fetch_activities("fake")
        assert "sensitive" not in str(error.value)
        https.return_value.close.assert_called_once()
