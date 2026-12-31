"""Read activity sessions locally. Keep vendor-specific fields out of the domain."""

from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from garmin_fit_sdk import Decoder, Stream

from edgefit.domain.workout import Measurements, Sport, Workout
from edgefit.infrastructure.device import session_id

MAX_BYTES = 64 * 1024 * 1024


def session_sport(session: dict) -> Sport:
    match session.get("sub_sport"):
        case "strength_training":
            return Sport.STRENGTH
        case "yoga":
            return Sport.YOGA
    match session.get("sport"):
        case "running":
            return Sport.RUNNING
        case "walking":
            return Sport.WALKING
        case "boxing":
            return Sport.BOXING
    raise ValueError("Unrecognized FIT sport. Import this session separately with --sport.")


def decode_activity(data: bytes, sport: Sport | None = None) -> list[Workout]:
    if not 0 < len(data) <= MAX_BYTES:
        raise ValueError("FIT file is empty or exceeds 64 MiB")
    try:
        with closing(Stream.from_byte_array(bytearray(data))) as stream:
            decoder = Decoder(stream)
            if not decoder.check_integrity():
                raise ValueError
            stream.reset()
            messages, errors = Decoder(stream).read(merge_heart_rates=False)
            if errors:
                raise ValueError
    except Exception as exc:
        raise ValueError("FIT integrity or decoding failed") from exc
    ids = messages.get("file_id_mesgs", [])
    sessions = messages.get("session_mesgs", [])
    if len(ids) != 1 or ids[0].get("type") != "activity" or not sessions:
        raise ValueError("Expected a FIT activity with session records")
    if sport and len(sessions) != 1:
        raise ValueError("--sport applies to single-session activities only")
    workouts = []
    for session in sessions:
        start = session.get("start_time")
        seconds = session.get("total_elapsed_time")
        if not isinstance(start, datetime) or start.utcoffset() is None:
            raise ValueError("FIT session needs a UTC start time")
        if type(seconds) not in (float, int):
            raise ValueError("FIT session needs elapsed time")
        start = start.astimezone(UTC)
        workouts.append(
            Workout(
                sport=sport or session_sport(session),
                started_at=start,
                duration=timedelta(seconds=seconds),
                id=session_id(start),
                measurements=Measurements(
                    session.get("total_distance"), session.get("total_timer_time")
                )
                if session.get("total_distance")
                else Measurements(),
            )
        )
    return workouts


def read_fit(path: Path, sport: Sport | None = None) -> list[Workout]:
    if path.suffix.lower() == ".fit":
        with path.open("rb") as source:
            return decode_activity(source.read(MAX_BYTES + 1), sport)
    if path.suffix.lower() != ".zip":
        raise ValueError("Expected a FIT file or a ZIP containing FIT activities")
    try:
        with ZipFile(path) as archive:
            files = [
                f
                for f in archive.infolist()
                if f.filename.lower().endswith(".fit")
                and not Path(f.filename).name.startswith("._")
            ]
            if not files or sum(f.file_size for f in files) > MAX_BYTES:
                raise ValueError("ZIP must contain FIT activities totaling at most 64 MiB")
            if sport and len(files) != 1:
                raise ValueError("--sport needs one FIT file")
            return [
                workout for f in files for workout in decode_activity(archive.read(f), sport)
            ]
    except (BadZipFile, RuntimeError) as exc:
        raise ValueError("Unreadable or encrypted ZIP") from exc
