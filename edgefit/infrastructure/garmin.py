"""Single-athlete Garmin adapters. Keep account data and transport out of the domain."""

import csv
import json
import re
import ssl
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
from zoneinfo import ZoneInfo

import certifi

from edgefit.domain.readiness import DailyReading
from edgefit.domain.workout import Measurements, Sport, Workout
from edgefit.infrastructure.device import session_id

HOST = "personal.connectapi.garmin.com"
TOKEN_PATH = "/personalapitoken-service/personal-api/personal-api-key/token"
SEARCH_PATH = "/activitylist-service/activities/search/activities"
SPORTS = {
    "running": Sport.RUNNING,
    "treadmill_running": Sport.RUNNING,
    "track_running": Sport.RUNNING,
    "trail_running": Sport.RUNNING,
    "indoor_running": Sport.RUNNING,
    "walking": Sport.WALKING,
    "indoor_cardio": Sport.INDOOR_CARDIO,
    "indoor_cycling": Sport.INDOOR_CYCLING,
    "open_water_swimming": Sport.OPEN_WATER_SWIMMING,
    "strength_training": Sport.STRENGTH,
    "yoga": Sport.YOGA,
    "boxing": Sport.BOXING,
    "muay_thai": Sport.MUAY_THAI,
    "barrys": Sport.BARRYS,
}


def _workout(kind: str, start: datetime, elapsed: timedelta) -> Workout:
    sport = SPORTS.get(kind.strip().lower().replace(" ", "_"))
    if sport is None:
        raise ValueError("Unsupported Garmin activity type")
    start = start.astimezone(UTC).replace(microsecond=0)
    # The single-athlete CSV lacks Garmin IDs. Reuse the FIT identity across sources.
    return Workout(sport, start, elapsed, session_id(start))


def _local_start(value: str, zone: ZoneInfo) -> datetime:
    local = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    options = {local.replace(tzinfo=zone, fold=f).astimezone(UTC) for f in (0, 1)}
    valid = [v for v in options if v.astimezone(zone).replace(tzinfo=None) == local]
    if len(valid) != 1:
        raise ValueError("Ambiguous or nonexistent local start")
    return valid[0]


def _seconds(raw: str) -> float:
    if not re.fullmatch(r"\d+:[0-5]\d:[0-5]\d(?:\.\d+)?", raw):
        raise ValueError
    h, m, s = raw.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def _distance(row: dict, unit: str, timer: float | None) -> float | None:
    scale = {"mi": 1609.344, "km": 1000}[unit]
    raw = row["Distance"]
    if row["Activity Type"] == "Track Running":
        # Garmin may report track distance in metres even in imperial exports.
        # Require the recorded pace to agree before interpreting an ambiguous value.
        pace = row.get("Avg Pace", "")
        if not timer or not re.fullmatch(r"[0-9]+:[0-5][0-9]", pace):
            return None
        minutes, seconds = map(int, pace.split(":"))
        pace_s = minutes * 60 + seconds
        expected = timer * scale / pace_s if pace_s else 0
        distance = float(raw.replace(",", ""))
        for candidate in (distance, distance * scale):
            if expected and abs(candidate - expected) / expected < 0.02:
                return candidate
        return None
    return float(raw) * scale


def read_csv(path: Path, zone: ZoneInfo, distance_unit: str | None = None) -> list[Workout]:
    workouts = []
    with path.open(encoding="utf-8-sig", newline="") as source:
        rows = csv.DictReader(source)
        if not {"Date", "Activity Type", "Elapsed Time"} <= set(rows.fieldnames or []):
            raise ValueError("Expected an English Garmin Connect activities export")
        for index, row in enumerate(rows, 2):
            try:
                elapsed = timedelta(seconds=_seconds(row["Elapsed Time"]))
                start = _local_start(row["Date"], zone)
                workout = _workout(row["Activity Type"], start, elapsed)
                if (
                    distance_unit
                    and workout.sport == Sport.RUNNING
                    and row.get("Distance") not in (None, "", "--")
                ):
                    timer = _seconds(row["Time"]) if row.get("Time") else None
                    meters = _distance(row, distance_unit, timer)
                    workout = replace(workout, measurements=Measurements(meters, timer))
                workouts.append(workout)
            except (AttributeError, ValueError, TypeError, OverflowError):
                raise ValueError(
                    f"Check activity type, date, zone or elapsed time on row {index}"
                ) from None
    return workouts


def _request(method: str, path: str, authorization: str):
    context = ssl.create_default_context()
    if not context.cert_store_stats()["x509_ca"]:
        context.load_verify_locations(cafile=certifi.where())
    connection = HTTPSConnection(HOST, timeout=30, context=context)
    try:
        accept = "*/*" if path == TOKEN_PATH else "application/json"
        connection.request(
            method, path, headers={"Authorization": authorization, "Accept": accept}
        )
        response = connection.getresponse()
        if response.status == 204 and method == "GET":
            return None
        if response.status != 200:
            raise ConnectionError(f"Garmin returned HTTP {response.status}")
        body = response.read()
        if path == TOKEN_PATH and response.headers.get_content_type() == "text/plain":
            return {"access_token": body.decode("ascii").strip()}
        return json.loads(body)
    except ssl.SSLCertVerificationError:
        raise ConnectionError("Garmin TLS certificate verification failed") from None
    except json.JSONDecodeError:
        stage = "token" if path == TOKEN_PATH else "activities"
        raise ValueError(f"Garmin returned invalid JSON for {stage}") from None
    except (ValueError, HTTPException):
        raise ValueError("Malformed Garmin request or HTTP response") from None
    finally:
        connection.close()


def _authorize(key: str) -> str:
    if not key.strip():
        raise ValueError("Provide a Garmin key")
    auth = _request("POST", TOKEN_PATH, "ApiKey " + key.strip())
    if not isinstance(auth, dict):
        raise ValueError("Unexpected Garmin token response")
    token = auth.get("access_token") or auth.get("accessToken")
    if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9._~+/=-]+", token):
        raise ValueError("Missing Garmin access token")
    return token


def fetch_activities(key: str, limit: int = 30) -> tuple[list[Workout], int]:
    """Fetch a bounded snapshot of the most recent activity summaries."""
    if not 1 <= limit <= 99 or not key.strip():
        raise ValueError("Provide a personal API key and a limit from 1 to 99")
    token = _authorize(key)
    rows = _request(
        "GET", f"{SEARCH_PATH}?start=0&limit={limit}&sortOrder=desc", "Bearer " + token
    )
    if not isinstance(rows, list):
        raise ValueError("Unexpected Garmin activity response")
    workouts = []
    for row in rows:
        try:
            kind = row["activityType"]["typeKey"]
            if kind not in SPORTS:
                continue
            start = datetime.fromisoformat(row["startTimeGMT"])
            if start.tzinfo is None:
                start = start.replace(tzinfo=UTC)
            workout = _workout(kind, start, timedelta(seconds=row["elapsedDuration"]))
            zones = tuple(row.get(f"hrTimeInZone_{i}") for i in range(1, 6))
            metrics = Measurements(
                distance_m=row.get("distance"),
                timer_s=row.get("duration"),
                load=row.get("activityTrainingLoad"),
                zones_s=zones if None not in zones and any(zones) else None,
            )
            workouts.append(replace(workout, measurements=metrics))
        except (KeyError, ValueError, TypeError, OverflowError):
            raise ValueError("Invalid Garmin activity summary") from None
    return workouts, len(rows) - len(workouts)


def fetch_readings(key: str, end: date) -> list[DailyReading]:
    """Fetch exactly today's calendar date and the previous 28 days."""
    auth = "Bearer " + _authorize(key)
    start = end - timedelta(days=28)
    query = f"?startDate={start}&endDate={end}"
    days = {}
    for path, wrapper, field, source in [
        (
            "/sleep-service/sleep/dailySleepSummariesByDate" + query,
            None,
            "sleep_s",
            "sleepTimeSeconds",
        ),
        (
            "/usersummary-service/v2/dailysummaries" + query,
            "data",
            "resting_bpm",
            "restingValue",
        ),
        (f"/hrv-service/hrv/daily/{start}/{end}", "hrvSummaries", "hrv_ms", "lastNightAvg"),
    ]:
        result = _request("GET", path, auth)
        if result is None:
            continue
        try:
            rows = result[wrapper] if wrapper else result
            if not isinstance(rows, list):
                raise TypeError
            for row in rows:
                if not row.get("calendarDate"):
                    continue
                day = date.fromisoformat(row["calendarDate"])
                info = (row.get("heartRate") or {}) if field == "resting_bpm" else row
                value = info.get(source)
                if start <= day <= end and type(value) is int and value > 0:
                    days.setdefault(day, {})[field] = value
        except (TypeError, KeyError, AttributeError, ValueError):
            raise ValueError(f"Unexpected Garmin daily response for {field}") from None
    return [DailyReading(day, **values) for day, values in sorted(days.items())]
