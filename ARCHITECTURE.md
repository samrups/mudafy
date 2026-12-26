# Architecture

## Core decisions

- Standalone source discovery, extraction and evidence graph.
- Common provider and resolver contracts; Python AST remains the established Python provider, C# uses Tree-sitter. Other Tree-sitter grammars can be added independently.
- No compiler/SDK, target build, LLM or external knowledge-graph dependency.
- Separate extracted syntax from inferred relationships and hypotheses. Never equate a missing edge with non-use.
- Case-sensitive, structured C# identifiers based on project, owner, declaration identity and source anchor. Preserve prior Python identifiers for compatibility.
- No automatic deletion. Explicit coverage, bounded discovery, deterministic output and graph validation.

## Pipeline

```text
Repository
  -> discovery.py
  -> providers/registry.py
     -> Python AST provider
     -> Tree-sitter engine + C# provider
  -> resolution/registry.py + C# resolver
  -> model.py / identity.py / graph_validation.py
  -> Lean detectors + optional Git evidence
  -> evidence.json + findings.json + manifest.json + LEAN_REPORT.md
  -> non-executing Kaizen proposals
```

| Component | Responsibility |
|---|---|
| discovery.py | File discovery, suffix classification, limits, exclusions and content hashes |
| providers/base.py | Source provider and function metrics contract |
| providers/registry.py | Explicit language registration and dispatch |
| providers/tree_sitter.py | Reusable parser driver and syntax traversal |
| providers/python.py | Python AST extraction and internal imports |
| providers/csharp.py | C# syntax facts, project grouping, declarations and structural metrics |
| resolution/registry.py | Language resolution pass registration |
| resolution/csharp.py | Conservative type, call and direct interface candidate resolution |
| identity.py | Case-sensitive structured SHA-256 identities |
| graph_validation.py | Node identity, endpoint, relation and confidence integrity |
| source.py | Repository orchestration and merged native evidence |
| analysis.py, lean.py | Python graph and shared source detectors |
| csharp_analysis.py | C# inferred-dependency projections and detectors |
| git_evidence.py, diagnosis.py | Optional history and co-occurrence hypotheses |
| report.py | Deterministic artifacts and native scan manifest |

## C# resolution boundary

A nearest ancestor directory with one .csproj supplies an approximate project boundary. Multiple equal candidates are ambiguous. Loose files have no verified assembly. Top-level partial declarations merge only when matching in an unambiguous known project; nested partial types remain separate. Every parsed type and callable has source provenance. All syntactic containment is EXTRACTED. Type links, calls and direct dispatch candidates are INFERRED.

The resolver does not evaluate MSBuild, NuGet references, preprocessor configurations, generic or overload binding, all language scopes, indirect calls, framework-specific execution, inheritance-based lookup or external usage. It leaves unsupported call sites unresolved. Conditional-preprocessor-dependent or erroneous files are reported, not silently analysed as correct. Generated-file markers exclude the file's executable declarations from structural metrics; generated code may exist beyond those heuristics.

Interface dispatch is not a static dependency direction. The C# type coupling projection uses inferred base links and cross-owner call candidates, not dispatch links. Detection evidence carries INFERRED. No C# dead-code or reachability safety conclusion is available.

## Evidence schema

Schema v3 extends node language and metadata. Inventory has discovered source hashes, providers, C# parser versions, approximate projects, excluded files and unresolved counts. The digest identifies this inventory, not runtime behaviour or an entire Git commit. The manifest is emitted on every scan. Incremental caching is future work.

C# declaration IDs are deterministic for the same source and may change after repositioning. No lossy case folding. Old Python IDs are retained. Findings reference actual graph nodes. A provider collision or dangling edge aborts the scan.

## Extension strategy

Implement additional language providers through the same contracts, and add language-specific resolution only where evidence can support it. Next steps: richer C# declarations and binding, configuration and Razor evidence, source discovery settings, incremental cache, a calibrated public-repository benchmark, then TypeScript/JavaScript and Java. Keep validation and runtime evidence optional rather than building a compiler.
