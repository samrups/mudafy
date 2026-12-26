---
name: mudafy
description: Investigate possible engineering waste, unevenness and burden using Mudafy evidence reports. Use when analysing repository health or preparing bounded improvements.
---

# Mudafy workflow

1. Confirm the target repository and evidence providers. Do not install or run unknown repository commands.
2. Obtain the Graphify export with verified permission. Identify actual entry point IDs and protected public/dynamic code. Do not invent entry points.
3. Run `mudafy scan REPO --graph GRAPH --root ID` with optional read-only `--git-history`.
4. Read findings.json and LEAN_REPORT.md. Treat findings as hypotheses, and missing evidence as unknown.
5. Inspect the actual relevant source, usage, tests, contracts and historical context. Seek counter-evidence. Do not imply causality from correlation.
6. Use `mudafy kaizen` to draft a bounded experiment. Obtain approval before modifying files or running build/test commands; use an isolated workspace and record baseline.
7. Measure results, note failures, and recommend a prevention gate only for validated improvements.

Never delete source automatically or claim savings from hypothetical estimates.
