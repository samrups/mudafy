"""Opt-in, bounded JSON provider cache. Never deserialize executable objects."""
from dataclasses import asdict
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import stat
import sys

from . import __version__
from .graph_validation import validate_graph
from .model import Edge, Graph, Node
from .providers.base import Function, ProviderResult
from .report import atomic_write

MAX_CACHE_BYTES = 64 * 1024 * 1024

def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)

def _digest(value):
    return sha256(_json(value).encode()).hexdigest()

class ProviderCache:
    """Reuse whole unchanged language cohorts; a changed cohort is fully resolved again.

    A cache is local trusted working data, not a portable source of evidence.
    A checksum detects accidental damage, not malicious tampering.
    """
    def __init__(self, directory, repository):
        self.directory = Path(directory)
        self.repository = str(Path(repository).resolve())
        self.stats = {"hits": [], "misses": [], "unavailable": []}

    def extract(self, provider, files, projects):
        language = provider.language
        versions = {"python": sys.version, "mudafy": __version__}
        if language == "csharp":
            versions.update({p: version(p) for p in ("tree-sitter", "tree-sitter-c-sharp")})
        key = _digest({"format": 1, "repository": self.repository, "versions": versions,
                       "language": language, "files": [(f.path, f.sha256) for f in files],
                       "projects": projects if language == "csharp" else []})
        path = self.directory / (language + ".json")
        if self.directory.is_symlink():
            self.stats["misses"].append(language)
            self.stats["unavailable"].append(language)
            return provider.extract(files, projects)
        try:
            if not stat.S_ISREG(path.lstat().st_mode):
                raise ValueError("cache is not a regular file")
            with path.open("rb") as f:
                raw = f.read(MAX_CACHE_BYTES + 1)
            if len(raw) > MAX_CACHE_BYTES:
                raise ValueError("cache size limit")
            record = json.loads(raw)
            payload = record["payload"]
            if record["key"] != key or record["sha256"] != _digest(payload):
                raise ValueError("stale or damaged cache")
            result = ProviderResult(language, {k: Node(**n) for k,n in payload["nodes"].items()},
                [Edge(**e) for e in payload["edges"]], [Function(**f) for f in payload["functions"]],
                set(payload["reference_names"]), payload["dynamic_signals"], payload["errors"],
                payload["warnings"], payload["inventory"])
            validate_graph(Graph(result.nodes, result.edges, language))
            valid_paths = {f.path for f in files}
            if any(n.file not in valid_paths or n.language != language for n in result.nodes.values()):
                raise ValueError("unexpected cached node")
            if any(f.id not in result.nodes or f.file not in valid_paths or f.language != language for f in result.functions):
                raise ValueError("unexpected cached function")
            self.stats["hits"].append(language)
            return result
        except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
            self.stats["misses"].append(language)
        result = provider.extract(files, projects)
        try:
            payload = {**asdict(result), "reference_names": sorted(result.reference_names)}
            record = _json({"key": key, "sha256": _digest(payload), "payload": payload})
            if len(record) > MAX_CACHE_BYTES:
                raise ValueError("cache size limit")
            self.directory.mkdir(parents=True, exist_ok=True)
            atomic_write(path, record)
        except (OSError, ValueError, TypeError, RecursionError):
            self.stats["unavailable"].append(language)
        return result
