EdgeFit
========

**“I have a track session tomorrow. Should I run easy or rest today?”**
I've experimented/built EdgeFit to answer questions like this using my [Garmin workouts](docs/usage.md#optional-garmin-sync). Pretty much experimenting with [NVIDIA OpenShell](https://docs.nvidia.com/openshell/latest/) and small language models (SLMs) at the edge using my considerably old devices: macbook & iphone (haven't sold it yet). 
Once the tool synced my workouts and set up the models, I can ask questions fully offline!
![Ask EdgeFit checks today's workout before a track session, suggests dinner and shows the planner and local model comparison](edgefit-walkthrough.gif)
Can I get useful training advice on an M2 MacBook Air with 8 GB of unified memory? That’s my first experiment. Next, I want to see what my old iPhone can handle.

All three demos use fictional workouts. I shortened the model wait in the first walkthrough:

<details>
<summary><strong>Trends · Am I getting faster?</strong> (16 seconds)</summary>

My average pace went from 6:14 to 5:43 min/km in the demo (prior to my stress fracture mayhem). Compare the two four-week windows, then check heart-rate zones and weekly training load.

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

To fit within 8 GB (I know I need to upgrade), I run one quantized model at a time, limit the [context](https://docs.ollama.com/context-length) to 2,048 tokens and cap each answer at 256 tokens. [Ollama](https://docs.ollama.com/api/generate) unloads the model after each reply, so the next question pays the loading cost again.

In my [first M2 benchmark](docs/m2-benchmark.md), [NVIDIA Nemotron 3 Nano 4B](https://huggingface.co/blog/nvidia/nemotron-3-nano-4b) (NVFP4) generated a median of 23.60 tokens/s and [Google Gemma 3 4B](https://ai.google.dev/gemma/docs/core/model_card_3) (Q4_K_M) reached 27.86 tokens/s. I ran each model three times on the same synthetic weekly recap.

<details>
<summary><strong>Official documentation for the stack</strong></summary>

| Component | References |
| --- | --- |
| Workout imports | [Garmin Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-api/) · [FIT SDK](https://developer.garmin.com/fit/overview/) |
| Local storage | [Python 3.12 sqlite3](https://docs.python.org/3.12/library/sqlite3.html) · [SQLite](https://sqlite.org/docs.html) |
| Sandbox | [NVIDIA OpenShell](https://docs.nvidia.com/openshell/latest/) · [OpenShell source](https://github.com/ai-openshell/openshell) |
| Inference | [Ollama API](https://docs.ollama.com/api/generate) · [Memory and model loading](https://docs.ollama.com/faq) · [Apple Metal](https://developer.apple.com/metal/) |
| Ollama model tags | [nemotron-3-nano:4b](https://ollama.com/library/nemotron-3-nano:4b) · [gemma3:4b](https://ollama.com/library/gemma3:4b) |
| Quantization | [NVIDIA NVFP4](https://docs.nvidia.com/deeplearning/transformer-engine/features/low_precision_training/nvfp4/nvfp4.html) · [llama.cpp quantization](https://github.com/ggml-org/llama.cpp/blob/master/tools/quantize/README.md) |
| Development | [uv](https://docs.astral.sh/uv/) · [pytest](https://docs.pytest.org/en/stable/) · [Ruff](https://docs.astral.sh/ruff/) |
| Future iPhone experiment | [Apple Core ML](https://developer.apple.com/documentation/coreml) |

</details>

Where to start
--------------

| I want to | Guide |
| --- | --- |
| Try EdgeFit with synthetic workouts | [Run the demo](docs/usage.md#run-the-demo) |
| Import workouts and keep profiles separate | [Profiles and imports](docs/usage.md#personal-workouts) |
| Configure Ollama and OpenShell | [Local AI setup](docs/local-ai.md) |
| Compare models on my machine | [Evaluation](docs/local-ai.md#compare-models) · [M2 results](docs/m2-benchmark.md) |
| Understand the codebase | [Application](docs/adr/0001-modular-monolith.md) · [Inference](docs/adr/0002-local-inference.md) · [Workout data](docs/adr/0003-workout-storage.md) |
| Run tests or contribute | [Development](docs/usage.md#development) |
