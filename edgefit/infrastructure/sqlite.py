import json
import sqlite3
from collections.abc import Sequence
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from uuid import UUID

from edgefit.domain.readiness import DailyReading
from edgefit.domain.workout import Measurements, Sport, Workout

MICROSECOND = timedelta(microseconds=1)


class SQLiteWorkoutRepository:
    """File-backed storage. Each batch owns one transaction and connection."""

    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path)) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS workouts (
                    id TEXT PRIMARY KEY NOT NULL,
                    sport TEXT NOT NULL,
                    started_utc TEXT NOT NULL,
                    duration_us INTEGER NOT NULL CHECK (duration_us > 0)
                ) STRICT
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS measurements (
                    workout_id TEXT PRIMARY KEY REFERENCES workouts(id),
                    distance_m REAL, timer_s REAL, load REAL, zones_s TEXT
                ) STRICT
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS daily_readings (
                    day TEXT PRIMARY KEY, sleep_s INTEGER, resting_bpm INTEGER, hrv_ms INTEGER
                ) STRICT
            """)

    def coach_memory(self) -> dict[str, str]:
        with closing(sqlite3.connect(self.path)) as db:
            if not db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='coach_memory'"
            ).fetchone():
                return {}
            return dict(db.execute("SELECT name, value FROM coach_memory"))

    def save_coach_memory(self, values: dict[str, str]) -> None:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS coach_memory "
                "(name TEXT PRIMARY KEY, value TEXT NOT NULL) STRICT"
            )
            db.execute("DELETE FROM coach_memory")
            db.executemany("INSERT INTO coach_memory VALUES (?,?)", values.items())

    def save_readings(self, readings: Sequence[DailyReading]) -> None:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executemany(
                """
                INSERT INTO daily_readings VALUES (?,?,?,?)
                ON CONFLICT(day) DO UPDATE SET
                  sleep_s=coalesce(excluded.sleep_s,sleep_s),
                  resting_bpm=coalesce(excluded.resting_bpm,resting_bpm),
                  hrv_ms=coalesce(excluded.hrv_ms,hrv_ms)
            """,
                [(r.day.isoformat(), r.sleep_s, r.resting_bpm, r.hrv_ms) for r in readings],
            )

    def daily_readings(self) -> list[DailyReading]:
        with closing(sqlite3.connect(self.path)) as db:
            return [
                DailyReading(date.fromisoformat(d), s, r, h)
                for d, s, r, h in db.execute(
                    "SELECT day,sleep_s,resting_bpm,hrv_ms FROM daily_readings ORDER BY day"
                )
            ]

    def insert_batch(self, workouts: Sequence[Workout]) -> int:
        inserted = 0
        with closing(sqlite3.connect(self.path)) as db, db:
            for workout in workouts:
                key = str(workout.id)
                values = (
                    workout.sport.value,
                    workout.started_at.astimezone(UTC).isoformat(timespec="microseconds"),
                    workout.duration // MICROSECOND,
                )
                cursor = db.execute(
                    """INSERT INTO workouts (id, sport, started_utc, duration_us)
                       VALUES (?, ?, ?, ?) ON CONFLICT(id) DO NOTHING""",
                    (key, *values),
                )
                if cursor.rowcount:
                    inserted += 1
                else:
                    existing = db.execute(
                        "SELECT sport, started_utc, duration_us FROM workouts WHERE id = ?",
                        (key,),
                    ).fetchone()
                    if existing != values:
                        raise ValueError(f"Conflicting workout ID {key}")
                m = workout.measurements
                if m != Measurements():
                    db.execute(
                        """
                        INSERT INTO measurements VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(workout_id) DO UPDATE SET
                            distance_m=coalesce(excluded.distance_m,distance_m),
                            timer_s=coalesce(excluded.timer_s,timer_s),
                            load=coalesce(excluded.load,load),
                            zones_s=coalesce(excluded.zones_s,zones_s)
                    """,
                        (
                            key,
                            m.distance_m,
                            m.timer_s,
                            m.load,
                            json.dumps(m.zones_s) if m.zones_s else None,
                        ),
                    )
        return inserted

    def list_all(self) -> list[Workout]:
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute(
                "SELECT id, sport, started_utc, duration_us, distance_m, timer_s, "
                "load, zones_s "
                "FROM workouts LEFT JOIN measurements ON workout_id=id "
                "ORDER BY started_utc, id"
            )
            return [
                Workout(
                    Sport(sport),
                    datetime.fromisoformat(start),
                    timedelta(microseconds=us),
                    id=UUID(key),
                    measurements=Measurements(
                        distance, timer, load, tuple(json.loads(zones)) if zones else None
                    ),
                )
                for key, sport, start, us, distance, timer, load, zones in rows
            ]
