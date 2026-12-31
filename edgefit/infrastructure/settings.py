"""Local configuration shared by the CLI and dashboard."""

import json
import os
import re
import sys
from http.client import HTTPConnection, HTTPException
from pathlib import Path

from edgefit.application.inference import InferenceError


def private_database(profile: str | None = None) -> Path:
    """Keep the original personal database path stable."""
    home = (
        Path.home() / "Library/Application Support"
        if sys.platform == "darwin"
        else Path.home() / ".local/share"
    )
    folder = Path(os.environ.get("EDGEFIT_HOME", home / "EdgeFit")).expanduser()
    if profile is not None:
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,47}", profile):
            raise ValueError(
                "Use 1–48 lowercase letters, digits, underscores or hyphens for a profile"
            )
        folder = folder / "profiles" / profile
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    return folder / "workouts.sqlite3"


def valid_tag(name: object) -> bool:
    return (
        isinstance(name, str)
        and len(name) <= 200
        and bool(re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_./-]*(?::[a-zA-Z0-9_.-]+)?", name))
        and ".." not in name
        and not name.lower().endswith((":cloud", "-cloud"))
    )


def installed_models() -> tuple[str, ...]:
    """Read local metadata only. Never pull a model or follow a redirect."""
    configured = os.getenv("EDGEFIT_MODELS")
    if configured is not None and not configured.strip():
        return ()
    client = HTTPConnection("127.0.0.1", 11434, timeout=2)
    try:
        client.request("GET", "/api/tags")
        response = client.getresponse()
        if response.status != 200:
            return ()
        rows = json.loads(response.read())["models"]
        if not isinstance(rows, list):
            return ()
    except (ValueError, TypeError, KeyError, HTTPException, OSError):
        return ()
    finally:
        client.close()
    sizes = {}
    for row in rows:
        if not isinstance(row, dict) or row.get("remote_host") or row.get("remote_model"):
            continue
        name = row.get("name")
        if valid_tag(name):
            size = row.get("size")
            sizes[name] = size if type(size) is int and size > 0 else float("inf")
    if configured is not None:
        tags = dict.fromkeys(tag.strip() for tag in configured.split(","))
        return tuple(tag for tag in tags if tag in sizes)
    return tuple(sorted(sizes, key=lambda tag: (sizes[tag], tag)))


def select_model(requested: str | None) -> str:
    models = installed_models()
    if not models:
        raise InferenceError("Local Ollama unavailable or no permitted models installed.")
    if requested is not None and requested not in models:
        raise InferenceError("Choose an installed local model from the configured list.")
    return requested or models[0]
