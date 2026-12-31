"""Replay a public, synthetic coaching suite without reading the personal database."""

import argparse
import csv
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import perf_counter
from zoneinfo import ZoneInfo

from edgefit.application.coach import Coach, evidence
from edgefit.application.inference import InferenceError, weekly_insights
from edgefit.domain.analytics import weekly_report
from edgefit.domain.workout import Measurements, Sport, Workout
from edgefit.infrastructure.inference import OllamaProvider
from edgefit.infrastructure.openshell import OpenShellReview
from edgefit.infrastructure.settings import select_model

CASES = Path(__file__).resolve().parents[2] / "examples/coaching.tsv"
NOW = datetime(2026, 2, 4, 12, tzinfo=UTC)
ZONE = ZoneInfo("UTC")


def sessions():
    return [
        Workout(
            sport,
            NOW - timedelta(days=days),
            timedelta(minutes=minutes),
            measurements=Measurements(distance_m=distance),
        )
        for days, sport, minutes, distance in [
            (0, Sport.INDOOR_CARDIO, 40, None),
            (1, Sport.YOGA, 20, None),
            (2, Sport.RUNNING, 30, 5000),
            (2, Sport.STRENGTH, 25, None),
            (6, Sport.RUNNING, 32, 5000),
        ]
    ]


def cases():
    with CASES.open(encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", help="Also run local answer checks")
    parser.add_argument("--limit", type=int, help="Maximum generations for each intent")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("limit must be positive")
    if args.model:
        try:
            args.model = select_model(args.model)
        except InferenceError as exc:
            parser.error(str(exc))
    rows = sessions()
    report = weekly_report(rows, NOW.date(), ZONE)
    suite = cases()
    errors = direct = blocked = failed = 0
    calls = Counter()
    for n, case in enumerate(suite, 1):
        question, previous = case["question"], case["previous"]
        ctx = evidence(rows, NOW.date(), ZONE, question, previous)
        if ctx.intent != case["intent"]:
            errors += 1
            print(f"{n}: expected {case['intent']}, got {ctx.intent} — {question}")
        if ctx.direct:
            direct += 1
            continue
        if not args.model or (args.limit and calls[ctx.intent] >= args.limit):
            continue
        calls[ctx.intent] += 1
        coach = Coach(
            OllamaProvider(args.model), ctx.facts, question, previous, "", {}, ctx.intent
        )
        start = perf_counter()
        try:
            answer = weekly_insights(report, OpenShellReview(coach))
            blocked += bool(coach.rejection)
            print(
                f"{n} {ctx.intent} {perf_counter() - start:.1f}s {coach.rejection or 'ok'}"
                f" — {question}\n{answer}",
                flush=True,
            )
        except InferenceError as exc:
            print(f"{n}: {exc}")
            failed += 1
    print(f"Routing {len(suite) - errors}/{len(suite)} correct. {direct} direct responses.")
    if args.model:
        print(f"{args.model}: {calls.total()} attempted, {blocked} withheld, {failed} failed.")
    return int(bool(errors or failed))


if __name__ == "__main__":
    raise SystemExit(main())
