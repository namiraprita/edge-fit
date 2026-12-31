"""Loopback-only dashboard. No file browser, external assets or workout writes."""

import json
import sqlite3
from collections import deque
from dataclasses import asdict
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from time import perf_counter
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

from edgefit.application.coach import Coach, evidence, field, validate_memory
from edgefit.application.inference import (
    QUESTIONS,
    InferenceError,
    RecapFormatter,
    weekly_insights,
)
from edgefit.application.workouts import WorkoutRepository
from edgefit.domain.analytics import weekly_report
from edgefit.domain.planning import draft_week
from edgefit.domain.readiness import readiness
from edgefit.infrastructure.inference import OllamaProvider
from edgefit.infrastructure.openshell import OpenShellReview
from edgefit.infrastructure.settings import installed_models
from edgefit.infrastructure.sqlite import SQLiteWorkoutRepository
from edgefit.interfaces.dashboard.comparison import Comparison

FILES = {
    "/": ("index.html", "text/html"),
    "/ui.css": ("ui.css", "text/css"),
    "/ui.js": ("ui.js", "text/javascript"),
}


def snapshot(repository: WorkoutRepository, zone: ZoneInfo) -> dict:
    workouts = repository.list_all()
    today = datetime.now(zone).date()
    return {
        "draft": draft_week(workouts, today, zone),
        "zone": zone.key,
        "today": today.isoformat(),
        "sessions": [
            {
                "start": w.started_at.astimezone(zone).isoformat(timespec="seconds"),
                "sport": w.sport.value,
                "seconds": w.duration.total_seconds(),
                **{k: v for k, v in asdict(w.measurements).items() if v is not None},
            }
            for w in workouts
        ],
    }


def dashboard(
    repository: SQLiteWorkoutRepository,
    zone: ZoneInfo,
    port: int,
    *,
    profile: str | None = None,
) -> ThreadingHTTPServer:
    busy = Lock()
    models = installed_models()
    comparison = Comparison(busy, models)
    runs = deque(maxlen=8)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, status, payload, mime="application/json"):
            data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                "frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            )
            self.end_headers()
            self.wfile.write(data)

        def allowed(self):
            host = f"127.0.0.1:{self.server.server_port}"
            return (
                self.headers.get("Host") == host
                and self.headers.get("Origin", f"http://{host}") == f"http://{host}"
                and self.headers.get("Sec-Fetch-Site", "none") in ("none", "same-origin")
            )

        def do_GET(self):
            if not self.allowed():
                return self.reply(403, "Forbidden")
            if self.path in FILES:
                name, mime = FILES[self.path]
                return self.reply(200, Path(__file__).with_name(name).read_bytes(), mime)
            if self.path == "/readiness" and self.headers.get("X-EdgeFit") == "local":
                today = datetime.now(zone).date()
                report = readiness(
                    repository.daily_readings(), repository.list_all(), today, zone
                )
                return self.reply(200, {"today": today.isoformat(), **report})
            if self.path == "/memory" and self.headers.get("X-EdgeFit") == "local":
                return self.reply(200, repository.coach_memory())
            if self.path == "/compare" and self.headers.get("X-EdgeFit") == "local":
                return self.reply(200, comparison.snapshot())
            if self.path == "/metrics" and self.headers.get("X-EdgeFit") == "local":
                return self.reply(200, {"busy": busy.locked(), "runs": list(runs)})
            if self.path == "/sessions" and self.headers.get("X-EdgeFit") == "local":
                return self.reply(
                    200, {**snapshot(repository, zone), "models": models, "profile": profile}
                )
            self.reply(404, "Not found")

        def body(self):
            size = int(self.headers.get("Content-Length", "0"))
            if self.headers.get_content_type() != "application/json" or not 0 < size <= 8192:
                raise ValueError
            self.connection.settimeout(5)
            payload = json.loads(self.rfile.read(size))
            if not isinstance(payload, dict):
                raise ValueError
            return payload

        def ask(self, payload):
            model = payload.get("model", "")
            question = field(payload["question"], 360)
            previous = field(payload.get("previous", ""), 360)
            reply = field(payload.get("reply", ""), 320)
            if (
                not question
                or model not in (models or ("",))
                or type(payload.get("remember")) is not bool
            ):
                raise ValueError
            today = datetime.now(zone).date()
            workouts = [
                w
                for w in repository.list_all()
                if w.started_at.astimezone(zone).date() <= today
            ]
            context = evidence(
                workouts, today, zone, question, previous, repository.daily_readings
            )
            facts = context.facts
            if context.direct:
                return self.reply(
                    200,
                    dict(
                        answer=context.direct,
                        facts=facts,
                        intent=context.intent,
                        status="direct",
                    ),
                )
            if not workouts:
                return self.reply(
                    200,
                    dict(
                        answer="Import a workout to start asking about your log.",
                        facts=facts,
                        intent=context.intent,
                        status="direct",
                    ),
                )
            if not models:
                raise InferenceError(
                    "This question needs a model. Start local Ollama and restart EdgeFit."
                )
            memory = repository.coach_memory() if payload["remember"] else {}
            provider = OllamaProvider(model)
            coach = Coach(provider, facts, question, previous, reply, memory, context.intent)
            # Gate on the most recent nonempty week, including during a break.
            latest = max(w.started_at for w in workouts).astimezone(zone).date()
            report = weekly_report(workouts, latest, zone)
            started = perf_counter()
            answer = weekly_insights(report, OpenShellReview(coach))
            self.record(model, "chat · " + context.intent, started, provider)
            self.reply(
                200,
                {
                    "answer": answer,
                    "facts": facts,
                    "used": list(memory),
                    "model": model,
                    "intent": context.intent,
                    "status": "withheld" if coach.rejection else "generated",
                    "reason": coach.rejection,
                },
            )

        def record(self, model, question, started, provider):
            runs.appendleft(
                dict(
                    model=model,
                    question=question,
                    elapsed_ms=(perf_counter() - started) * 1000,
                    **asdict(provider.metrics),
                )
            )

        def do_POST(self):
            if not self.allowed() or self.headers.get("X-EdgeFit") != "local":
                return self.reply(403, "Forbidden")
            url = urlsplit(self.path)
            if self.path in ("/memory", "/ask", "/compare"):
                try:
                    payload = self.body()
                    if self.path == "/compare":
                        if len(models) < 2:
                            return self.reply(400, "Comparison needs two local models.")
                        if payload.get("mode") == "stop":
                            comparison.cancel()
                        elif payload.get("mode") not in ("quick", "full"):
                            return self.reply(400, "Select quick or full.")
                        elif not comparison.start(payload["mode"]):
                            return self.reply(
                                409, "Local inference is busy. Try again shortly."
                            )
                        return self.reply(202, comparison.snapshot())
                    if self.path == "/memory":
                        memory = validate_memory(payload)
                        repository.save_coach_memory(memory)
                        return self.reply(200, memory)
                    if not busy.acquire(blocking=False):
                        return self.reply(409, "A local answer is already running.")
                    try:
                        return self.ask(payload)
                    finally:
                        busy.release()
                except (ValueError, KeyError, TypeError, RecursionError, TimeoutError):
                    return self.reply(
                        400, "Check input length, model and fields. Leave out keys."
                    )
                except sqlite3.Error:
                    return self.reply(503, "Local database unavailable.")
                except InferenceError as error:
                    return self.reply(503, str(error))
            if url.path != "/recap":
                return self.reply(404, "Not found")
            if not busy.acquire(blocking=False):
                return self.reply(409, "A local answer is already running.")
            try:
                params = parse_qs(url.query)
                day = date.fromisoformat(params["week"][0])
                model = params["model"][0]
                if model not in models or day.weekday() != 0:
                    raise ValueError
                workouts = repository.list_all()
                question = params.get("question", ["week"])[0]
                if question not in QUESTIONS:
                    raise ValueError
                today = datetime.now(zone).date()
                if question == "plan" and workouts:
                    latest = max(w.started_at for w in workouts).astimezone(zone).date()
                    day = latest - timedelta(days=latest.weekday())
                report = weekly_report(workouts, day, zone)
                if not report.current.sessions:
                    return self.reply(200, "No sessions recorded for this week.")
                partial = day + timedelta(days=7) > datetime.now(zone).date()
                started = perf_counter()
                provider = OllamaProvider(model)
                if question == "plan":
                    draft = draft_week(workouts, today, zone)
                    sports = {row["sport"] for row in draft if row["sport"]}
                    if not sports:
                        return self.reply(200, "No repeating workout pattern yet.")
                    context = (
                        "This draft uses recurring weekdays from your log for "
                        + ", ".join(sorted(sports)).replace("_", " ")
                        + "."
                    )
                else:
                    sessions = sorted(
                        (
                            w
                            for w in workouts
                            if 0 <= (w.started_at.astimezone(zone).date() - day).days < 7
                        ),
                        key=lambda w: (w.started_at, str(w.id)),
                        reverse=True,
                    )
                    index = int(params.get("session", ["0"])[0])
                    if not 0 <= index < len(sessions):
                        raise ValueError
                    w = sessions[index]
                    context = (
                        f"Selected workout: {w.sport.value.replace('_', ' ')}, "
                        f"{round(w.duration.total_seconds() / 60)} minutes."
                    )
                relay = RecapFormatter(provider, partial, question, context)
                result = weekly_insights(report, OpenShellReview(relay))
                self.record(model, question, started, provider)
                self.reply(200, result)
            except (ValueError, KeyError, OverflowError):
                self.reply(400, "Check the week and model.")
            except InferenceError as error:
                self.reply(503, str(error))
            finally:
                busy.release()

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
