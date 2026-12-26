# Philosophy

Software should earn its existence, but necessary redundancy, safety checks, public APIs and future contractual obligations must not be sacrificed for a metric.

- **Muda (無駄):** investigate activity and artifacts that add no required value.
- **Mura (斑):** investigate uneven load or complexity after accounting for different responsibilities.
- **Muri (無理):** investigate demands that exceed reasonable system or human capacity.
- **Gemba / Genchi Genbutsu:** inspect actual source, context and observed behaviour.
- **Kaizen / PDCA:** establish a baseline, test one bounded intervention, measure intended outcomes and repeat.
- **Hansei:** review failures and counter-evidence, including mistakes made by the tool.
- **Jidoka / Poka-Yoke:** stop on insufficient evidence and prevent validated waste from returning.

These are interpretations of Lean manufacturing principles for software, not an official Toyota methodology.

Principles:
1. Facts precede hypotheses. Hypotheses precede interventions.
2. Missing evidence is unknown, not zero. A passing build is not proof of no lost functionality.
3. Keep stable provenance, configuration and input hashes.
4. Separate observations from causal claims and intervention advice.
5. Prefer deterministic analysis; AI is optional.
6. Treat repositories and graph files as untrusted. Never execute their content.
7. No removal or modification without explicit approval.
8. Measure value and burden before counting deleted lines.
9. Do not build redundant infrastructure: consume available evidence providers.
10. Keep the core usable offline.
