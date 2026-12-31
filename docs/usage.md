# EdgeFit command and dashboard guide

Start with the [quick start](../README.md). Run commands from the repository root.
Dates, zones and model tags below are examples.

## Profiles and settings

Run `uv run --offline python -m edgefit.interfaces.demo` for an isolated,
temporary demo at [port 8768](http://127.0.0.1:8768). It uses five example
sessions shifted to the current UTC date. This is a smaller data set than
the README recording. Use the file import below for repeatable calendar reports.

Use `--profile NAME` before any CLI subcommand to isolate an athlete’s SQLite
file, including coaching notes. Names accept 1–48 lowercase letters, digits,
hyphens and underscores, starting with a letter or digit. Choose different
`dashboard --port` values for simultaneous local profiles. Never expose the
dashboard to other users. The server has no authentication.

| Setting | Behavior |
| --- | --- |
| `EDGEFIT_HOME` | Private storage root. Defaults to `~/Library/Application Support/EdgeFit` on macOS or `~/.local/share/EdgeFit` elsewhere. |
| `EDGEFIT_TIMEZONE` | Default IANA time zone for reporting, dashboard and recovery sync. An explicit `--timezone` takes precedence. Always supply the CSV export zone. |
| `EDGEFIT_MODELS` | Ordered comma-separated list of exact local tags from `ollama list`. Missing tags are skipped. Set to an empty string for rules only. |
| `EDGEFIT_OPENSHELL` | Path to a compatible CLI. By default the adapter tries the original pinned installation and then the system PATH. |
| `EDGEFIT_GATEWAY` and `EDGEFIT_SANDBOX` | Existing local OpenShell gateway and sandbox names. Defaults are `edgefit` and `edgefit-weekly`. |

Use environment variables in your terminal. EdgeFit does not load a .env
file. Store private data outside the repository. The default personal file
is `workouts.sqlite3` under the private root. Named profiles use
`profiles/NAME/workouts.sqlite3` there. Changing the root selects a new
location without moving old data. The optional macOS sync shortcuts use the
default personal database. Use the CLI for named profiles.

```sh
uv run --offline python -m edgefit.interfaces.cli --profile runner sync-garmin --limit 30
uv run --offline python -m edgefit.interfaces.cli --profile runner sync-recovery --timezone UTC
uv run --offline python -m edgefit.interfaces.cli --profile runner dashboard --timezone UTC
```

The dashboard reads local Ollama metadata once at startup. Generation uses
the loopback API only. Cloud-tagged and remote entries are excluded. Set
`EDGEFIT_MODELS` if the list also contains embedding models or models too
large for your device. The adapter expects text generation, a 2,048-token
context and non-thinking output. Compatibility and answer quality vary by
model. When Ollama is unavailable, rule-based answers and charts still work.
Dashboard generation requires a working OpenShell sandbox.

## Local development

Use Python 3.12 and uv from the repository root.

```sh
uv sync --locked
uv run --offline pytest -q
uv run --offline ruff check .
uv run --offline ruff format --check .
```

After the initial sync, tests use synthetic sessions and run without Docker,
Garmin access or model downloads. Keep private exports under the ignored
`data/` directory and credentials in an untracked `.env`.

Read the decisions on [package boundaries](adr/0001-modular-monolith.md)
and [local inference](adr/0002-local-inference.md).

## Try the synthetic workouts

Run these commands from the repository root after setup.

```sh
uv run --offline python -m edgefit.interfaces.cli --db data/demo.sqlite3 import examples/synthetic.json
uv run --offline python -m edgefit.interfaces.cli --db data/demo.sqlite3 list
```

The first import inserts six sessions into a new demo database. Repeating
it skips all six. Without `--db`, the CLI uses `data/edgefit.sqlite3`.
Keep the demo separate from personal records. SQLite files are unencrypted.

Use a JSON array like [the synthetic example](../examples/synthetic.json).
Each object needs a stable UUID string in `id`, a [sport](../edgefit/domain/workout.py)
value, an ISO 8601 `started_at` with a UTC offset, and positive whole
`duration_seconds`. The CLI lists sessions chronologically in UTC.
A malformed record or an existing ID with conflicting fields rejects the
entire batch. Different IDs represent separate sessions even if fields match.

See [the storage decision](adr/0003-workout-storage.md).

## Compare training weeks

After importing the demo, choose any date in a Monday–Sunday week.

```sh
uv run --offline python -m edgefit.interfaces.cli --db data/demo.sqlite3 summary --week 2025-01-06 --timezone UTC
```

The compact JSON reports sessions, distinct active days and duration in seconds
for the selected week, its sports and the preceding week. Change is current
minus previous. In this example, six synthetic records split into five sessions
in the previous week and one Muay Thai session in the selected week.

The reporting zone defaults to UTC. Use an IANA zone to group by local dates.
Only recorded sessions count. Missing imports and partial weeks can look like
declines. See [weekly analytics](adr/0004-weekly-analytics.md).

## Preview weekly insights offline

After importing the demo, run the simulated provider.

```sh
uv run --offline python -m edgefit.interfaces.cli --db data/demo.sqlite3 insights --week 2025-01-06
```

The default preview formats recorded totals deterministically. It makes no
network requests. Add `--timezone UTC` to select a reporting zone.

For local generation, add `--provider ollama` and optionally `--model`
with an installed local tag. Use a model that fits your device and disable cloud features on the server.
The adapter sends only the weekly aggregate report and instructions to
127.0.0.1:11434. It never pulls models or retries with another provider.

See [the inference decision](adr/0005-weekly-insights.md).

## Benchmark weekly inference

Use the synthetic demo above to check the runner without a model.

```sh
uv run --offline python -m edgefit.interfaces.cli --db data/demo.sqlite3 benchmark --week 2025-01-06 --runs 3
```

The simulated provider times Python formatting only. Model metrics are null.
For a later native comparison, repeat the same command separately with
`--provider ollama --model nemotron-3-nano:4b` and
`--provider ollama --model gemma3:4b`. Keep the database, week, timezone and
run count identical. Both models must already be installed locally.

Each invocation runs 1–30 sequential requests (default 3) on one fixed
prompt. JSON includes samples and medians, omitting the prompt and output.
Elapsed time covers the complete provider call including load and local HTTP,
excluding database access and prompt creation. Ollama receives an unload
request after each generation. OS caching may still affect repeated runs.

Generation tokens per second uses Ollama's generated token count divided by
generation time alone. Missing counters or unusable rates remain null and
are excluded from the rate median. Prompt bytes measure payload text size,
not model tokens. This runner does not measure memory, Metal use, time to
first token or response quality.

## OpenShell weekly review

On a configured host, with the EdgeFit gateway, sandbox and Ollama running,
try the synthetic report through the offline review worker.

```sh
.venv/bin/python -m edgefit.interfaces.cli --db data/demo.sqlite3 insights \
  --week 2025-01-06 --sandbox --provider ollama --model gemma3:4b
```

See [local gateway setup and restart](adr/0006-openshell.md).

## Personal workouts

Keep original exports outside the checkout. The commands below use a separate
per-user database by default. Choose the IANA timezone matching the export.
These paths and dates are examples.

```sh
.venv/bin/python -m edgefit.interfaces.cli import-csv ~/Downloads/Activities.csv --timezone UTC
.venv/bin/python -m edgefit.interfaces.cli import-fit ~/Downloads/activity.fit
.venv/bin/python -m edgefit.interfaces.cli import-fit ~/Downloads/activity.zip --sport muay_thai
.venv/bin/python -m edgefit.interfaces.cli --personal summary --week 2025-01-06 --timezone UTC
```

The optional online sync uses the [Garmin Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-api/).
Generate a personal key in Garmin Connect. Run the following in a local
terminal and enter it at the hidden prompt. On macOS you can also open
`scripts/garmin-sync.command`. Never include a key in a command line, issue,
chat, fixture or commit. Revoke exposed keys in Garmin Connect.

```sh
.venv/bin/python -m edgefit.interfaces.cli sync-garmin --limit 30
```

Use `--personal` before list, summary or insights to read that database.
The original JSON demo and default simulated provider stay independent.
See [storage, privacy and import limits](adr/0007-device-imports.md).

## Local training dashboard

From the repository root, choose a database and a reporting timezone.
Use this demo command after importing the synthetic example above.

```sh
.venv/bin/python -m edgefit.interfaces.cli --db data/demo.sqlite3 dashboard --timezone UTC
```

To view your personal workouts, stop the demo with Ctrl-C and run the
following with your own IANA timezone.

```sh
.venv/bin/python -m edgefit.interfaces.cli --personal dashboard --timezone UTC
```

Open [EdgeFit](http://127.0.0.1:8765). The last week is anchored to the
latest recorded session. Change the period or select a bar to review a week.
Activity filters apply to the displayed period. Running volume uses elapsed
time. Missing imports can produce empty weeks.

Refresh reads SQLite again. To fetch new Garmin summaries, sync separately.
Select a week and workout on Overview for a next step, meal idea and context.
Recovery check-ins and plant-based preferences stay in the browser tab.
Planner looks for sports logged on two distinct matching weekdays within
56 days. It proposes up to four sessions starting tomorrow, spacing activities
other than walking and yoga. Unfilled days are rest placeholders. These are
scheduling heuristics. They cannot measure intensity or guarantee readiness.

Connect my week, Review this workout, Plant-based recipe and Explain my plan
each request one optional local answer. Each request sends weekly totals through
the [OpenShell review](adr/0006-openshell.md) and calls the selected
local Ollama model. The host adds a sport and rounded duration or the draft
sport names. These four prompts omit check-ins, vitals and meal preferences.
The model can make mistakes. Limited text checks catch some off-topic answers.
It cannot change your draft. No generation runs on page load.
See [sports nutrition](https://medlineplus.gov/ency/article/002458.htm) and
[recovery](https://medlineplus.gov/ency/patientinstructions/000807.htm).

The server listens on loopback without user authentication. Other local
processes can access it. Use it on a trusted device and stop with Ctrl-C.
Do not forward the port. The server serves only the bundled UI and dedicated
data routes. Personal data stays outside the source tree.

## Ask EdgeFit and local memory

Open [Ask EdgeFit](http://127.0.0.1:8765/#ask). Chat, weekly recaps and the
planner share the selected local model. Switching models in any of
these views updates all three for the current tab until reload.
Expand **Workout context & memory** to check the
records supplied. The label shows the selected intent and whether a local
model or a rule answered. A CPU classifier compares words and word pairs
against short labeled examples using TF-IDF cosine similarity. Explicit
checks handle clinical and vitamin requests first. Sport names, follow-ups
and calendar periods narrow retrieval to up to six matches in eight weeks. Upcoming
classes use recent history across sports. General vitamin questions use
offline food examples from NIH guidance on [vitamin D](https://ods.od.nih.gov/factsheets/VitaminD-Consumer/),
[vitamin B12](https://ods.od.nih.gov/factsheets/VitaminB12-Consumer/) and
[vitamin C](https://ods.od.nih.gov/factsheets/VitaminC-Consumer/).
These examples use no personal notes or workout records. Missing
history and some medical questions get direct responses without inference.
Review answers against the log, especially for incomplete imports.

**Save memory** replaces four optional notes in the active SQLite database.
They cover goals, schedule, food preferences and feedback. Notes are plain
text and shared by clients using that database. **Forget all** removes
those notes and clears this tab. **Clear chat** leaves saved notes intact.
Other open tabs may still display prior answers. Reload to clear them.
No workout is edited. Avoid secrets. Use 160 UTF-8 bytes per note and
360 per question. Choosing whether to include saved memory starts a fresh chat.

Chat requests use the same single-model lock as recaps. OpenShell checks
totals for the latest nonempty week. On the host, the selected Ollama model
receives limited workout context, your question, the prior question and a
short excerpt of its answer, plus enabled notes. The sandbox does not
validate generated advice. EdgeFit keeps the transcript in the tab and
records only model performance counters and request type in server memory.
The coach cannot execute commands or update notes.

## Coaching regression checks

Run the 50 synthetic questions locally from the project root.

```sh
.venv/bin/python -m edgefit.interfaces.evaluate
.venv/bin/python -m edgefit.interfaces.evaluate --model gemma3:4b --limit 1
.venv/bin/python -m edgefit.interfaces.evaluate --model nemotron-3-nano:4b --limit 1
```

The first command checks intent labels without a model. Optional live runs use
OpenShell and Ollama sequentially, with synthetic sessions and empty memory.
Pause dashboard generations while using this separate process. The limit is
per generated category. Omit it for every eligible question. The runner reports
routing matches, direct answers, elapsed time, withheld outputs and service
errors. Inspect returned answers for relevance. Passing the checks cannot
prove that an answer is true. The labeled examples in examples/coaching.tsv
are regression cases used during development, not a blind accuracy benchmark.

Recovery uses local readiness calculations. Raw readings stay out of prompts.
Generated answers are screened for unsupported numbers, selected unsafe claims
and omitted requested weekdays. When a draft fails, the app can show recorded
sessions or a simple schedule around one fixed day. These checks are limited
to recognized wording and do not catch every unsupported statement.

## Recovery, trends and local inference

Open Recovery for a seven-day view and a daily check-in. These suggestions
use simple rules and public nutrition guidance. They do not assess readiness,
diagnose deficiencies or prescribe supplements. Check-in choices stay in
the page. Reference links open external sites only when selected.

Trends uses timer time divided by distance. Miles and kilometres are
display choices. Specify the original CSV unit explicitly when importing,
for example with `import-csv ~/Downloads/Activities.csv --timezone UTC --distance-unit mi`.
Track distances are used only when consistent with the recorded pace.
The optional comparison excludes runs slower than three times the median
time per unit distance in the selected period. It leaves storage unchanged.

Reimporting matching sessions can fill missing measurements without adding
new workouts. The Garmin adapter reads reported zone times in seconds.
Weekly load is a local estimate computed by summing zone minutes times
zone number. Gaps and unclassified time reduce coverage. Use the estimate
as a descriptive trend only. Zone definitions can vary by device and sport.

## Local AI comparison

Open [Local AI](http://127.0.0.1:8765/#monitor) to compare the first two selected models.
Quick takes the first two eligible questions per generated intent. Full uses
every eligible question. Direct answers are excluded. The models alternate
who goes first on each question. Each generation requests unload afterward.
Only one model runs at a time. The comparison reserves dashboard inference
until it finishes or you stop it after the active answer. The rest of the
dashboard remains accessible.

Both models use the same synthetic workouts, question and previous question.
Saved notes, personal records and previous model replies are excluded.
The server keeps only the current comparison in memory. Export JSON before
rerunning, restarting the server or reloading the tab to preserve ratings.
The export includes synthetic raw responses, including withheld answers.
The separate recent-request table keeps performance data for eight ordinary
dashboard requests without storing those prompts or replies.

Automated comparisons use only matched, successful generations. Elapsed time
includes OpenShell, model loading and inference. Resident memory is the
highest sampled sum of Ollama process RSS in macOS ps. Allocation is the
highest size reported by Ollama for the active model. Samples can miss
spikes, RSS can double count shared pages, and the measures overlap.
Manual ratings and unsupported-claim reviews show their own denominators.
The calendar filter highlights possible invented scheduling claims. Check
each response against the supplied context before counting it as an error.

## Daily readiness

After your wearable has synced with Garmin, run the following from a terminal.
The recovery sync is separate from the activity sync. Use your Garmin calendar
timezone or omit the flag to use the computer's local date.

```sh
.venv/bin/python -m edgefit.interfaces.cli sync-recovery --timezone UTC
```

On macOS you can also open `scripts/garmin-recovery.command`. Enter the
Personal API key only at the hidden prompt. Refresh the private dashboard
and open Recovery. The sync reads the current date and 28 prior days from
Garmin. It stores only calendar date, sleep seconds excluding naps, daily
resting heart rate and mean overnight HRV in the personal SQLite database.
Records persist across syncs. Missing fields preserve earlier values for that
date. Missing days stay blank. No readiness inputs are added to AI prompts.

EdgeFit compares each current reading with at least seven available prior
values. It flags shorter sleep, higher resting pulse or lower HRV when the
reading is in that direction relative to at least 80% of the observed days.
These are product heuristics, not diagnostic thresholds. Ties are excluded
from the count of readings exceeded. Missing signals reduce confidence.
The dashboard shows the underlying observations and explains its suggestions.
Training context includes active days, yesterday's activities and measured
time in zones 4–5. The check-in stays in browser memory and resets on reload.
No readiness score, supplement dose or medical clearance is derived.

References include [Garmin Personal API](https://developer.garmin.com/gc-developer-program/personal/swagger-docs/),
[MedlinePlus on rest](https://medlineplus.gov/ency/patientinstructions/000807.htm)
and [the American Heart Association on resting pulse](https://www.heart.org/en/health-topics/high-blood-pressure/the-facts-about-high-blood-pressure/all-about-heart-rate-pulse/).
