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
  -> providers/registry.py + optional cache.py
     -> Python AST provider
     -> Tree-sitter engine + C# provider + .NET metadata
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
| providers/dotnet_metadata.py | Literal project/solution references, qualified Razor and configuration candidates |
| cache.py | Opt-in, versioned content-addressed language-cohort reuse |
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

A nearest ancestor directory with one .csproj supplies an approximate project boundary. Multiple equal candidates are ambiguous. Loose files have no verified assembly. Matching partial declarations merge in a known unambiguous project when all parts have the same canonical parent (or are top-level). Every parsed type and callable has source provenance.

Static .csproj and solution declarations are EXTRACTED. Approximate project membership, type links, calls, explicit construction, interface dispatch, extension calls, DI-shaped registrations and qualifying Razor/configuration hints are INFERRED. Only simple literal unconditional project references without explicit item metadata participate in direct cross-project lookup. No reference is followed outside discovered files. XML DTD/entity declarations are rejected. Configuration content is hashed, not reproduced; only exact qualified type matches create edges.

Resolver scope is deliberately narrow: ordinary compilation-unit using directives, simple namespace and nested type names, explicit generic arity (no substitution), unique call candidates, typed parameters/direct block locals/fields, simple static receivers and explicit object creation. Field types resolve using their declaration file, including across partial types. Extension candidates require a unique visible non-generic method and exact receiver type with no declared base type. Unsupported scopes, overload ties and inferred generic calls are not guessed. Global or complex using directives disable applicable type lookup. Conditional-preprocessor-dependent and erroneous files are reported. MSBuild, transitive references, dependency injection semantics, Razor execution, NuGet, reflective lookup, runtime dispatch and generated source beyond discovery heuristics are not evaluated.

The C# type-coupling projection includes inferred base links, cross-owner call/extension candidates and explicit object-creation candidates. It intentionally excludes runtime dispatch, project membership, registration and markup/configuration hints. No C# dead-code or reachability safety conclusion is available.

## Evidence schema and cache

Schema v4 extends node kinds and edge relations for project, solution, view, configuration and candidate relationships. Inventory includes source and recognized metadata hashes, parser versions, approximate projects, unresolved counts, exclusions and errors. Each scan writes a manifest. The digest identifies inventory, not runtime behaviour or an entire Git commit.

C# declaration IDs may change after repositioning or merging partial declarations; old Python IDs are retained. Findings reference actual graph nodes. A provider collision or dangling edge aborts the scan.

When enabled, the cache stores one bounded JSON result per language in a trusted output directory. Its key includes repository identity, tool/runtime/parser versions, cohort file paths and hashes and C# project grouping. Checksums detect accidental corruption; they are not signatures. A cache miss or unreadable/corrupt entry triggers fresh extraction. Independent provider results are validated before merge. Evidence, inventory digests and reports are identical with or without reuse; cache hit/miss statistics are operational only. All source bytes are reread and hashed; a changed C# cohort recomputes all C# cross-file resolution. No per-file parse cache or watch daemon is implemented.

## Extension strategy

Implement additional language providers through the same contracts, and add language-specific resolution only where evidence can support it. Next steps: TypeScript/JavaScript and Java providers, a calibrated public-repository benchmark, richer C# semantic and runtime evidence, and finer-grained incremental extraction if profiling justifies it. Keep validation and runtime evidence optional rather than building a compiler.
