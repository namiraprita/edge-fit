"""Host-side broker for one offline weekly review."""

import os
import shutil
import subprocess
from pathlib import Path

from edgefit.application.inference import InferenceError, InferenceProvider

CLI = Path.home() / ".local/share/edgefit/openshell-0.1.12/openshell"
WORKER = Path(__file__).with_name("weekly_worker.py")


class OpenShellReview:
    def __init__(self, provider: InferenceProvider):
        self.provider = provider

    def generate(self, prompt: str) -> str:
        # Keep inherited endpoint overrides and provider credentials out of the CLI.
        env = {key: os.environ[key] for key in ("HOME", "PATH", "USER") if key in os.environ}
        try:
            result = subprocess.run(
                [
                    os.environ.get("EDGEFIT_OPENSHELL")
                    or str(CLI if CLI.is_file() else shutil.which("openshell") or "openshell"),
                    "sandbox",
                    "exec",
                    "--gateway",
                    os.environ.get("EDGEFIT_GATEWAY", "edgefit"),
                    "--no-tty",
                    "--timeout",
                    "15",
                    os.environ.get("EDGEFIT_SANDBOX", "edgefit-weekly"),
                    "--",
                    "/usr/local/bin/python3",
                    "-I",
                    "-c",
                    WORKER.read_text(encoding="utf-8"),
                ],
                input=prompt + "\n",
                text=True,
                capture_output=True,
                check=True,
                timeout=25,
                env=env,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise InferenceError(
                "OpenShell review failed. Check gateway, sandbox and report consistency."
            ) from exc
        # Only fixed actions cross back. Never execute guest text or accept a guest URL.
        action = result.stdout.strip()
        if action == "no_sessions":
            return "No sessions recorded for this week."
        if action != "generate_recap":
            raise InferenceError("Unexpected OpenShell review response")
        return self.provider.generate(prompt)
