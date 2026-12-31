"""A conservative draft based on repeated workout weekdays."""

from collections import Counter
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from edgefit.domain.workout import Sport, Workout


def draft_week(workouts: list[Workout], today: date, zone: ZoneInfo) -> list[dict]:
    days: dict[date, set[Sport]] = {}
    for w in workouts:
        d = w.started_at.astimezone(zone).date()
        if 0 <= (today - d).days < 56:
            days.setdefault(d, set()).add(w.sport)
    counts = Counter(
        (d.weekday(), sport) for d, sports in days.items() for sport in sorted(sports)
    )
    easy = {Sport.WALKING, Sport.YOGA}
    occupied = {0} if days.get(today, set()) - easy else set()
    chosen = {}
    # Strongest weekday patterns first. Leave room between demanding sessions.
    for (weekday, sport), frequency in counts.most_common():
        offset = (weekday - today.weekday()) % 7 or 7
        if frequency < 2 or offset in chosen or len(chosen) >= 4:
            continue
        if sport not in easy:
            if occupied.intersection({offset - 1, offset + 1}):
                continue
            occupied.add(offset)
        chosen[offset] = (sport, frequency)
    return [
        {"day": (today + timedelta(days=i)).isoformat(), "sport": sport, "matches": count}
        for i in range(1, 8)
        for sport, count in [chosen.get(i, (None, 0))]
    ]
