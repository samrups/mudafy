# Architecture

## Decisions

1. **Standalone native source discovery and extraction.** No imported knowledge graph, external code-intelligence dependency, or interoperability requirement.
2. Own typed directional evidence graph. Observed syntax, inferred relationships, and unknown behaviour must stay separate.
3. Python AST is the first native language provider. C# semantic analysis (via a native .NET/Roslyn provider) is a future independent capability; unsupported language files are counted and disclosed.
4. No automatic deletion, runtime-code execution, dependency on LLMs, or aggregate Lean score.
5. Missing evidence prevents unsafe negative-usage conclusions; hypotheses remain hypotheses.
6. Standard-library core, explicit detector thresholds, iterative graph traversal, deterministic outputs and input fingerprints.

## Processing pipeline

```
Repository -> Native discovery -> Python AST extraction
                              -> Source inventory and evidence graph
                              -> Import and structural Lean detectors
Optional Git history ---------> Co-occurrence hypotheses
                              -> Evidence JSON + findings JSON + Markdown
                              -> Proposed Kaizen experiment
```

- `source.py`: local bounded discovery, source hashes, native AST extraction, internal module import references, function metrics, uncertainty signals.
- `model.py`: independent typed graph and finding contracts.
- `analysis.py`: directed internal import projection, degree and cycles.
- `lean.py`: AST-body duplication, potentially unreferenced private functions, branch scores and cohort variation.
- `git_evidence.py`: bounded read-only non-merge change history.
- `diagnosis.py`: file-level co-occurrence; no causal attribution.
- `economics.py`: explicit blocked-time cost scenarios.
- `report.py`: versioned standalone evidence and assessment artifacts.
- `cli.py`: local entry points, explicit output path, no repository execution.

## Evidence contract

Native module IDs use the repository-relative source path. Function IDs use path, name and declaration line. IDs are stable for identical snapshots but may change if code is relocated. Edges include type, direction, source location and confidence. Import edges describe syntactic references to unambiguously named local modules; they do not prove imports actually execute. Containment records source membership, not calls.

Root and conventional `src/` layouts are indexed by module name; conflicting names remain unresolved. The current projection never fabricates a runtime call graph. Unsupported languages, excluded paths, unresolved imports, parse failures and dynamic references limit conclusions. The negative-usage detector requires no reported partial Python scan, unsupported recognized source types or known dynamic lookup signals; it is limited to non-decorated private module-level functions. Lexical absence does not prove non-use.

Evidence schema v2.0 records inventory, hashes of parsed Python files, node/edge provenance and coverage caveats. The digest describes that inventory, not the entire repository or Git commit. Findings are independently versioned and retain counter-evidence. The legacy version-1 findings report remains readable, but its external graph input is no longer accepted.

## Extension strategy

New providers will parse source directly and emit the same native evidence model. Prioritize C# semantic symbol and invocation evidence, then other languages. Add project-specific discovery/configuration, calibrated accuracy, runtime and CI evidence, root-cause experiments and prevention gates incrementally.
