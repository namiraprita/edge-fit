"""Run a short-lived, synthetic dashboard without opening a personal database."""

import argparse
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

from edgefit.infrastructure.sqlite import SQLiteWorkoutRepository
from edgefit.interfaces.dashboard.server import dashboard
from edgefit.interfaces.evaluate import NOW, sessions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8768)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="edgefit-demo-") as folder:
        repo = SQLiteWorkoutRepository(Path(folder) / "demo.sqlite3")
        shift = datetime.now(UTC) - NOW
        repo.insert_batch([replace(w, started_at=w.started_at + shift) for w in sessions()])
        try:
            with dashboard(
                repo, ZoneInfo("UTC"), args.port, profile="Synthetic demo"
            ) as server:
                print(f"EdgeFit demo at http://127.0.0.1:{server.server_port}", flush=True)
                server.serve_forever()
        except KeyboardInterrupt:
            pass
        except OSError as exc:
            parser.error(str(exc))


if __name__ == "__main__":
    main()
