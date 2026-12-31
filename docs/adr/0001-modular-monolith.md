# 0001 — Keep EdgeFit in one Python process

Accepted for Phase 1.

A single local user and limited memory favor a modular monolith. One uv project
targets Python 3.12. Only development tools need third-party packages today.

- Domain owns workouts and future training load and recovery rules. It uses
  only the standard library and never imports the outer layers.
- Application orchestrates domain operations and defines provider contracts.
- Infrastructure will adapt SQLite, Garmin, Ollama and OpenShell to those contracts.
- CLI and API entry points will assemble adapters and call application use cases.

Separate packages keep tests independent of services. Python does not enforce
these boundaries automatically, so review imports as features arrive.

A Workout represents a completed session. UUIDs let imported records retain
their identity across storage round trips. Adapters must map external IDs on
repeat imports. A timezone-aware start and positive elapsed duration avoid
ambiguous timestamps and units. Treat Barry's as a single session for now.
Defer interval breakdowns, load and recovery rules until a use case needs them.
