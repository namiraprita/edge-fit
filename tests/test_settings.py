import json
from threading import Lock
from unittest.mock import Mock

import pytest

from edgefit.application.inference import InferenceError
from edgefit.infrastructure import settings
from edgefit.infrastructure.sqlite import SQLiteWorkoutRepository
from edgefit.interfaces.cli.__main__ import main
from edgefit.interfaces.dashboard.comparison import Comparison


@pytest.fixture
def tags(monkeypatch):
    monkeypatch.delenv("EDGEFIT_MODELS", raising=False)
    client = Mock()
    monkeypatch.setattr(settings, "HTTPConnection", client)
    response = client.return_value.getresponse.return_value
    response.status = 200
    response.read.return_value = json.dumps(
        {
            "models": [
                {"name": "large:latest", "size": 55},
                {"name": "team/small:q4", "size": 10},
                {"name": "medium:v2", "size": 30},
                {"name": "external:cloud", "size": 1},
                {"name": "external:q4-cloud"},
                {"name": "alias:local", "remote_host": "https://invalid.example"},
                {"name": "alias:another", "remote_model": "other"},
                {"name": "<script>"},
                {"name": None},
            ]
        }
    )
    return client


def test_local_inventory_filters_remote_and_orders_by_size(tags):
    assert settings.installed_models() == ("team/small:q4", "medium:v2", "large:latest")
    tags.assert_called_once_with("127.0.0.1", 11434, timeout=2)
    tags.return_value.request.assert_called_once_with("GET", "/api/tags")
    assert settings.select_model(None) == "team/small:q4"
    assert settings.select_model("large:latest") == "large:latest"
    with pytest.raises(InferenceError):
        settings.select_model("external:cloud")


def test_allowlist_and_pair(tags, monkeypatch):
    monkeypatch.setenv(
        "EDGEFIT_MODELS", "large:latest,missing,large:latest, medium:v2,team/small:q4"
    )
    models = settings.installed_models()
    assert models == ("large:latest", "medium:v2", "team/small:q4")
    assert Comparison(Lock(), models).models == models[:2]
    for subset in [(), models[:1]]:
        with pytest.raises(ValueError):
            Comparison(Lock(), subset).start("quick")


def test_offline_or_disabled(tags, monkeypatch):
    monkeypatch.setenv("EDGEFIT_MODELS", "")
    assert settings.installed_models() == ()
    tags.assert_not_called()
    monkeypatch.delenv("EDGEFIT_MODELS")
    tags.return_value.request.side_effect = ConnectionRefusedError
    assert settings.installed_models() == ()
    with pytest.raises(InferenceError):
        settings.select_model(None)


def test_profiles_keep_workouts_and_notes_separate(tmp_path, monkeypatch):
    monkeypatch.setenv("EDGEFIT_HOME", str(tmp_path))
    assert settings.private_database() == tmp_path / "workouts.sqlite3"
    main(["--profile", "first", "import", "examples/synthetic.json"])
    first = SQLiteWorkoutRepository(settings.private_database("first"))
    first.save_coach_memory({"goal": "10K"})
    second = SQLiteWorkoutRepository(settings.private_database("second"))
    assert len(first.list_all()) == 6
    assert not second.list_all() and not second.coach_memory()
    for invalid in ("../first", "/tmp", "a/b", "First", ""):
        with pytest.raises(ValueError):
            settings.private_database(invalid)
