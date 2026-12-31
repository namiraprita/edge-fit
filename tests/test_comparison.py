from threading import Event, Lock
from unittest.mock import Mock

import pytest

from edgefit.interfaces.dashboard import comparison as lab

MODELS = ("alpha:1", "beta:2")


def sample(model, n, duration=1000):
    return dict(
        model=model,
        id=n,
        flag="",
        elapsed_ms=duration,
        load_ms=None,
        rss=2 * duration,
        size=1200,
        tokens_per_second=20,
    )


def test_match_only_completed_pairs_and_exclude_errors():
    a, b = MODELS
    rows = [
        sample(a, 1),
        sample(b, 1),
        sample(a, 2, 3000),
        sample(b, 2),
        sample(a, 3, 9999),
        dict(model=b, id=3, error="offline"),
        sample(b, 4),
    ]
    rows[2]["flag"] = "unsupported"
    stats = lab.paired(rows, MODELS)
    assert stats[a] == dict(
        elapsed_ms=2000,
        load_ms=None,
        rss=6000,
        size=1200,
        tokens_per_second=20,
        count=2,
        flags=1,
    )
    assert stats[b]["count"] == 2 and not stats[b]["flags"]
    assert lab.paired(rows[:1], MODELS)[a]["elapsed_ms"] is None


def test_synthetic_scope_and_quick_selection():
    quick, counts = lab.suite("quick")
    full, other = lab.suite("full")
    assert counts == other == dict(total=50, direct=28, correct=50)
    assert len(quick) == 6 and len(full) == 22
    assert all(row in full for row in quick)
    assert {q["intent"] for q in quick} == {"planning", "history", "nutrition"}


def test_ps_counts_ollama_runner_only(monkeypatch):
    rows = """  100 ollama
    200 /opt/homebrew/lib/ollama/llama-server
    300 /opt/unrelated/llama-server
    400 /Applications/Another App
    500 /bin/ollama_llama_server
    """
    monkeypatch.setattr(lab.subprocess, "check_output", Mock(return_value=rows))
    assert lab.resident_bytes() == 800 * 1024
    monkeypatch.setattr(lab.subprocess, "check_output", Mock(side_effect=OSError))
    assert lab.resident_bytes() == 0


def test_model_size_filters_by_model(monkeypatch):
    conn = Mock()
    conn.getresponse.return_value.read.return_value = (
        b'{"models":[{"name":"other","size":55},{"name":"match","size":77}]}'
    )
    monkeypatch.setattr(lab, "HTTPConnection", Mock(return_value=conn))
    assert lab.model_size("match") == 77
    assert lab.model_size("unknown") == 0
    conn.close.assert_called()


def test_worker_respects_busy_lock_and_stops_after_current_answer(monkeypatch):
    busy = Lock()
    job = lab.Comparison(busy, MODELS)
    entered, finish = Event(), Event()

    def pause(item, model, report):
        entered.set()
        finish.wait(3)
        return sample(model, item["id"])

    monkeypatch.setattr(lab, "measure", pause)
    with pytest.raises(ValueError):
        job.start("unknown")
    assert job.start("quick")
    try:
        assert entered.wait(2)
        assert busy.locked() and not job.start("full")
        job.cancel()
        assert job.snapshot()["status"] == "stopping"
    finally:
        finish.set()
    assert busy.acquire(timeout=3)
    busy.release()
    state = job.snapshot()
    assert state["status"] == "stopped" and len(state["results"]) == 1


def test_questions_are_identical_with_alternating_order(monkeypatch):
    calls = []

    def record(item, model, report):
        calls.append((item, model))
        return sample(model, item["id"])

    monkeypatch.setattr(lab, "measure", record)
    job = lab.Comparison(Lock(), MODELS)
    assert job.start("quick")
    assert job.busy.acquire(timeout=3)
    job.busy.release()
    assert job.snapshot()["status"] == "complete"
    assert len(calls) == 12
    assert calls[0][0] == calls[1][0]
    assert [m for item, m in calls[:4]] == list(MODELS) + list(reversed(MODELS))
