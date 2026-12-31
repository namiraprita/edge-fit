ADR 0001. One Python application
================================

**Accepted.** Run the CLI and dashboard from one Python project. A single athlete can use the same workout rules from either interface without running a separate API or database server.

| Layer | Responsibility |
| --- | --- |
| [Domain](../../edgefit/domain/) | Workouts, calendar weeks, recovery and planning. Standard library only. |
| [Application](../../edgefit/application/) | Use cases, routing, retrieval and interfaces for storage and generation. |
| [Infrastructure](../../edgefit/infrastructure/) | Device imports, SQLite, Ollama and OpenShell. |
| [Interfaces](../../edgefit/interfaces/) | CLI commands, dashboard requests and evaluation runs. |

Python does not enforce these boundaries. Keep service imports out of the domain and test domain rules independently. The dashboard’s inference lock coordinates one process. A second CLI or dashboard process has its own lock.

[Inference](0002-local-inference.md) and [workout storage](0003-workout-storage.md) can change independently of the domain.
