# EdgeFit

**“I have Barry’s tomorrow. Should I train or rest today?”**

My running log can show a quiet week even when I’ve been to Barry’s, lifted weights and trained Muay Thai. I built EdgeFit because I wanted to see those sessions alongside my runs, yoga and boxing before deciding what to do next.

I also wanted to learn AI infrastructure by building something I’d use. On my M2 MacBook Air with 8 GB of unified memory, I run one model at a time. That constraint got me thinking about when a question actually needs a model.

In this walkthrough, a rule checks today’s training log and suggests rest. A local model handles the follow-up about dinner using saved food preferences. You can open the context behind either answer.

![Silent EdgeFit walkthrough showing a rest decision before Barry’s, a plant-based dinner suggestion, training plans, recovery and local model comparisons](docs/edgefit-walkthrough.gif)

*The athlete and workouts are fictional. The model response and benchmark came from local runs. I shortened the wait for the response.*

## Run it locally

With Python 3.12 and [uv](https://docs.astral.sh/uv/) installed, run these commands from the repository root.

```sh
uv sync --locked
uv run --offline python -m edgefit.interfaces.demo
```

Open [the demo dashboard](http://127.0.0.1:8768). Start in **Overview**, then try the question above in **Ask EdgeFit**. The demo creates a temporary database with recent sample workouts and removes it when you stop the server with Ctrl-C. If the port is taken, add `--port 8769` and open [the alternate address](http://127.0.0.1:8769).

The first sync may download dependencies. The demo, charts, recovery rules and tests work offline without a wearable, an account or a model. The GIF includes optional AI features and a completed benchmark.

## Bring your own training log

Choose a profile name and the time zone of your export. This example uses a Garmin CSV with distances in kilometres. Change the unit to match your file.

```sh
uv run --offline python -m edgefit.interfaces.cli --profile runner import-csv ~/Downloads/Activities.csv --timezone UTC --distance-unit km
uv run --offline python -m edgefit.interfaces.cli --profile runner dashboard --timezone UTC
```

Open [your dashboard](http://127.0.0.1:8765). Each named profile gets its own SQLite file for workouts, recovery readings and coaching notes. Use the same profile on each command. Existing users can keep using `--personal`. The [full guide](docs/usage.md) also covers JSON, FIT, optional Garmin sync and weekly reports.

Keep exports and keys outside Git. SQLite files are unencrypted. Profiles separate records on a trusted computer and provide no access control. The dashboard listens on loopback. Keep it off public networks.

## Choose a local model

EdgeFit uses Ollama for local generation. Install a text model that fits your machine and run Ollama locally with cloud features disabled. Dashboard generation also requires the [OpenShell gateway and review sandbox](docs/adr/0006-openshell.md). The sandbox checks weekly totals. The host retrieves context and calls the model.

At startup, the dashboard reads installed tags from local Ollama, smallest first by model file size. To restrict and order the choices, set `EDGEFIT_MODELS` to a comma-separated list of installed tags. The first available tag is the default. **Local AI** compares the first two. A single model is enough for chat.

```sh
ollama list
# Example only. Replace these tags with models installed on your machine.
EDGEFIT_MODELS="nemotron-3-nano:4b,gemma3:4b" uv run --offline python -m edgefit.interfaces.demo
```

EdgeFit never pulls a model. Restart the dashboard after changing the model list. See [configuration and examples](docs/usage.md) for the CLI and sandbox settings.

## What I measure

I use the same synthetic questions to compare latency, memory, speed and answers that EdgeFit withholds. One failure taught me why this matters. A model described a workout as already scheduled even though the test athlete had no calendar. The dashboard lets you review the original answer against its evidence.

```sh
uv run --offline python -m edgefit.interfaces.evaluate
uv run --offline pytest -q
```

The first command checks routing on [50 regression questions](examples/coaching.tsv). It doesn’t measure whether a generated answer is correct. The [benchmark notes](docs/m2-benchmark.md) describe my original hardware experiments.

For a code walkthrough, follow the [workout model](edgefit/domain/workout.py), [intent classifier](edgefit/application/intent.py), [coaching logic](edgefit/application/coach.py) and [local inference adapter](edgefit/infrastructure/inference.py). The [architecture decisions](docs/adr/) explain the trade-offs.
