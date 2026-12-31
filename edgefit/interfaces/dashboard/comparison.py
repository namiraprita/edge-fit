"""One synthetic evaluation at a time, sharing the dashboard inference lock."""

import json
import subprocess
from collections import Counter
from dataclasses import asdict
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from statistics import median
from threading import Event, Lock, Thread
from time import perf_counter
from uuid import uuid4

from edgefit.application.coach import Coach, evidence
from edgefit.application.inference import InferenceError, weekly_insights
from edgefit.domain.analytics import weekly_report
from edgefit.infrastructure.inference import OllamaProvider
from edgefit.infrastructure.openshell import OpenShellReview
from edgefit.interfaces.evaluate import NOW, ZONE, cases, sessions


def model_size(model):
    client = HTTPConnection("127.0.0.1", 11434, timeout=0.5)
    try:
        client.request("GET", "/api/ps")
        payload = json.loads(client.getresponse().read())
        for entry in payload["models"]:
            if entry.get("name") == model and type(entry.get("size")) is int:
                return entry["size"]
    except (HTTPException, OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    finally:
        client.close()
    return 0


def resident_bytes():
    """macOS ps reports RSS in KiB. Only read executable names, never arguments."""
    try:
        rows = subprocess.check_output(
            ["/bin/ps", "-A", "-o", "rss=,comm="], text=True, timeout=1
        ).splitlines()
        return sum(
            int(size) * 1024
            for line in rows
            if len(parts := line.split(None, 1)) == 2
            for size, name in [parts]
            if Path(name).name in ("ollama", "ollama_llama_server")
            or name.endswith("/ollama/llama-server")
        )
    except (OSError, subprocess.SubprocessError, ValueError):
        return 0


class MeasuredOllama(OllamaProvider):
    """Capture synthetic model output before Coach substitutes any fallback."""

    raw = ""
    peak = 0
    size = 0

    def generate(self, prompt):
        done = Event()

        def sample():
            while not done.is_set():
                self.peak = max(self.peak, resident_bytes())
                self.size = max(self.size, model_size(self.model))
                done.wait(0.35)

        sampler = Thread(target=sample, daemon=True)
        sampler.start()
        try:
            self.raw = super().generate(prompt)
            return self.raw
        finally:
            done.set()
            sampler.join()


def suite(mode):
    rows = sessions()
    questions = []
    counts = Counter()
    correct = direct = 0
    dataset = cases()
    for n, case in enumerate(dataset, 1):
        ctx = evidence(rows, NOW.date(), ZONE, case["question"], case["previous"])
        correct += ctx.intent == case["intent"]
        if ctx.direct:
            direct += 1
            continue
        counts[ctx.intent] += 1
        if mode == "quick" and counts[ctx.intent] > 2:
            continue
        questions.append(
            dict(
                id=n,
                question=case["question"],
                previous=case["previous"],
                intent=ctx.intent,
                facts=ctx.facts,
            )
        )
    return questions, dict(total=len(dataset), correct=correct, direct=direct)


def measure(item, model, report):
    provider = MeasuredOllama(model)
    coach = Coach(
        provider, item["facts"], item["question"], item["previous"], "", {}, item["intent"]
    )
    started = perf_counter()
    try:
        weekly_insights(report, OpenShellReview(coach))
    except InferenceError as exc:
        return dict(id=item["id"], model=model, error=str(exc))
    return dict(
        id=item["id"],
        model=model,
        answer=provider.raw,
        flag=coach.rejection,
        elapsed_ms=(perf_counter() - started) * 1000,
        rss=provider.peak or None,
        size=provider.size or None,
        **asdict(provider.metrics),
    )


def paired(results, models):
    """Exclude failed or incomplete pairs from both sides of every comparison."""
    complete = Counter(r["id"] for r in results if "error" not in r)
    summary = {}
    for model in models:
        rows = [r for r in results if r["model"] == model and complete[r["id"]] == len(models)]
        values = {}
        for key in ("elapsed_ms", "tokens_per_second", "rss", "size", "load_ms"):
            samples = [r[key] for r in rows if r[key] is not None]
            values[key] = (
                (max if key in ("rss", "size") else median)(samples) if samples else None
            )
        summary[model] = dict(
            **values, count=len(rows), flags=sum(bool(r["flag"]) for r in rows)
        )
    return summary


class Comparison:
    def __init__(self, busy, models):
        self.models = tuple(models[:2])
        self.busy = busy
        self.guard = Lock()
        self.stop = Event()
        self.state = dict(status="idle", results=[], questions=[], models=list(self.models))

    def snapshot(self):
        with self.guard:
            data = {**self.state, "results": list(self.state["results"])}
        data["summary"] = paired(data["results"], self.models)
        return data

    def start(self, mode):
        if len(self.models) != 2 or mode not in ("quick", "full"):
            raise ValueError
        if not self.busy.acquire(blocking=False):
            return False
        try:
            questions, routing = suite(mode)
            with self.guard:
                self.stop.clear()
                self.state = dict(
                    status="running",
                    run=uuid4().hex,
                    mode=mode,
                    questions=questions,
                    routing=routing,
                    results=[],
                    models=list(self.models),
                )
            Thread(target=self.run, args=(questions,), daemon=True).start()
        except Exception:
            self.busy.release()
            raise
        return True

    def cancel(self):
        with self.guard:
            if self.state["status"] == "running":
                self.state["status"] = "stopping"
                self.stop.set()

    def run(self, questions):
        status = "complete"
        try:
            report = weekly_report(sessions(), NOW.date(), ZONE)
            for i, item in enumerate(questions):
                for model in self.models if i % 2 == 0 else self.models[::-1]:
                    with self.guard:
                        if self.stop.is_set():
                            status = "stopped"
                            return
                        self.state["active"] = dict(id=item["id"], model=model)
                    result = measure(item, model, report)
                    with self.guard:
                        self.state["results"].append(result)
        except Exception:
            status = "failed"
        finally:
            with self.guard:
                self.state["status"] = status
                self.state.pop("active", None)
            self.busy.release()
