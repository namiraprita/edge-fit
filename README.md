EdgeFit
========

**“I have a track session tomorrow. Should I run easy or rest today?”**

![Ask EdgeFit checks today's workout before a track session, suggests dinner and shows the planner and local model comparison](edgefit-walkthrough.gif)

I built EdgeFit to answer questions like this using my Garmin workouts. I’m experimenting with NVIDIA OpenShell and small language models (SLMs) at the edge. Once I’ve synced my workouts and set up the models, I can ask questions fully offline.

My M2 MacBook Air has 8 GB of unified memory. I run one model at a time with a 2,048-token context. Next, I want to see what my old iPhone can handle, starting with data collection or local inference.

All three demos use fictional workouts. I shortened the model wait in the first walkthrough.

<details>
<summary><strong>Trends · Am I getting faster?</strong> (16 seconds)</summary>

My average pace went from 6:14 to 5:43 min/km in the demo. Compare the two four-week windows, then check heart-rate zones and weekly training load.

![Switching to kilometers, comparing four-week running pace and reviewing twelve weeks of training load](edgefit-trends.gif)

</details>

<details>
<summary><strong>Activities · How did I split my time between running and strength?</strong> (13 seconds)</summary>

Filter the last four weeks by sport to see the dates and durations of six runs and four strength sessions.

![Filtering the activity log by date, then switching between running and strength](edgefit-activities.gif)

</details>

Infrastructure
--------------

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/infrastructure.png">
  <img src="docs/infrastructure.svg" alt="Garmin syncs workouts into SQLite. Python can answer directly using training rules. For generated answers, OpenShell checks weekly totals before Ollama runs either Nemotron 3 Nano 4B or Gemma 3 4B locally, one at a time.">
</picture>

Where to start
--------------

| I want to… | Guide |
| --- | --- |
| Try EdgeFit with synthetic workouts | [Run the demo](docs/usage.md#run-the-demo) |
| Import workouts and keep profiles separate | [Profiles and imports](docs/usage.md#personal-workouts) |
| Configure Ollama and OpenShell | [Local AI setup](docs/local-ai.md) |
| Compare models on my machine | [Evaluation](docs/local-ai.md#compare-models) · [M2 results](docs/m2-benchmark.md) |
| Understand the codebase | [Application](docs/adr/0001-modular-monolith.md) · [Inference](docs/adr/0002-local-inference.md) · [Workout data](docs/adr/0003-workout-storage.md) |
| Run tests or contribute | [Development](docs/usage.md#development) |
