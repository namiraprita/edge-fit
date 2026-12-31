"""Local nearest-example classifier. No model downloads or personal training data."""

import math
import re
from collections import Counter
from enum import StrEnum


class Intent(StrEnum):
    HISTORY = "history"
    PLANNING = "planning"
    RECOVERY = "recovery"
    NUTRITION = "nutrition"
    SAFETY = "safety"
    CLARIFY = "clarify"


# Seed utterances are separate from the regression suite.
SEEDS = {
    Intent.HISTORY: (
        "what did I log yesterday",
        "what did I do today",
        "pace",
        "how was my run",
        "how was my last session",
        "when did I last train",
        "summarize my week",
        "show my recent activities",
        "how many sessions this week",
        "total minutes last week",
        "compare my pace and distance",
        "am I getting faster",
        "how have my times changed",
        "is my endurance improving",
        "what progress have I made",
        "how far did I go",
        "review my latest workout",
        "how long was it",
    ),
    Intent.PLANNING: (
        "what should I do today",
        "should I run today",
        "what should I do after training",
        "should I train tomorrow",
        "build a schedule for next week",
        "help me plan my weekend",
        "prepare for an upcoming class",
        "what should I do next",
        "suggest a workout",
        "fit a class into my routine",
        "what should I focus on next",
        "can I train tonight",
        "move a workout to another day",
        "how can I keep today easy",
        "what about tomorrow",
        "how to balance training days",
        "before my next session",
    ),
    Intent.RECOVERY: (
        "do I need a rest day",
        "how is my recovery",
        "I feel tired",
        "my legs are sore",
        "my energy is low",
        "how was my sleep",
        "check my readiness",
        "I am exhausted",
        "how can I recover",
        "what does my HRV say",
        "my resting heart rate",
        "fatigue",
        "should I take a break",
        "I slept poorly",
        "am I ready to train",
    ),
    Intent.NUTRITION: (
        "what should I eat",
        "meal ideas",
        "quick recipe",
        "what to drink",
        "plant based snack",
        "suggest a snack",
        "what foods have protein",
        "how can I fuel my workout",
        "suggest breakfast",
        "hydration tips",
        "what to have for dinner",
        "lunch ideas",
        "dinner ideas",
        "easy meals",
        "I am hungry",
        "what carbs can I pack",
        "make that meal vegan",
        "something faster to prepare",
        "what about a smoothie",
        "how to refuel",
        "nutrition advice",
    ),
}


STOP = set(
    "a an my me about for the to is it i can you and in on that of do what how should".split()
)


def features(text: str) -> set[str]:
    words = re.findall("[a-z]+", text.lower())
    tokens = set(words) - STOP
    return tokens | {
        f"{a} {b}" for a, b in zip(words, words[1:], strict=False) if a in tokens or b in tokens
    }


_EXAMPLES = [(label, features(s)) for label, rows in SEEDS.items() for s in rows]
_COUNTS = Counter(token for _, row in _EXAMPLES for token in row)
_WEIGHTS = {t: math.log((1 + len(_EXAMPLES)) / n) ** 2 for t, n in _COUNTS.items()}


def classify(text: str, previous: str = "") -> Intent:
    """Cosine similarity over binary TF-IDF vectors, ignoring unknown words."""

    def predict(question: str) -> Intent:
        query = features(question).intersection(_WEIGHTS)
        best, result = 0.0, Intent.CLARIFY
        for label, row in _EXAMPLES:
            overlap = row & query
            if not overlap:
                continue
            score = sum(_WEIGHTS[t] for t in sorted(overlap)) / math.sqrt(
                sum(_WEIGHTS[t] for t in sorted(row)) * sum(_WEIGHTS[t] for t in sorted(query))
            )
            if score > best:
                result, best = label, score
        return result if best >= 0.24 else Intent.CLARIFY

    intent = predict(text)
    if (
        intent == Intent.CLARIFY
        and previous
        and re.search(r"\b(it|that|those|them|instead|about|again|more)\b", text, re.I)
    ):
        return predict(previous)
    return intent
