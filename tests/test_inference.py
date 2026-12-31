import json
from pathlib import Path
from unittest.mock import patch

import pytest

from edgefit.application.inference import InferenceError
from edgefit.infrastructure.inference import OllamaProvider
from edgefit.interfaces.cli.__main__ import main

MODELS = ("local-a:small", "team/model-b:q4")


@pytest.fixture
def http(monkeypatch):
    monkeypatch.setattr("edgefit.infrastructure.settings.installed_models", lambda: MODELS)
    with patch("edgefit.infrastructure.inference.HTTPConnection") as connection:
        yield connection


@pytest.fixture
def args(tmp_path, capsys):
    db = ["--db", str(tmp_path / "demo.db")]
    main([*db, "import", str(Path(__file__).resolve().parents[1] / "examples/synthetic.json")])
    capsys.readouterr()
    return [*db, "insights", "--week", "2025-01-06"]


def test_offline_default(args, http, capsys):
    main(args)
    output = capsys.readouterr().out
    assert "Simulated" in output and "50 vs 175 minutes" in output
    assert "muay_thai" in output
    http.assert_not_called()


@pytest.mark.parametrize("model", MODELS)
def test_local_request(args, http, model, capsys):
    client = http.return_value
    response = client.getresponse.return_value
    response.status = 200
    response.read.return_value = b'{"done":true,"response":"Local recap"}'
    main([*args, "--provider", "ollama", "--model", model])
    assert "Local recap" in capsys.readouterr().out
    http.assert_called_once_with("127.0.0.1", 11434, timeout=120)
    method, path, raw, _ = client.request.call_args.args
    assert (method, path) == ("POST", "/api/generate")
    body = json.loads(raw)
    assert body["model"] == model and body["keep_alive"] == 0
    assert body["options"]["num_ctx"] == 2048
    assert body["options"]["num_predict"] == 256
    report = json.loads(body["prompt"])["report"]
    assert report["current"]["sessions"] == 1
    assert "started_at" not in raw and "00000000-" not in raw
    client.close.assert_called_once()


@pytest.mark.parametrize(
    ("status", "payload"),
    [
        (302, b""),
        (404, b""),
        (500, b""),
        (200, b"invalid"),
        (200, b'{"done":false}'),
        (200, b'{"done":true,"response":" "}'),
        (200, b'{"done":true,"response":"partial","done_reason":"length"}'),
    ],
)
def test_refuse_invalid_response(http, status, payload):
    response = http.return_value.getresponse.return_value
    response.status = status
    response.read.return_value = payload
    with pytest.raises(InferenceError):
        OllamaProvider(MODELS[0]).generate("test")
    http.return_value.request.assert_called_once()
    http.return_value.close.assert_called_once()


def test_connection_failure_no_fallback(args, http, capsys):
    http.return_value.request.side_effect = ConnectionRefusedError
    with pytest.raises(SystemExit) as error:
        main([*args, "--provider", "ollama"])
    output = capsys.readouterr()
    assert error.value.code == 2 and not output.out
    assert "Local Ollama unavailable" in output.err


def test_disallow_arbitrary_models(http):
    with pytest.raises(ValueError):
        OllamaProvider("other:cloud")
    http.assert_not_called()


def test_simulated_benchmark(args, http, capsys):
    args[2] = "benchmark"
    with patch(
        "edgefit.application.benchmark.perf_counter_ns",
        side_effect=[0, 4000000, 5000000, 7000000, 8000000, 11000000],
    ):
        main(args)
    result = json.loads(capsys.readouterr().out)
    assert result["provider"] == "simulated" and result["model"] is None
    assert result["median_elapsed_ms"] == 3
    assert result["median_tokens_per_second"] is None
    assert len(result["samples"]) == 3
    assert all(sample["prompt_tokens"] is None for sample in result["samples"])
    http.assert_not_called()


def test_ollama_benchmark(args, http, capsys):
    args[2] = "benchmark"
    client = http.return_value
    response = client.getresponse.return_value
    response.status = 200
    data = dict(
        done=True,
        response="private recap",
        load_duration=500000000,
        prompt_eval_count=150,
        eval_count=30,
    )
    response.read.side_effect = [
        json.dumps(dict(data, eval_duration=ns)) for ns in [1500000000, 0, 1000000000]
    ]
    main([*args, "--provider", "ollama", "--model", MODELS[1]])
    output = capsys.readouterr().out
    result = json.loads(output)
    assert "private recap" not in output and "muay_thai" not in output
    assert result["model"] == MODELS[1]
    assert result["median_tokens_per_second"] == 25
    first, second, third = result["samples"]
    assert first["prompt_tokens"] == 150 and first["generated_tokens"] == 30
    assert first["load_ms"] == 500
    assert first["tokens_per_second"] == 20 and third["tokens_per_second"] == 30
    assert second["tokens_per_second"] is None
    assert client.request.call_count == 3
    assert len({call.args[2] for call in client.request.call_args_list}) == 1


@pytest.mark.parametrize("runs", ["0", "31"])
def test_invalid_benchmark_runs(args, http, runs):
    args[2] = "benchmark"
    with pytest.raises(SystemExit):
        main([*args, "--provider", "ollama", "--runs", runs])
    http.assert_not_called()
