# Mudafy

**Maximize value. Minimize waste.**

Mudafy is an experimental, local-first Lean engineering intelligence library. It applies the Three Ms — Muda (waste), Mura (unevenness), and Muri (overburden) — to engineering evidence. It does not equate unused-looking code with waste, or high complexity with a defect.

## Quickstart

Requires Python 3.11+. Git is optional for history analysis. No LLM, API key, graph database, or runtime Python dependencies.

```sh
python -m pip install .
mudafy --version
mudafy scan --graph examples/graph.json --root root --fan-threshold 2
mudafy kaizen
```

The example is a synthetic directed graph, not a real Graphify export. For an existing Graphify export:

```sh
mudafy scan /path/to/repo --graph /path/to/graphify-out/graph.json --root KNOWN_NODE_ID
mudafy scan /path/to/repo --git-history --max-commits 100
mudafy explain FINDING_ID
```

Root IDs must be actual node IDs in the graph. Multiple `--root` flags are allowed. Without declared roots, unreachable-symbol analysis is unavailable. An undirected export cannot support directional conclusions in v0.1. Graphify exports may not include reliable symbol kinds or execution edges, in which case Mudafy deliberately emits less or no reachability findings.

Reports: `mudafy-out/findings.json` (versioned structured evidence) and `mudafy-out/LEAN_REPORT.md` (human-readable). The tool writes to the selected output directory only; use a dedicated output directory. It never deletes repository source or runs code from a graph.

### Engineering economics

```sh
mudafy economics --runs-per-day 10 --minutes 15 --people 3 --working-days 22 --hourly-rate 1500 --currency INR
```

This is a hypothetical blocked-time estimate, not a measure of cash savings.

## What works today

| Principle | Detector | Status |
|---|---|---|
| Muda | MUDA-001: unreachable symbol hypothesis | Directed extracted call graph + explicit roots |
| Mura | MURA-001: dependency-degree imbalance | Median comparison; structural signal only |
| Muri | MURI-001 / 002: fan-in / fan-out | Configurable threshold |
| Muri | MURI-003: dependency cycle | Directed graph SCCs |
| Gemba | Graphify node-link JSON and optional Git change counts | Conservative snapshot interpretation |
| Diagnosis | Structural and churn co-occurrence | Hypotheses only; no causal attribution |
| Kaizen | Proposed investigation and validation plan | No execution or automatic edits |

## Development

```sh
PYTHONPATH=src python -m unittest discover -s tests -v
```

On Windows PowerShell, set `$env:PYTHONPATH="src"` before running the test command, or install the project first.

## Philosophy

Read [PHILOSOPHY.md](PHILOSOPHY.md), [ARCHITECTURE.md](ARCHITECTURE.md), [BENCHMARKS.md](BENCHMARKS.md), and [ROADMAP.md](ROADMAP.md). See [CONTRIBUTING.md](CONTRIBUTING.md) for contributions.

Mudafy is independent of, and not endorsed by, Graphify, Repowise, or Toyota. The Graphify integration reads exported data. No upstream source is incorporated. Compatibility with a live Graphify installation still needs validation. Package and project name availability and publication are not yet verified.
