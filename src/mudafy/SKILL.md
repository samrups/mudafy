---
name: mudafy
description: Investigate engineering waste, unevenness and burden using standalone Mudafy source analysis.
---

# Mudafy workflow

1. Confirm target repository and authorization. Do not install or execute target repository code.
2. Run `mudafy scan REPO` with optional `--git-history`. The native scanner reads source directly.
3. Read evidence.json, findings.json and LEAN_REPORT.md. Check language coverage, parse errors, and unavailable detectors before interpreting results.
4. Inspect source, usage, tests, contracts and history. Seek counter-evidence; do not infer causality from correlation.
5. Use `mudafy kaizen` to draft a bounded experiment. Obtain approval before source modification or executing build and test commands. Use an isolated workspace and record baseline.
6. Measure results and recommend prevention only for validated improvements.

Never delete code automatically or claim savings from hypothetical estimates.
