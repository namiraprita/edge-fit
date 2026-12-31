Local AI setup
==============

Choose a model
--------------

Start with the [demo setup](usage.md#run-the-demo). Install Ollama and a compatible local text model that fits your hardware. EdgeFit never downloads weights. If Ollama is stopped, launch it in a separate terminal.

```sh
OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:11434 OLLAMA_MAX_LOADED_MODELS=1 \
  OLLAMA_NUM_PARALLEL=1 OLLAMA_CONTEXT_LENGTH=2048 ollama serve
```

Run `ollama list` to see available tags. The dashboard reads local model metadata once at startup, smallest file first. To choose a default and comparison pair, set `EDGEFIT_MODELS` before starting EdgeFit. Replace these example tags with yours.

```sh
export EDGEFIT_MODELS="nemotron-3-nano:4b,gemma3:4b"
```

The first available tag is the default. Chat, planning and recaps share the active selection until reload. Comparison uses the first two. Missing tags are skipped. An empty value enables rules only. Choose text models that support non-thinking output. Keep cloud features disabled.

OpenShell review
----------------

Dashboard generation requires a local gateway and review sandbox. The CLI can run Ollama directly or opt into review with `--sandbox` for insights. See the [inference decision](adr/0002-local-inference.md) for what the worker checks.

The original Apple Silicon setup used the [OpenShell 0.1.12 release](https://github.com/ai-openshell/openshell/releases/tag/v0.1.12) with matching CLI, gateway, VM driver and Homebrew e2fsprogs. The following restart steps assume an existing gateway registration, private TLS files and local state. They do not provision a new gateway.

```sh
export PATH="$HOME/.local/share/edgefit/openshell-0.1.12:$PATH"
export OPENSHELL_GATEWAY=edgefit
openshell status
```

If the original gateway is down, run `sh ops/openshell/gateway.sh` in another terminal. It uses the existing private directory under `~/.local/state/openshell/edgefit`. Keep credentials outside Git.

Run `openshell sandbox list`. Start a stopped worker with `openshell sandbox start edgefit-weekly`. If it is absent, create it once from the repository root. Initial image provisioning needs network access.

```sh
openshell policy lint ops/openshell/policy.yaml
openshell sandbox create --name edgefit-weekly --from docker.io/library/python:3.12-slim \
  --policy ops/openshell/policy.yaml --cpu 1 --memory 768Mi --detach
```

| Override | Default |
| --- | --- |
| `EDGEFIT_OPENSHELL` | Original pinned CLI if installed, otherwise `openshell` from PATH |
| `EDGEFIT_GATEWAY` | `edgefit` |
| `EDGEFIT_SANDBOX` | `edgefit-weekly` |

Restart the demo after changing settings. To test a reviewed recap, first [import the fixed sample](usage.md#repeatable-cli-example).

```sh
uv run --offline python -m edgefit.interfaces.cli --db data/demo.sqlite3 insights \
  --week 2025-01-06 --sandbox --provider ollama
```

To release memory, stop the sandbox with `openshell sandbox stop edgefit-weekly` and use Ctrl-C in the gateway terminal.

Ask EdgeFit
-----------

The classifier compares words and phrases against labeled examples. Chat retrieves up to six relevant sessions from eight weeks. Upcoming classes use history across sports. Some questions get direct answers from local rules.

**Save memory** replaces four optional notes in the active database. **Clear chat** removes this tab’s conversation. **Forget all** also clears saved notes. Reload other open tabs to clear older answers. Each note allows 160 UTF-8 bytes and each question allows 360. Turning saved memory on or off starts a fresh chat.

Review the context behind generated suggestions. Vitamin examples draw on NIH guidance for [vitamin C](https://ods.od.nih.gov/factsheets/VitaminC-Consumer/), [vitamin D](https://ods.od.nih.gov/factsheets/VitaminD-Consumer/) and [B12](https://ods.od.nih.gov/factsheets/VitaminB12-Consumer/). See also [sports nutrition](https://medlineplus.gov/ency/article/002458.htm) and [recovery](https://medlineplus.gov/ency/patientinstructions/000807.htm).

Compare models
--------------

In **Local AI**, choose **Quick** for two questions per generated category or **Full** for all eligible questions. Both models receive the same synthetic workouts and questions. The first model alternates per question. The comparison reserves dashboard generation until completion or cancellation.

Only matched successful generations count. Latency includes review, model loading and generation. Speed covers generation alone. Peak sampled Ollama RSS and model allocation overlap. Do not add them. Automatic flags call for review and cannot establish an error rate. Export JSON before restarting or rerunning. Tab ratings reset on reload.

For a repeatable routing check and optional live sample, run the commands below separately from dashboard comparisons. Replace the tag with an installed model.

```sh
uv run --offline python -m edgefit.interfaces.evaluate
uv run --offline python -m edgefit.interfaces.evaluate --model gemma3:4b --limit 1
```

The first command checks the [50 regression questions](../examples/coaching.tsv) without generation. The second uses OpenShell and Ollama for one eligible question per intent. Omit the limit to run every eligible case.

[Original benchmark](m2-benchmark.md) · [Back to EdgeFit](../README.md)
