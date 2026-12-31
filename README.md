EdgeFit
========

**“I have Barry’s tomorrow. Should I train or rest today?”**

![Silent EdgeFit demo showing a rest decision, a dinner suggestion, the training planner and a local model comparison](edgefit-walkthrough.gif)

I built EdgeFit to see my runs, strength sessions and classes together. In this 38-second demo, the training log helps me decide when to rest. A local model suggests dinner using saved food preferences. The profile and workouts are fictional, and the model wait is shortened.

Infrastructure
--------------

![Ask EdgeFit uses a local SQLite profile. Python routes questions to training rules or checks weekly totals through OpenShell before asking Ollama to generate an answer.](docs/infrastructure.svg)

[View the D2 source](docs/infrastructure.d2)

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
