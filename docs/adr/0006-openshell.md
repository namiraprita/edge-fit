# 0006 — Run weekly review in an offline OpenShell MicroVM

Accepted for the local synthetic demo.

The Homebrew 0.1.15 package on this Mac lacks sandbox drivers. Use the
[0.1.12 release](https://github.com/ai-openshell/openshell/releases/tag/v0.1.12)
selected by NVIDIA's installer for macOS. The Apple Silicon CLI, gateway and
VM driver were checked against the release asset digests and installed
together in ~/.local/share/edgefit/openshell-0.1.12. Homebrew e2fsprogs
formats the VM disk. The VM uses Apple's hypervisor. Docker Desktop stays off.

## Trust boundary

The host reads SQLite and passes a weekly JSON prompt on standard input to
a Python worker via the local mTLS gateway. The worker checks totals against
the sport breakdown and weekly deltas. It requests one recap or skips an
empty week. The host accepts only these two actions. A failed review stops
the request. The host sends the original prompt to native loopback Ollama.
The VM cannot supply a URL, model, credentials or replacement prompt.

This isolates the review code. SQLite, model execution and the resulting
text remain on the host. The review checks input consistency only. It
cannot verify the model's wording. The default CLI path is unchanged.
Use synthetic data only. The guest has writable scratch storage and
the gateway retains state locally. No project directory is mounted.

## Restart on this Mac

From the repository root, use the matched CLI in each management shell.

```sh
export PATH="$HOME/.local/share/edgefit/openshell-0.1.12:$PATH"
export OPENSHELL_GATEWAY=edgefit
openshell status
```

If the gateway is down, run `sh ops/openshell/gateway.sh` in a separate
terminal. This foreground process uses the existing private TLS directory
and SQLite state under ~/.local/state/openshell/edgefit. The registration
points to https://127.0.0.1:17670. Keep the credentials outside Git.

```sh
openshell sandbox list
# Only when stopped
openshell sandbox start edgefit-weekly
```

If the sandbox is absent, create it once from the repository root.
Initial provisioning needs network access to the image registries.
The image tag can change. The tested guest ran Python 3.12.16.

```sh
openshell policy lint ops/openshell/policy.yaml
openshell sandbox create --name edgefit-weekly --from docker.io/library/python:3.12-slim \
  --policy ops/openshell/policy.yaml --cpu 1 --memory 768Mi --detach
```

Use the [local Ollama start command](../m2-benchmark.md) if needed.
Run the [README example](../../README.md#openshell-weekly-review).
To release memory, run `openshell sandbox stop edgefit-weekly` before
stopping the gateway with Ctrl-C in its terminal. No login service was added.
