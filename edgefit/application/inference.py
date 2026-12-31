import json
import re
from dataclasses import asdict
from typing import Protocol

from edgefit.domain.analytics import WeeklyReport


class InferenceProvider(Protocol):
    """Local text inference boundary. Adapters own model and device settings."""

    def generate(self, prompt: str) -> str: ...


class InferenceError(Exception):
    """The chosen provider could not complete generation."""


def weekly_prompt(report: WeeklyReport) -> str:
    return json.dumps(
        {
            "task": (
                "In three short sentences compare recorded sessions, active days and duration "
                "with the previous week. Mention the sport mix. Use only supplied numbers. "
                "Records may be incomplete. Never infer fitness, recovery or causes. "
                "No medical or training advice."
            ),
            "report": asdict(report),
        },
        separators=(",", ":"),
    )


def weekly_insights(report: WeeklyReport, provider: InferenceProvider) -> str:
    return provider.generate(weekly_prompt(report))


QUESTIONS = {
    "week": (
        "Connect the selected workout to the other sports recorded that week. "
        "Without specifying times or quantities, give one concrete way "
        "to make room for recovery after this mix."
    ),
    "workout": (
        "Focus on the selected workout. Suggest one specific thing to record "
        "about how it felt and explain how that could guide the next similar "
        "session."
    ),
    "meal": (
        "Give one quick plant-based meal after the selected workout. Name the "
        "carbohydrate and protein ingredients and a simple preparation step. No "
        "quantities. Use only beans, rice, tofu, vegetables, herbs or lentils."
    ),
    "plan": (
        "Explain why using familiar weekdays could make planning easier for this sport mix. "
        "Do not list dates, count days, describe timing or predict recovery."
    ),
}


class RecapFormatter:
    """Format the reviewed numbers on the host before sending them to the model."""

    def __init__(
        self,
        provider: InferenceProvider,
        partial: bool,
        question: str = "week",
        context: str = "",
    ):
        self.provider = provider
        self.partial = partial
        self.question = question
        self.context = context

    def generate(self, prompt: str) -> str:
        answer = self.provider.generate(self._format(json.loads(prompt)["report"]))
        # Catch observed off-topic completions. This is not medical validation.
        blocked = ("powder", "supplement", "creatine", "dosage", "you ate", "you felt")
        if self.question == "plan":
            blocked += ("combine", "consolidat", "merge", "double", "longer session")
            if re.search(
                r"\d|\b(first|second|third|fourth|fifth|sixth|seventh|"
                r"(mon|tues|wednes|thurs|fri|satur|sun)day)s?\b",
                answer,
                re.I,
            ):
                return "Timing omitted. Use the calendar above for your workout days."
        if isinstance(answer, str) and any(term in answer.lower() for term in blocked):
            return "Suggestion withheld because it went outside the request. Try another model."
        return answer

    def _format(self, report: dict) -> str:

        if self.question != "week":
            opening = {
                "workout": "Ask a reflection question starting with 'How did'. "
                "No personal observations are available. Never invent an answer.",
                "meal": "Start with 'Try'. Write a recipe suggestion in imperative form. "
                "No food intake was recorded.",
                "plan": "Start with 'Your draft'. The draft is for the future.",
            }
            return (
                f"{self.context}\n{QUESTIONS[self.question]} "
                "Two brief sentences. No medical advice, supplements or invented facts. "
                f"{opening[self.question]}"
            )

        def describe(period: str) -> str:
            totals = report[period]
            hours, minutes = divmod(int(totals["duration_seconds"] / 60 + 0.5), 60)
            return (
                f"{totals['sessions']} sessions, {totals['active_days']} active days, "
                f"{hours}h {minutes}m"
            )

        instruction = (
            "This is a partial week. Avoid conclusions about trends."
            if self.partial
            else "Missing imports are possible."
        )
        sports = ", ".join(key.replace("_", " ") for key in report["by_sport"])
        return (
            f"{QUESTIONS[self.question]} "
            "Address the reader as you. Two short plain sentences, no headings or totals. "
            "Use only the facts below. Never assume effort, symptoms, fitness or readiness. "
            "No supplements, medical advice, doses or hard exercise prescriptions. "
            f"{instruction}\n{self.context}\n"
            f"Logged sports: {sports}. Background only: {describe('current')}."
        )
