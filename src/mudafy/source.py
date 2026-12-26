"""Native, read-only Python source provider. Never imports target code."""
import ast
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import stat
import tokenize

from .model import Edge, Graph, Node

SKIP_DIRS = frozenset({
    ".git", ".hg", ".svn", ".venv", "venv", "node_modules", "__pycache__",
    ".pytest_cache", ".mypy_cache", ".ruff_cache", "build", "dist", "mudafy-out",
})
OTHER_SOURCE = frozenset({
    ".cs", ".fs", ".vb", ".js", ".jsx", ".ts", ".tsx", ".java", ".kt",
    ".go", ".rs", ".c", ".cpp", ".h", ".hpp", ".rb", ".php", ".swift",
})
DYNAMIC_NAMES = {"getattr", "setattr", "delattr", "globals", "locals", "vars",
                 "eval", "exec", "__import__", "import_module"}
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)

@dataclass(frozen=True)
class Function:
    id: str
    name: str
    file: str
    line: int
    module_level: bool
    decorated: bool
    statements: int
    branch_score: int
    body_hash: str
    test_file: bool

@dataclass
class SourceSnapshot:
    graph: Graph
    inventory: dict
    functions: list[Function]
    reference_names: set[str]
    dynamic_signals: list[dict]
    digest: str

def _module_name(path: str):
    parts = list(Path(path).with_suffix("").parts)
    if parts and parts[0] == "src":
        parts.pop(0)
    if parts and parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)

def _is_test(path):
    p = Path(path)
    return ("tests" in p.parts or "test" in p.parts
            or p.name.startswith("test_") or p.stem.endswith("_test"))

def _body_nodes(body):
    # Nested definitions do not contribute to the enclosing function's branch score.
    stack = list(reversed(body))
    while stack:
        node = stack.pop()
        yield node
        if not isinstance(node, (*FUNCTIONS, ast.ClassDef, ast.Lambda)):
            stack.extend(reversed(list(ast.iter_child_nodes(node))))

def _function_facts(node, file, module_level):
    # Exact AST body equality only; no semantic equivalence or alpha-renaming.
    body = list(node.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
        body = body[1:]  # Ignore docstring for duplication.
    statements = sum(isinstance(n, ast.stmt) for n in _body_nodes(body))
    branches = 1
    for n in _body_nodes(body):
        if isinstance(n, (ast.If, ast.IfExp, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler)):
            branches += 1
        elif isinstance(n, ast.BoolOp):
            branches += len(n.values) - 1
        elif isinstance(n, ast.Match):
            branches += len(n.cases)
        elif isinstance(n, ast.comprehension):
            branches += 1 + len(n.ifs)
    signature = ast.dump(node.args, include_attributes=False)
    fingerprint = sha256((type(node).__name__ + signature + ast.dump(ast.Module(body=body, type_ignores=[]), include_attributes=False)).encode()).hexdigest()
    return Function(f"symbol:{file}:{node.name}:{node.lineno}", node.name, file, node.lineno,
                    module_level, bool(node.decorator_list), statements, branches, fingerprint, _is_test(file))

def _imports(tree, module, package):
    """Return syntactic module names; no claim about dynamic import binding."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name, node.lineno
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parent = module.split(".") if package else module.split(".")[:-1]
                levels_up = node.level - 1
                if not parent or levels_up >= len(parent):
                    continue
                parent = parent[:len(parent) - levels_up]
                base = ".".join([*parent, *([base] if base else [])])
            if base:
                yield base, node.lineno
                # A from-import name may itself be a submodule.
                for alias in node.names:
                    if alias.name != "*":
                        yield f"{base}.{alias.name}", node.lineno

def scan_repository(repository: Path, *, max_file_bytes=2_000_000, output_dir=None):
    root = repository.resolve()
    if not root.is_dir():
        raise ValueError("Repository must be a directory")
    if max_file_bytes < 1:
        raise ValueError("max_file_bytes must be positive")
    excluded_output = output_dir.resolve() if output_dir else None
    if excluded_output == root:
        raise ValueError("Output directory cannot be the repository root")
    files, other, skipped, errors = {}, Counter(), [], []
    def walk_error(exc):
        errors.append({"file": str(Path(exc.filename or root).relative_to(root)),
                       "reason": "directory cannot be read"})
    for current, dirs, names in os.walk(root, followlinks=False, onerror=walk_error):
        here = Path(current)
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")
                         and not (here / d).is_symlink() and (here / d).resolve() != excluded_output)
        for name in sorted(names):
            path = here / name
            rel = path.relative_to(root).as_posix()
            suffix = path.suffix.lower()
            if suffix not in OTHER_SOURCE and suffix != ".py":
                continue
            try:
                st = path.lstat()
                if not stat.S_ISREG(st.st_mode):
                    if suffix == ".py":
                        skipped.append({"file": rel, "reason": "not a regular file"})
                    continue
                if suffix in OTHER_SOURCE:
                    other[suffix] += 1
                    continue
                if st.st_size > max_file_bytes:
                    skipped.append({"file": rel, "reason": "file size limit"})
                    continue
                with path.open("rb") as stream:
                    data = stream.read(max_file_bytes + 1)
                if len(data) > max_file_bytes:
                    skipped.append({"file": rel, "reason": "file size limit"})
                    continue
                digest = sha256(data).hexdigest()
                encoding, _ = tokenize.detect_encoding(io.BytesIO(data).readline)
                tree = ast.parse(data.decode(encoding), filename=rel)
                files[rel] = (digest, tree)
            except (OSError, SyntaxError, UnicodeError, ValueError, RecursionError) as exc:
                errors.append({"file": rel, "reason": type(exc).__name__})

    nodes, edges, functions, refs, dynamic = {}, [], [], set(), []
    index = defaultdict(list)
    for file in sorted(files):
        module = _module_name(file)
        node_id = f"module:{file}"
        nodes[node_id] = Node(node_id, module or file, file, "L1", "module")
        if module:
            index[module].append(node_id)
    ambiguous = sorted(name for name, ids in index.items() if len(ids) > 1)
    unmatched = 0
    for file, (_, tree) in sorted(files.items()):
        module = _module_name(file)
        node_id = f"module:{file}"
        direct = {id(n) for n in tree.body}
        for n in ast.walk(tree):
            # Superset of possible lexical references. Names with potential uses
            # are excluded rather than generating a false removal claim.
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
                refs.add(n.id)
            elif isinstance(n, ast.Attribute):
                refs.add(n.attr)
            elif isinstance(n, ast.alias):
                refs.update(n.name.split("."))
                if n.asname:
                    refs.add(n.asname)
            elif isinstance(n, ast.Constant) and isinstance(n.value, str):
                refs.update(re.findall(r"\b\w+\b", n.value))
            if ((isinstance(n, ast.Name) and n.id in DYNAMIC_NAMES)
                    or (isinstance(n, ast.Attribute) and n.attr in DYNAMIC_NAMES)):
                dynamic.append({"file": file, "line": n.lineno})
            if isinstance(n, FUNCTIONS):
                fn = _function_facts(n, file, id(n) in direct)
                functions.append(fn)
                nodes[fn.id] = Node(fn.id, fn.name, file, f"L{fn.line}", "function",
                                    protected=not fn.module_level or fn.decorated or not fn.name.startswith("_"))
                edges.append(Edge(node_id, fn.id, "contains", "EXTRACTED", file, True, f"L{fn.line}"))
        for target, line in _imports(tree, module, Path(file).name == "__init__.py"):
            candidates = index.get(target, [])
            if len(candidates) == 1:
                if candidates[0] != node_id:
                    edges.append(Edge(node_id, candidates[0], "imports", "EXTRACTED", file, True, f"L{line}"))
            else:
                unmatched += 1
    warnings = ["Native Python AST analysis is static. Module imports are syntactic references, not observed execution.",
                "External consumers, dynamic dispatch, configuration, generated code and runtime behaviour are unverified.",
                "Standard hidden/build/vendor directories are excluded; project-specific ignore rules are not inferred."]
    if ambiguous:
        warnings.append("Ambiguous module names remain unresolved: " + ", ".join(ambiguous))
    if other:
        warnings.append("Non-Python source files are inventoried but not semantically analysed.")
    if skipped or errors:
        warnings.append("Python scan coverage is partial: one or more paths were skipped or failed to parse.")
    inventory = {"python_parsed": len(files), "unsupported_source_counts": dict(sorted(other.items())),
                 "skipped": skipped, "errors": errors, "unresolved_import_references": unmatched,
                 "ambiguous_modules": ambiguous, "dynamic_signal_count": len(dynamic),
                 "python_files": [{"path": f, "sha256": v[0]} for f, v in sorted(files.items())]}
    digest = sha256(json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    graph = Graph(nodes, edges, "mudafy-python-ast", warnings,
                  coverage="partial Python scan" if skipped or errors else "parsed discovered Python files; runtime unknown")
    return SourceSnapshot(graph, inventory, sorted(functions, key=lambda f: f.id),
                          refs, dynamic, digest)
