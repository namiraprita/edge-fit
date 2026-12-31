"""Shared identifier for single-athlete activity imports without common provider IDs."""

from datetime import UTC, datetime
from uuid import NAMESPACE_URL, UUID, uuid5


def session_id(start: datetime) -> UUID:
    # Keep the original FIT namespace stable across upgrades and CSV reimports.
    instant = start.astimezone(UTC).replace(microsecond=0)
    return uuid5(NAMESPACE_URL, f"edgefit:fit:{instant.isoformat()}")
