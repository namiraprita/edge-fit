EdgeFit setup
=============

Run the demo
------------

Install Python 3.12 and [uv](https://docs.astral.sh/uv/). From the repository root, run

```sh
uv sync --locked
uv run --offline python -m edgefit.interfaces.demo
```

Open [EdgeFit on port 8768](http://127.0.0.1:8768). If the port is busy, add `--port 8769` and open [port 8769](http://127.0.0.1:8769). Ctrl-C stops the server and removes the temporary database.

The first sync may download dependencies. The demo shifts five synthetic sessions to the current UTC date. It is smaller than the [recorded walkthrough](../README.md). Charts, training rules and tests work offline without Garmin or a model. Follow [local AI setup](local-ai.md) for generated answers.

Try these views
---------------

- **Overview** groups sessions by week. Select a bar to review a workout. The chart ends at the latest logged session.
- **Ask EdgeFit** answers “I have Barry’s tomorrow. Should I rest today?” using the sample log. Expand the context to see the evidence.
- **Planner** proposes up to four sessions starting tomorrow. It looks for a sport repeated on the same weekday at least twice in 56 days. Sparse logs may show no plan.
- **Recovery** combines a tab-only check-in with available readings. The rules cannot diagnose illness, determine supplement doses or clear someone to train.
- **Trends** uses timer time and distance for pace. The optional filter hides runs slower than three times the median pace without changing stored records. Training load sums zone minutes weighted by zone number. Missing zones reduce coverage.

Personal workouts
-----------------

Use `--profile NAME` before each command. Each name has a separate SQLite file for workouts, readings and coaching notes. Use 1 to 48 lowercase letters, digits, underscores or hyphens, starting with a letter or digit. Existing users can continue using `--personal`.

Choose the import command that matches your file. Replace the sample paths, UTC and kilometres with your export’s actual settings.

```sh
uv run --offline python -m edgefit.interfaces.cli --profile runner import-csv ~/Downloads/Activities.csv --timezone UTC --distance-unit km
uv run --offline python -m edgefit.interfaces.cli --profile runner import-fit ~/Downloads/activity.fit
uv run --offline python -m edgefit.interfaces.cli --profile runner import-fit ~/Downloads/activity.zip --sport muay_thai
```

English Garmin CSV files need one explicit IANA time zone. Split files spanning different zones. Ambiguous or nonexistent local times are rejected. FIT and ZIP imports accept up to 64 MiB of uncompressed FIT data. Use a sport override for a single ambiguous session.

Start the [personal dashboard](http://127.0.0.1:8765) with the same profile.

```sh
uv run --offline python -m edgefit.interfaces.cli --profile runner dashboard --timezone UTC
```

**Privacy.** SQLite is unencrypted. Profiles separate records but provide no authentication. Use a trusted computer, keep exports and credentials outside Git and never forward the loopback port. Choose separate ports for concurrent profiles.

| Setting | Default |
| --- | --- |
| `EDGEFIT_HOME` | `~/Library/Application Support/EdgeFit` on macOS, `~/.local/share/EdgeFit` elsewhere |
| `EDGEFIT_TIMEZONE` | UTC for reports and dashboards, system local time for recovery sync. The command’s `--timezone` takes precedence. |

Set variables in the terminal. EdgeFit does not load a .env file. Named profiles live under `profiles/NAME/workouts.sqlite3` in the private root. The original personal file is `workouts.sqlite3`. Changing the root selects a location without moving existing files.

Optional Garmin sync
--------------------

Generate a [Garmin Personal API key](https://developer.garmin.com/gc-developer-program/personal/personal-api/). Enter it only at the hidden terminal prompt. Revoke exposed keys. These commands contact Garmin and require network access.

```sh
uv run --offline python -m edgefit.interfaces.cli --profile runner sync-garmin --limit 30
uv run --offline python -m edgefit.interfaces.cli --profile runner sync-recovery --timezone UTC
```

Activity sync fetches the latest 1 to 99 summaries. It does not backfill the entire log or propagate deletions. Recovery sync reads today and the prior 28 days. Missing fields preserve previous values. Refresh the dashboard after syncing. The macOS shortcuts in `scripts/` use the default personal database.

The recovery rules compare sleep duration, resting pulse and overnight HRV with at least seven prior readings. An unusual reading is one beyond at least 80% of prior observations in the relevant direction. Missing readings reduce confidence. The daily check-in resets on reload.

Repeatable CLI example
----------------------

Use a fixed demo file for reports and [benchmarks](m2-benchmark.md). JSON requires a stable UUID, a [supported sport](../edgefit/domain/workout.py), an offset-aware start and positive whole seconds. See the [sample file](../examples/synthetic.json).

```sh
uv run --offline python -m edgefit.interfaces.cli --db data/demo.sqlite3 import examples/synthetic.json
uv run --offline python -m edgefit.interfaces.cli --db data/demo.sqlite3 list
uv run --offline python -m edgefit.interfaces.cli --db data/demo.sqlite3 summary --week 2025-01-06
uv run --offline python -m edgefit.interfaces.cli --db data/demo.sqlite3 insights --week 2025-01-06
```

The first import adds six sessions. Repeating it skips all six. The report compares one Muay Thai session with five sessions in the prior week. Insights use a deterministic simulator unless you select Ollama.

Development
-----------

```sh
uv run --offline pytest -q
uv run --offline ruff check .
uv run --offline ruff format --check .
uv run --offline python -m edgefit.interfaces.evaluate
```

Use Conventional Commits in the form `type(scope): short imperative summary`. For example, `docs(readme): lead with the dashboard walkthrough` or `fix(coach): distinguish planned classes from logged sessions`.

Edit [the infrastructure diagram](infrastructure.svg) directly and export [a static copy](infrastructure.png) for readers who prefer reduced motion.

The SVG embeds logos from [Garmin](https://www.garmin.com/en-US/), [SQLite](https://sqlite.org/images/sqlite370_banner.gif), [Python](https://www.python.org/community/logos/), [OpenShell](https://github.com/ai-openshell/openshell/tree/main/docs/brand/assets), [Ollama](https://github.com/ollama/ollama), [NVIDIA](https://www.nvidia.com/en-us/ai-data-science/foundation-models/nemotron/) and [Gemma](https://ai.google.dev/gemma). The OpenShell and NVIDIA marks appear in monochrome.

[Architecture decisions](adr/) · [Local AI](local-ai.md) · [Back to EdgeFit](../README.md)
