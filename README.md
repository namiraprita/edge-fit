EdgeFit
========

**“I have a track session tomorrow. Should I run easy or rest today?”**

![Ask EdgeFit checks today's workout before a track session, suggests dinner and shows the planner and local model comparison](edgefit-walkthrough.gif)

I built EdgeFit to answer questions like this using my Garmin workouts. I’m experimenting with NVIDIA OpenShell and small language models (SLMs) at the edge. Once I’ve synced my workouts and set up the models, I can ask questions fully offline.

Can I get useful training advice on an M2 MacBook Air with 8 GB of unified memory? That’s my first experiment. Next, I want to see what my old iPhone can handle.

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

AI infrastructure
-----------------

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/infrastructure.png">
  <img src="docs/infrastructure.svg" alt="On an 8 GB M2 MacBook Air, Python reads Garmin workouts from SQLite. Training rules can answer directly. For generated answers, OpenShell checks weekly totals before Ollama uses Metal to run Nemotron 3 Nano 4B (NVFP4) or Gemma 3 4B (Q4_K_M). The iPhone is a planned experiment.">
</picture>

To fit within 8 GB, I run one quantized model at a time, limit the context to 2,048 tokens and cap each answer at 256 tokens. Ollama unloads the model after each reply, so the next question pays the loading cost again.

In my [first M2 benchmark](docs/m2-benchmark.md), Nemotron 3 Nano 4B (NVFP4) generated a median of 23.60 tokens/s and Gemma 3 4B (Q4_K_M) reached 27.86 tokens/s. I ran each model three times on the same synthetic weekly recap.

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
