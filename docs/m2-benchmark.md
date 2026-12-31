# EdgeFit on the 8 GB M2 MacBook Air

First native run on macOS 27.3.1 with Ollama 0.40.26 and Metal.
Docker Desktop was stopped. Homebrew and model downloads overlapped some
of the work, so treat this as a first measurement. The two models ran
sequentially. Both standalone recaps correctly reported one Muay Thai
session lasting 3,000 seconds versus five sessions totaling 10,500 seconds.

| Model | Local ID | Format | Prompt tokens | Output tokens | Median latency | Median generation |
|---|---|---|---:|---:|---:|---:|
| nemotron-3-nano:4b | af872b2f353c | NVFP4 | 190 | 59 | 8.31 s | 23.60 tokens/s |
| gemma3:4b | 68ceab7e468a | Q4_K_M | 185 | 74 | 6.39 s | 27.86 tokens/s |

Each model received the same 601-byte synthetic prompt three times after
one preview. Requests used a 2,048-token context, 256-token response limit,
temperature zero and immediate unloading. Elapsed time includes loading.
No peak memory measurements were taken. A single example cannot establish
relative accuracy or predict performance for longer inputs.

## Repeat locally

With the models already installed, start this server in a separate terminal
only if Ollama is stopped. These options apply to this process.

```sh
OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:11434 OLLAMA_MAX_LOADED_MODELS=1 \
  OLLAMA_NUM_PARALLEL=1 OLLAMA_CONTEXT_LENGTH=2048 ollama serve
```

After following the README demo import, run from the repository root.

```sh
for model in nemotron-3-nano:4b gemma3:4b; do
  .venv/bin/python -m edgefit.interfaces.cli --db data/demo.sqlite3 insights \
    --week 2025-01-06 --provider ollama --model "$model"
  .venv/bin/python -m edgefit.interfaces.cli --db data/demo.sqlite3 benchmark \
    --week 2025-01-06 --provider ollama --model "$model" --runs 3
done
```
