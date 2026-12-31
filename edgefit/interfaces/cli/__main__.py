import argparse
import json
import os
import sqlite3
import sys
import warnings
from dataclasses import asdict
from datetime import date, datetime, timedelta
from getpass import GetPassWarning, getpass
from pathlib import Path
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from edgefit.application.analytics import summarize_week
from edgefit.application.benchmark import benchmark
from edgefit.application.inference import InferenceError, weekly_insights
from edgefit.application.workouts import import_device_sessions, import_workouts
from edgefit.domain.workout import Sport, Workout
from edgefit.infrastructure.fit import read_fit
from edgefit.infrastructure.garmin import fetch_activities, fetch_readings, read_csv
from edgefit.infrastructure.inference import OllamaProvider, SimulatedProvider
from edgefit.infrastructure.openshell import OpenShellReview
from edgefit.infrastructure.settings import private_database, select_model
from edgefit.infrastructure.sqlite import SQLiteWorkoutRepository


def read_workouts(path: Path) -> list[Workout]:
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("Expected a JSON array of workouts")
    workouts = []
    for index, record in enumerate(records, start=1):
        try:
            if not isinstance(record, dict):
                raise ValueError("Expected a JSON object")
            seconds = record["duration_seconds"]
            if type(seconds) is not int:
                raise ValueError("duration_seconds must be an integer")
            if not isinstance(record["id"], str):
                raise ValueError("id must be a UUID string")
            workouts.append(
                Workout(
                    sport=Sport(record["sport"]),
                    started_at=datetime.fromisoformat(record["started_at"]),
                    duration=timedelta(seconds=seconds),
                    id=UUID(record["id"]),
                )
            )
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"Workout {index}: {exc}") from exc
    return workouts


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="edgefit")
    storage = parser.add_mutually_exclusive_group()
    storage.add_argument("--db", type=Path)
    storage.add_argument("--profile", help="Named private database for one athlete")
    timezone = os.environ.get("EDGEFIT_TIMEZONE", "UTC")
    storage.add_argument(
        "--personal", action="store_true", help="Use the private user database"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("import").add_argument("file", type=Path)
    csv_import = commands.add_parser("import-csv", help="Import Garmin Connect activities")
    csv_import.add_argument("file", type=Path)
    csv_import.add_argument("--timezone", required=True)
    csv_import.add_argument("--distance-unit", choices=("mi", "km"))
    fit = commands.add_parser("import-fit", help="Import FIT or ZIP activities")
    fit.add_argument("file", type=Path)
    fit.add_argument("--sport", type=Sport, choices=list(Sport))
    sync = commands.add_parser("sync-garmin", help="Fetch recent Garmin activity summaries")
    health = commands.add_parser("sync-recovery", help="Sync 29 days of daily Garmin readings")
    health.add_argument(
        "--timezone",
        default=os.getenv("EDGEFIT_TIMEZONE"),
        help="Garmin calendar timezone (default system local)",
    )
    sync.add_argument("--limit", type=int, default=30)
    commands.add_parser("list")
    web = commands.add_parser("dashboard", help="Serve the local training dashboard")
    web.add_argument("--timezone", default=timezone)
    web.add_argument("--port", type=int, default=8765)
    summary = commands.add_parser("summary", help="Compare two calendar weeks as compact JSON")
    insights = commands.add_parser("insights", help="Preview or generate a weekly recap")
    insights.add_argument(
        "--sandbox",
        action="store_true",
        help="Review weekly totals in the local EdgeFit OpenShell VM",
    )
    bench = commands.add_parser("benchmark", help="Measure sequential weekly recap requests")
    bench.add_argument("--runs", type=int, default=3)
    for command in (summary, insights, bench):
        command.add_argument(
            "--week",
            required=True,
            type=date.fromisoformat,
            help="Any date in the target week (YYYY-MM-DD)",
        )
        command.add_argument(
            "--timezone",
            default=timezone,
            help="IANA reporting zone (defaults to EDGEFIT_TIMEZONE or UTC)",
        )
    for command in (insights, bench):
        command.add_argument("--provider", choices=("simulated", "ollama"), default="simulated")
        command.add_argument("--model", help="Installed local Ollama tag")
    args = parser.parse_args(argv)
    try:
        private_import = args.command in (
            "import-csv",
            "import-fit",
            "sync-garmin",
            "sync-recovery",
        )
        if args.db is None:
            if args.personal or args.profile is not None or private_import:
                args.db = private_database(args.profile)
            else:
                args.db = Path("data/edgefit.sqlite3")
        if args.command == "dashboard":
            from edgefit.interfaces.dashboard.server import dashboard

            if not args.db.is_file():
                parser.error("Database missing. Import workouts first or select --personal.")
            with dashboard(
                SQLiteWorkoutRepository(args.db),
                ZoneInfo(args.timezone),
                args.port,
                profile=args.profile,
            ) as http:
                print(f"EdgeFit at http://127.0.0.1:{http.server_port}", flush=True)
                try:
                    http.serve_forever()
                except KeyboardInterrupt:
                    pass
            return
        if private_import or args.command == "import":
            if args.command in ("sync-garmin", "sync-recovery"):
                if not sys.stdin.isatty():
                    parser.error("Run in a local terminal for hidden API key entry")
                if args.command == "sync-garmin" and not 1 <= args.limit <= 99:
                    parser.error("--limit must be 1 to 99")
                with warnings.catch_warnings():
                    warnings.simplefilter("error", GetPassWarning)
                    try:
                        if args.command == "sync-recovery":
                            today = datetime.now(
                                ZoneInfo(args.timezone) if args.timezone else None
                            ).date()
                            readings = fetch_readings(
                                getpass("Garmin Personal API key: "), today
                            )
                            SQLiteWorkoutRepository(args.db).save_readings(readings)
                            print(f"Synced {len(readings)} days of recovery records.")
                            for field in ("sleep_s", "resting_bpm", "hrv_ms"):
                                print(
                                    field, sum(getattr(r, field) is not None for r in readings)
                                )
                            return
                        workouts, skipped = fetch_activities(
                            getpass("Garmin Personal API key: "), args.limit
                        )
                    except (GetPassWarning, EOFError):
                        parser.error("Secure key input unavailable. Run in a local terminal.")
                print(f"Unsupported activities skipped: {skipped}")
            elif args.command == "import-csv":
                workouts = read_csv(args.file, ZoneInfo(args.timezone), args.distance_unit)
            elif args.command == "import-fit":
                workouts = read_fit(args.file, args.sport)
            else:
                workouts = read_workouts(args.file)
            save = import_device_sessions if private_import else import_workouts
            result = save(SQLiteWorkoutRepository(args.db), workouts)
            print(f"Inserted {result.inserted}, skipped {result.skipped}")
        elif args.command in ("summary", "insights", "benchmark"):
            zone = ZoneInfo(args.timezone)
            if not args.db.is_file():
                parser.error("Database missing. Import workouts first.")
            report = summarize_week(SQLiteWorkoutRepository(args.db), args.week, zone)
            if args.command == "summary":
                print(json.dumps(asdict(report), separators=(",", ":")))
                return
            if args.provider == "simulated":
                if args.model:
                    parser.error("--model requires --provider ollama")
                model = None
                provider = SimulatedProvider()
                label = "Simulated · no model loaded"
            else:
                model = select_model(args.model)
                provider = OllamaProvider(model)
                label = f"Ollama · {model}"
            if args.command == "benchmark":
                result = benchmark(report, provider, args.runs)
                print(
                    json.dumps({"provider": args.provider, "model": model, **result}, indent=2)
                )
            else:
                if args.sandbox:
                    provider = OpenShellReview(provider)
                    label += " · OpenShell review"
                print(f"[{label}]", weekly_insights(report, provider), sep="\n")
        else:
            for workout in SQLiteWorkoutRepository(args.db).list_all():
                print(
                    workout.started_at.isoformat(),
                    workout.sport.value,
                    workout.duration,
                    workout.id,
                )
    except (
        InferenceError,
        ZoneInfoNotFoundError,
        OSError,
        ValueError,
        OverflowError,
        sqlite3.Error,
    ) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
