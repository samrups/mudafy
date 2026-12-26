# Architecture

## Decisions

1. Independent Python package; consume provider exports rather than fork Graphify.
2. Typed directed graph projection. An undirected edge cannot be turned into a call direction by guessing.
3. Preserve graph confidence and source provenance. Exclude inferred/ambiguous edges from definitive structural projections.
4. Protect declared public and external nodes; uncertainty propagates down known call paths.
5. All findings are hypotheses. No deletion and no aggregate Lean score.
6. Core v0.1 is standard-library-only; iterative graph traversal avoids recursion failures. NetworkX can become an optional backend after benchmarking.
7. Outputs carry version, input hash and configuration; they do not claim source freshness.

## Processing pipeline

```
Graphify JSON -> strict adapter -> canonical Graph
                                 -> call/dependency projections
                                 -> Muda/Mura/Muri observations
Git history (optional) ---------> co-occurrence hypotheses
                                 -> JSON + Markdown + Kaizen proposal
```

- `model.py`: canonical node, edge, graph and finding.
- `graphify.py`: accepts Graphify/NetworkX node-link `nodes` and `links` or `edges` arrays. Does not assume missing direction or confidence.
- `analysis.py`: adjacency projections, reachability, SCCs, degree and distribution.
- `git_evidence.py`: bounded read-only non-merge history. No commit-message heuristics, no issue or effort estimation.
- `diagnosis.py`: joins file-level structural observations with Git change counts; no causal conclusions.
- `economics.py`: explicit scenario assumptions, not automatic financial forecasts.
- `report.py`: deterministic assessment artifacts.
- `cli.py`: local entry points, explicit output path, no repository execution.

Known semantics: only extracted directed calls/invokes enter the execution graph. Dependency projection additionally accepts explicit imports, inherits, implements, depends_on and uses. A dependency is not an execution event. Semantic or ambiguous relations may indicate dynamic or indirect references and block reachability hypotheses conservatively. Recognized symbol kinds are required; generic Graphify code nodes are not assumed to be functions.

## Graphify references

Reviewed source-derived architecture and public interfaces:
- https://github.com/Graphify-Labs/graphify/blob/v8/ARCHITECTURE.md
- https://github.com/Graphify-Labs/graphify/blob/v8/graphify/build.py
- https://github.com/Graphify-Labs/graphify/blob/v8/graphify/validate.py
- https://github.com/Graphify-Labs/graphify/blob/v8/graphify/export.py
- https://repowise.dev/repo/graphify-labs/graphify/docs
- https://docs.graphify.com/platform/

Adapter uses a documented node-link shape; no source code copied. A live-export interoperability test is outstanding. No hosted integration is implemented.

## Target architecture (future)

Evidence providers: source AST, Roslyn, Git, CI/CD, coverage, runtime telemetry, workflow and value stream. Canonical schema will distinguish event time, observation time, provider version, coverage, source identity and contradictory evidence. Add incremental cache, risk policy, root-cause investigation, bounded counterfactual experiments and prevention gates only after validation.
