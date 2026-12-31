# 0005 — Preview the inference boundary offline

The application serializes the same aggregate report used by the summary
command into a JSON prompt. A deterministic simulator reads that payload
so the CLI exercises the real data path without requiring a model.

The opt-in Ollama adapter uses a direct loopback connection, one non-streaming
request, a 2,048-token context and a 256-token output limit. Request unloading
after generation to reduce idle memory at the cost of cold starts. The CLI
does not control concurrent clients or the server's model residency policy.

Mocked transport tests cover request shape and failure handling. Actual
token counts, Q4 availability, Metal use, memory and output accuracy require
a compatible native installation. Check generated claims against summary
totals before relying on them.
