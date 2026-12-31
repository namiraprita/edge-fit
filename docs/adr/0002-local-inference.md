# 0002 — Make local inference replaceable

Accepted as a design constraint. No inference runtime is installed by this project.

On the 8 GB M2, start with native Ollama using Metal, Q4 weights, one active
model and a 2,048-token context including the response. Unload before switching
models. This trades switching latency for lower peak memory. Measure memory
pressure and latency before increasing context or adding OpenShell overhead.

The application depends on InferenceProvider.generate. Inject a local adapter
at the entry point. Keep model selection, token budgeting and transport in
infrastructure. Compute metrics locally and send compact summaries only.
Never fall back to a cloud service. Keep manual imports and deterministic
analytics usable when inference or Garmin sync is unavailable.

A future paired iPhone could implement the same inference contract or supply
workouts through a separate import adapter. Pairing, transport, permissions
and iOS code are deferred. Text generation alone keeps the first contract
small but excludes streaming and tool calls until needed.
