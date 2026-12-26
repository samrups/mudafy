# Mudafy

**Maximize value. Minimize waste.**

Mudafy is an independent, local-first Lean engineering intelligence library. It analyses repositories directly and applies Muda (waste), Mura (unevenness) and Muri (overburden) to observable engineering evidence.

No external knowledge graph, LLM, API key, cloud service, compiler, .NET SDK or application build is required. Python 3.11+ is required; the C# parser uses Tree-sitter and its C# grammar. Git history is optional. After installation, scanning works offline.

## Quickstart

```sh
git clone https://github.com/samrups/mudafy.git
cd mudafy
python -m pip install .
mudafy scan examples/sample
mudafy scan examples/csharp --out mudafy-csharp-out --fan-threshold 1
```

Scan your own repository:

```sh
mudafy scan /path/to/repository
mudafy scan /path/to/repository --git-history --max-commits 100
mudafy explain FINDING_ID
mudafy kaizen
```

Existing v1 and v2 findings remain readable by explain and kaizen. New reports use schema v3.

## Native language coverage

| Language | Extraction | Resolution |
|---|---|---|
| Python | Standard-library AST | Conventional internal module imports |
| C# | Tree-sitter | Conservative, project-scoped type and method candidates |
| Other recognized languages | Inventory only | Unavailable |

C# extracts namespaces, classes, interfaces, structs, records and enums; declared methods and constructors; containment; branch and duplicate-body metrics; and selected cross-file relationships. Matching top-level partial types merge only within a known, unambiguous nearest .csproj. Overloads get distinct identities. Inferred base types, selected calls and direct interface implementations are marked INFERRED, not compiler-confirmed.

The current resolver covers unique local or this-qualified method calls and this-qualified typed field calls. It intentionally leaves overload ties, generic binding, many receiver patterns, inherited member resolution, aliases, actual project references and runtime dispatch unresolved. It does not evaluate MSBuild, NuGet, conditional project configuration, generated source or reflection. Conditional-preprocessor-dependent and malformed files are listed as excluded. C# unused-code detection is not enabled.

## Lean detectors

| Principle | Detector | Observation |
|---|---|---|
| Muda | MUDA-002 | Possibly unreferenced private Python function (only sufficiently covered Python-only scans) |
| Muda | MUDA-003 | Matching normalized executable syntax fingerprints within each language |
| Mura | MURA-001 | Python internal import degree imbalance |
| Mura | MURA-002 | Module aggregate branch-score imbalance in a single language |
| Mura | MURA-003 | Inferred C# type dependency imbalance |
| Muri | MURI-001 / 002 | Python internal import fan-in / fan-out |
| Muri | MURI-003 | Python internal import cycles |
| Muri | MURI-004 | High structural branch score |
| Muri | MURI-005 / 006 | Inferred C# type dependency fan-out / cycles |

All results are investigation hypotheses. Inferred C# dependency metrics use only the recorded candidate edges, not a full execution graph. Missing evidence is not proof of absence. No finding authorizes code removal.

## Outputs

- `mudafy-out/evidence.json`: native typed graph, source locations, confidence and coverage.
- `mudafy-out/findings.json`: hypotheses, counter-evidence, inventory and unavailable detectors.
- `mudafy-out/manifest.json`: input hashes, providers and parser versions.
- `mudafy-out/LEAN_REPORT.md`: human-readable report.

Use a dedicated output directory. The scanner does not execute or modify target source. It excludes standard hidden, build and environment directories (including bin and obj), does not follow symlinks, and bounds file size. Project-specific ignore rules are not yet inferred.

### Engineering economics

```sh
mudafy economics --runs-per-day 10 --minutes 15 --people 3 --working-days 22 --hourly-rate 1500 --currency INR
```

This is a hypothetical blocked-time estimate, not cash savings. Git history, correlation and non-executing Kaizen proposals are available; they do not establish causality.

## Development

```sh
python -m pip install .
python -m unittest discover -s tests -v
```

Read [PHILOSOPHY.md](PHILOSOPHY.md), [ARCHITECTURE.md](ARCHITECTURE.md), [BENCHMARKS.md](BENCHMARKS.md) and [ROADMAP.md](ROADMAP.md). Mudafy is independent of external code intelligence projects. No upstream application source is incorporated.
