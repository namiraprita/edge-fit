import json
from http.client import HTTPConnection, HTTPException

from edgefit.application.benchmark import Metrics
from edgefit.application.inference import InferenceError

MODELS = ("nemotron-3-nano:4b", "gemma3:4b")


class SimulatedProvider:
    """Deterministic preview of the weekly prompt, with no model or network."""

    def generate(self, prompt: str) -> str:
        report = json.loads(prompt)["report"]
        current, previous = report["current"], report["previous"]
        sports = ", ".join(report["by_sport"]) or "none recorded"
        return (
            f"Week of {report['week_start']} ({report['timezone']})\n"
            f"Recorded sessions {current['sessions']} vs {previous['sessions']} last week. "
            f"Active days {current['active_days']} vs {previous['active_days']}.\n"
            f"Duration {current['duration_seconds'] / 60:g} vs "
            f"{previous['duration_seconds'] / 60:g} minutes. Sports — {sports}.\n"
            "Records may be incomplete."
        )

    def measure(self, prompt: str) -> Metrics:
        self.generate(prompt)
        return Metrics()


class OllamaProvider:
    def __init__(self, model: str):
        if model not in MODELS:
            raise ValueError("Unsupported local model")
        self.model = model
        self.metrics = Metrics()

    def generate(self, prompt: str) -> str:
        return self._request(prompt)["response"].strip()

    def measure(self, prompt: str) -> Metrics:
        self._request(prompt)
        return self.metrics

    @staticmethod
    def _metrics(data: dict) -> Metrics:

        def counter(key: str) -> int | None:
            value = data.get(key)
            return value if type(value) is int and value >= 0 else None

        load = counter("load_duration")
        duration = counter("eval_duration")
        tokens = counter("eval_count")
        return Metrics(
            prompt_tokens=counter("prompt_eval_count"),
            generated_tokens=tokens,
            load_ms=load / 1_000_000 if load is not None else None,
            tokens_per_second=tokens * 1_000_000_000 / duration
            if tokens and duration
            else None,
        )

    def _request(self, prompt: str) -> dict:
        request = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "keep_alive": 0,
            "options": {"num_ctx": 2048, "num_predict": 256, "temperature": 0},
        }
        if self.model == "nemotron-3-nano:4b":
            request["think"] = False
        # Direct loopback connection bypasses environment proxies and never follows redirects.
        client = HTTPConnection("127.0.0.1", 11434, timeout=120)
        try:
            client.request(
                "POST",
                "/api/generate",
                json.dumps(request),
                {"Content-Type": "application/json"},
            )
            response = client.getresponse()
            if response.status == 404:
                raise InferenceError(f"Local model unavailable: {self.model}")
            if response.status != 200:
                raise InferenceError(f"Local Ollama returned HTTP {response.status}")
            data = json.loads(response.read())
        except (OSError, HTTPException) as exc:
            raise InferenceError("Local Ollama unavailable. Try --provider simulated.") from exc
        except ValueError as exc:
            raise InferenceError("Invalid JSON from local Ollama") from exc
        finally:
            client.close()
        if not isinstance(data, dict) or data.get("done") is not True or "error" in data:
            raise InferenceError("Incomplete Ollama response")
        if data.get("done_reason") == "length":
            raise InferenceError("Ollama reached the token limit")
        text = data.get("response")
        if not isinstance(text, str) or not text.strip():
            raise InferenceError("Empty Ollama response")
        self.metrics = self._metrics(data)
        return data
