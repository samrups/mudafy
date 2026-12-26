# Mudafy

**Maximize value. Minimize waste.**

Mudafy is a standalone, local-first Lean engineering intelligence library. It analyses source repositories directly and applies the Three Ms — Muda (waste), Mura (unevenness), and Muri (overburden) — to observable engineering evidence.

No prerequisite graph, external code intelligence service, LLM, API key, or graph database. Python 3.11+ is required. Git is optional.

## Quickstart

```sh
git clone https://github.com/samrups/mudafy.git
cd mudafy
python -m pip install .
mudafy scan examples/sample
```

Scan your own repository directly:

```sh
mudafy scan /path/to/repository
mudafy scan /path/to/repository --git-history --max-commits 100
mudafy explain FINDING_ID
mudafy kaizen
```

From v0.2, `scan` reads source code rather than imported graphs. The previous `--graph` and `--root` arguments were removed. Existing version-1 findings reports remain readable by `explain` and `kaizen`.

### Outputs

- `mudafy-out/evidence.json`: native typed evidence graph, source paths and coverage.
- `mudafy-out/findings.json`: structured hypotheses, evidence, caveats, unavailable detectors and input fingerprint.
- `mudafy-out/LEAN_REPORT.md`: human-readable report.

Use a dedicated directory (`--out PATH`) for output. Mudafy does not execute or modify scanned source code. Source hashes identify the parsed Python snapshot plus reported inventory, not a commit or proof of runtime coverage.

### Engineering economics

```sh
mudafy economics --runs-per-day 10 --minutes 15 --people 3 --working-days 22 --hourly-rate 1500 --currency INR
```

This is a hypothetical blocked-time estimate, not a measure of cash savings.

## Native analysis (v0.2 alpha)

| Principle | Detector | Observation |
|---|---|---|
| Muda | MUDA-002 | Private module-level function with no recorded lexical reference |
| Muda | MUDA-003 | Identical function signatures and executable body ASTs |
| Mura | MURA-001 | Internal import degree imbalance |
| Mura | MURA-002 | Module aggregate branch-score imbalance |
| Muri | MURI-001 / 002 | Internal import fan-in / fan-out |
| Muri | MURI-003 | Internal import cycles |
| Muri | MURI-004 | High structural function branch score |

All observations are investigation hypotheses. No finding is authorization to remove code.

Native analysis understands Python through its standard-library AST. Other recognized source extensions (including C# and TypeScript) are inventoried but not semantically analysed; the report explicitly discloses these gaps. The private-function detector is disabled when the scan has incomplete language coverage, parse failures or detected dynamic lookup signals. No runtime call graph is inferred.

The scanner excludes standard hidden, build and environment directories and does not follow symlinks. It supports conventional root and `src/` Python modules; ambiguous imports and external/unresolved references stay unresolved. Project-specific ignore rules and arbitrary import paths are not inferred.

Git history, correlation, cost scenarios and non-executing Kaizen proposals are available. These do not establish causality or actual saved cost.

## Development

```sh
python -m pip install .
python -m unittest discover -s tests -v
```

Read [PHILOSOPHY.md](PHILOSOPHY.md), [ARCHITECTURE.md](ARCHITECTURE.md), [BENCHMARKS.md](BENCHMARKS.md), and [ROADMAP.md](ROADMAP.md). See [CONTRIBUTING.md](CONTRIBUTING.md) to propose changes.

Mudafy is an independent project inspired by Lean principles. No external code-analysis project is required or incorporated.
