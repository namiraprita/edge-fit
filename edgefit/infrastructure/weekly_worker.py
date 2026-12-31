"""Standalone OpenShell workload. Receives a weekly prompt on stdin."""

import json
import math
import sys


def review(prompt: str) -> str:
    report = json.loads(prompt)["report"]
    current = report["current"]
    sports = report["by_sport"].values()
    for key in ("sessions", "duration_seconds"):
        if not math.isclose(sum(row[key] for row in sports), current[key], abs_tol=1e-6):
            raise ValueError(f"Sport totals disagree on {key}")
    for key, value in current.items():
        delta = value - report["previous"][key]
        if not math.isclose(delta, report["change"][key], abs_tol=1e-6):
            raise ValueError(f"Weekly change disagrees on {key}")
    if not current["sessions"]:
        return "no_sessions"
    return "generate_recap"


if __name__ == "__main__":
    print(review(sys.stdin.readline()))
