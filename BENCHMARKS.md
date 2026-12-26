# Benchmark protocol

The unit suite verifies graph semantics and guardrails. It is not a calibrated accuracy benchmark.

1. Synthetic corpus: explicitly label expected live, dead, uncertain and protected symbols, cycle structure and skewed degree.
2. Adversarial fixtures: public exports, plugins, dependency injection, reflection, generated code, stale graphs, parallel edges, ambiguous confidence, undirected inputs, incomplete roots and deep graphs.
3. Open-source corpus: pin Graphify revision and generate its real exported graph. Manually adjudicate a stratified sample of findings and nonfindings. Do not treat another tool's findings as truth.
4. Measure precision/recall against adjudicated labels, uncertainty rate, unavailable-detector rate, runtime, memory, deterministic repeatability and change in relevant outcomes.
5. For any proposed removal use an isolated disposable checkout, baseline tests and required behavioural checks. A human must review external and dynamic usage.

No benchmark results or claims about production savings are available in v0.1.
