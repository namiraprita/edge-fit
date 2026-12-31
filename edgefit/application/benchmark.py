from dataclasses import asdict, dataclass
from statistics import median
from time import perf_counter_ns
from typing import Protocol

from edgefit.application.inference import weekly_prompt
from edgefit.domain.analytics import WeeklyReport


@dataclass(frozen=True)
class Metrics:
    prompt_tokens: int | None = None
    generated_tokens: int | None = None
    load_ms: float | None = None
    tokens_per_second: float | None = None


class MeasuredProvider(Protocol):
    def measure(self, prompt: str) -> Metrics: ...


def benchmark(report: WeeklyReport, provider: MeasuredProvider, runs: int) -> dict:
    """Time sequential calls on one fixed prompt. Exclude database and prompt preparation."""
    if not 1 <= runs <= 30:
        raise ValueError("--runs must be between 1 and 30")
    prompt = weekly_prompt(report)
    samples = []
    for _ in range(runs):
        start = perf_counter_ns()
        metrics = provider.measure(prompt)
        elapsed = (perf_counter_ns() - start) / 1_000_000
        samples.append({"elapsed_ms": elapsed, **asdict(metrics)})
    rates = [s["tokens_per_second"] for s in samples if s["tokens_per_second"] is not None]
    return {
        "runs": runs,
        "prompt_bytes": len(prompt.encode()),
        "median_elapsed_ms": median(s["elapsed_ms"] for s in samples),
        "median_tokens_per_second": median(rates) if rates else None,
        "samples": samples,
    }
