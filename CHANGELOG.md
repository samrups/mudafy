# Changelog

## 0.3.0 (alpha)

- Shared repository discovery, language and resolver registries, reusable Tree-sitter engine.
- Native C# type/method extraction, project grouping, conservative inferred type/call/interface relationships.
- C# structural duplication and complexity, inferred type coupling hypotheses, language-separated cohorts.
- Graph integrity checks and schema v3 with manifest and parser-version evidence.
- Real grammar tests, Python regression compatibility, C# example and revised CI.
- No external graph, compiler or .NET SDK requirement.

## 0.2.0 (alpha)

- Breaking CLI change: the scanner now reads source directly. External graph input and caller-supplied entry point options were removed.
- Native Python AST discovery, typed evidence graph, source hashes and coverage inventory.
- Eight structural Lean detectors: lexical non-use hypotheses, exact AST duplication, import-degree and branch-score imbalance, fan-in, fan-out, import cycles and structural complexity.
- Explicit unsupported-language inventory; conservative handling of dynamic lookups and incomplete scans.
- New evidence JSON and findings schema v2.0. Existing v1.0 findings remain readable for explain/kaizen.
- Expanded native-source tests and revised standalone documentation.

## 0.1.0 (alpha)

- Initial graph-based Lean hypothesis detectors, Git evidence, correlation, explicit economics and non-executing Kaizen plan.
- CLI, JSON/Markdown reports, sample, skill, project documentation and CI configuration.
