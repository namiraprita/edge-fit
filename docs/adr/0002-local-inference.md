ADR 0002. Local inference and sandbox review
===========================================

**Accepted.** This record combines the original inference, weekly insights and OpenShell decisions (0002, 0005 and 0006).

[Ask EdgeFit](../../edgefit/application/coach.py) answers supported calculations and recovery questions locally. The CLI simulator formats weekly totals without loading a model. For generation, the application depends on the small [InferenceProvider](../../edgefit/application/inference.py) text interface. An alternate provider can implement the same contract.

How generated dashboard answers work
-------------------------------------

1. The host selects context and sends weekly aggregates over standard input to a Python worker in the local OpenShell sandbox.
2. The [worker](../../edgefit/infrastructure/weekly_worker.py) checks sport totals and week-to-week changes. The host accepts only a request to generate or a signal to skip an empty week. Review errors stop generation.
3. The host builds the model prompt. Chat can include selected sessions, the previous exchange and enabled profile notes. Raw recovery readings stay out of prompts.
4. Ollama generates text over loopback. The host checks selected claims and may withhold an answer. These checks can miss errors.

The sandbox isolates the review code. SQLite, prompts for the model and generation stay on the host. The guest has writable scratch space and the gateway retains local state. The CLI uses OpenShell only when requested for insights.

Trade-offs
----------

On an 8 GB Mac, one generation at a time, a 2,048-token context and a 256-token output limit bound the workload. Requesting unload after each answer reduces idle memory and increases cold-start latency. The adapter has no cloud fallback, streaming or tool execution.

[Set up local inference](../local-ai.md) · [View the offline workflow](../infrastructure.svg)
