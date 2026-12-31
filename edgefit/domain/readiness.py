"""Descriptive comparisons for daily planning. No medical thresholds or fitness score."""

from dataclasses import dataclass
from datetime import date, timedelta
from statistics import median
from zoneinfo import ZoneInfo

from edgefit.domain.workout import Sport, Workout


@dataclass(frozen=True)
class DailyReading:
    day: date
    sleep_s: int | None = None
    resting_bpm: int | None = None
    hrv_ms: int | None = None

    def __post_init__(self):
        for value in (self.sleep_s, self.resting_bpm, self.hrv_ms):
            if value is not None and (type(value) is not int or value <= 0):
                raise ValueError("Readings must be positive integers or missing")
        if self.sleep_s and self.sleep_s > 86400:
            raise ValueError("Invalid daily sleep duration")


def compare(readings: dict[date, DailyReading], today: date, key: str) -> dict:
    values = [
        getattr(readings[d], key) if d in readings else None
        for d in (today - timedelta(days=i) for i in range(28, -1, -1))
    ]
    prior = [v for v in values[:-1] if v is not None]
    current = values[-1]
    typical = median(prior) if len(prior) >= 7 else None
    # Relative rank is descriptive. Ties are never treated as an unusual extreme.
    flag = False
    if typical is not None and current is not None:
        beyond = sum(v < current if key == "resting_bpm" else v > current for v in prior)
        flag = beyond / len(prior) >= 0.8
    return dict(value=current, typical=typical, count=len(prior), flag=flag, history=values)


def readiness(
    readings: list[DailyReading], sessions: list[Workout], today: date, zone: ZoneInfo
) -> dict:
    records = {r.day: r for r in readings if r.day <= today}
    metrics = {k: compare(records, today, k) for k in ("sleep_s", "resting_bpm", "hrv_ms")}
    days = {w.started_at.astimezone(zone).date() for w in sessions}
    active = sum(today - timedelta(days=i) in days for i in range(7))
    consecutive = 0
    for i in range(7):
        if today - timedelta(days=i) not in days:
            break
        consecutive += 1
    available = sum(
        m["typical"] is not None and m["value"] is not None for m in metrics.values()
    )
    signals = sum(m["flag"] for m in metrics.values())
    reasons = []
    yesterday = today - timedelta(days=1)
    previous = [w for w in sessions if w.started_at.astimezone(zone).date() == yesterday]
    vigorous = {Sport.BOXING, Sport.MUAY_THAI, Sport.BARRYS}
    hard_yesterday = any(w.sport in vigorous for w in previous)
    lifted = any(w.sport == Sport.STRENGTH for w in previous)
    # Compare observed Z4 + Z5 time with the athlete's other recorded days.
    upper = {}
    for w in sessions:
        d = w.started_at.astimezone(zone).date()
        if w.measurements.zones_s and 1 <= (today - d).days <= 28:
            upper[d] = upper.get(d, 0) + sum(w.measurements.zones_s[3:])
    past = [v for d, v in upper.items() if d != yesterday]
    high_zone_day = (
        len(past) >= 7 and sum(v < upper.get(yesterday, 0) for v in past) / len(past) >= 0.8
    )
    if high_zone_day:
        reasons.append(
            "Yesterday’s zone 4–5 time exceeded 80% of other measured training days."
        )
    elif hard_yesterday:
        reasons.append(
            "Yesterday included a combat or Barry’s session. Check for lingering fatigue."
        )
    elif lifted:
        reasons.append("Strength work was logged yesterday. Consider rotating muscle groups.")

    if active == 7:
        reasons.append("Sessions were logged on all seven days.")
    elif consecutive >= 2:
        reasons.append(f"You’ve logged {consecutive} active days in a row, including today.")
    elif today in days:
        reasons.append("A session is already logged today.")
    for k, description in (
        ("sleep_s", "Sleep was shorter"),
        ("resting_bpm", "Resting HR was higher"),
        ("hrv_ms", "Overnight HRV was lower"),
    ):
        if metrics[k]["flag"]:
            reasons.append(f"{description} than at least 80% of your prior readings.")
    if available < 3:
        reasons.append(f"Only {available} of 3 signals can be compared today.")
    if active == 7 or signals >= 2:
        rested = (
            "Consider a rest day",
            "Leave hard intervals, Barry’s and sparring for another day. If comfortable, "
            "try gentle mobility or a short walk.",
        )
    elif signals or today in days or available < 3 or high_zone_day or hard_yesterday:
        rested = (
            "Keep it easy",
            "If you feel well, choose a comfortable walk or gentle yoga. If you already "
            "trained today, consider finishing there.",
        )
    elif lifted:
        rested = (
            "Vary your session",
            "If comfortable, try an easy run or yoga rather than working sore muscles again.",
        )
    else:
        rested = (
            "Follow your usual plan",
            "If you feel well, choose one familiar session such as a conversational run, "
            "strength work or boxing technique. Ease off if you feel worse.",
        )
    plans = {
        "default": (
            "Check in before planning" if rested[0] == "Follow your usual plan" else rested[0],
            "Choose how you feel to personalize today’s suggestion."
            if rested[0] == "Follow your usual plan"
            else rested[1],
        ),
        "rested": rested,
        "tired": (
            "Make today a rest day",
            "Skip intense training. Prioritize food, fluids and sleep, then reassess tomorrow.",
        ),
        "sore": (
            "Give sore muscles a break",
            "Postpone heavy work for sore muscles. Rest or take a comfortable walk if it "
            "feels good. Stop if it hurts.",
        ),
        "pain": (
            "Pause training",
            "Stop the activity that hurts. Seek medical advice for persistent or "
            "worsening pain. Seek urgent care for severe pain or a serious injury.",
        ),
    }
    return {
        "metrics": metrics,
        "plans": plans,
        "reasons": reasons,
        "latest": max(records).isoformat() if records else None,
    }
