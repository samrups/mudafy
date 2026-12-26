"""Native repository orchestration and versioned inventory."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from .discovery import discover
from .model import Graph
from .providers.base import Function
from .providers.python import PythonProvider
from .providers.registry import ProviderRegistry
from .providers.csharp import CSharpProvider
from .graph_validation import validate_graph
from .cache import ProviderCache

@dataclass
class SourceSnapshot:
    graph: Graph
    inventory: dict
    functions: list[Function]
    reference_names: set[str]
    dynamic_signals: list[dict]
    digest: str
    cache_stats: dict | None = None

def scan_repository(repository: Path, *, max_file_bytes=2_000_000, output_dir=None, cache_dir=None):
    registry = ProviderRegistry()
    registry.register(PythonProvider())
    registry.register(CSharpProvider())
    discovery = discover(repository, registry.suffixes, max_file_bytes=max_file_bytes, output_dir=output_dir)
    nodes, edges, functions, refs, dynamic = {}, [], [], set(), []
    warnings = ["Native source analysis is static; external consumers, generated code, runtime and configuration-driven usage are unverified.",
                "Standard hidden/build/vendor directories (including bin and obj) are excluded; project-specific ignore rules are not inferred."]
    inventory = {"python_parsed": 0, "python_files": [], "csharp_parsed": 0, "csharp_files": [],
                 "unsupported_source_counts": discovery.unsupported, "skipped": discovery.skipped,
                 "errors": list(discovery.errors), "providers": [], "projects": discovery.projects,
                 "unresolved_import_references": 0, "ambiguous_modules": [], "dynamic_signal_count": 0,
                 "source_files": [{"path":f.path, "sha256":f.sha256} for f in discovery.files]}
    cache = ProviderCache(cache_dir, repository) if cache_dir is not None else None
    for result in registry.extract(discovery, cache):
        overlap = nodes.keys() & result.nodes.keys()
        if overlap:
            raise ValueError(f"Provider node collision: {sorted(overlap)}")
        nodes.update(result.nodes)
        edges.extend(result.edges)
        functions.extend(result.functions)
        refs.update(result.reference_names)
        dynamic.extend(result.dynamic_signals)
        inventory["errors"].extend(result.errors)
        inventory["providers"].append(result.language)
        inventory.update(result.inventory)
        warnings.extend(result.warnings)
    if discovery.unsupported:
        warnings.append("Unsupported source files are inventoried, not analyzed.")
    if inventory["skipped"] or inventory["errors"]:
        warnings.append("Source coverage is partial; see inventory for skipped and failed files.")
    digest = sha256(json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    graph = Graph(nodes, sorted(set(edges), key=lambda e:(e.source,e.target,e.relation,e.file,e.location or "",e.confidence)),
                  "mudafy-native", warnings,
                  "partial source scan" if inventory["skipped"] or inventory["errors"] else "discovered source scanned; runtime unknown")
    validate_graph(graph)
    return SourceSnapshot(graph, inventory, sorted(functions,key=lambda f:f.id), refs,dynamic,digest,cache.stats if cache else None)
