"""Shared bounded source discovery. Never follows repository symlinks."""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
import stat

SKIP_DIRS = frozenset({
    ".git", ".hg", ".svn", ".venv", "venv", "node_modules", "__pycache__",
    ".pytest_cache", ".mypy_cache", ".ruff_cache", "build", "dist", "mudafy-out",
    "bin", "obj",
})
SOURCE_SUFFIXES = frozenset({
    ".py", ".cs", ".fs", ".vb", ".js", ".jsx", ".ts", ".tsx", ".java", ".kt",
    ".go", ".rs", ".c", ".cpp", ".h", ".hpp", ".rb", ".php", ".swift",
    ".razor", ".cshtml", ".xaml",
})

@dataclass(frozen=True)
class SourceFile:
    path: str
    suffix: str
    data: bytes
    sha256: str

@dataclass
class Discovery:
    files: list[SourceFile]
    projects: list[str]
    unsupported: dict
    skipped: list[dict]
    errors: list[dict]

def discover(repository: Path, supported, *, max_file_bytes=2_000_000, output_dir=None):
    root = repository.resolve()
    if not root.is_dir():
        raise ValueError("Repository must be a directory")
    if max_file_bytes < 1:
        raise ValueError("max_file_bytes must be positive")
    excluded_output = output_dir.resolve() if output_dir else None
    if excluded_output == root:
        raise ValueError("Output directory cannot be the repository root")
    files, projects, other, skipped, errors = [], [], Counter(), [], []
    def walk_error(exc):
        errors.append({"file": str(Path(exc.filename or root).relative_to(root)),
                       "reason": "directory cannot be read"})
    for current, dirs, names in os.walk(root, followlinks=False, onerror=walk_error):
        here = Path(current)
        dirs[:] = sorted(d for d in dirs if d.lower() not in SKIP_DIRS and not d.startswith(".")
                         and not (here / d).is_symlink() and (here / d).resolve() != excluded_output)
        for name in sorted(names):
            path = here / name
            rel = path.relative_to(root).as_posix()
            suffix = path.suffix.lower()
            if suffix == ".json" and not (name.lower() == "appsettings.json" or name.lower().startswith("appsettings.")):
                continue
            if suffix not in SOURCE_SUFFIXES and suffix not in supported and suffix != ".csproj":
                continue
            try:
                st = path.lstat()
                if not stat.S_ISREG(st.st_mode):
                    if suffix in supported:
                        skipped.append({"file": rel, "reason": "not a regular file"})
                    continue
                if suffix == ".csproj":
                    projects.append(rel)
                    if suffix not in supported:
                        continue
                if suffix not in supported:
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
                files.append(SourceFile(rel, suffix, data, sha256(data).hexdigest()))
            except OSError as exc:
                errors.append({"file": rel, "reason": type(exc).__name__})
    return Discovery(sorted(files, key=lambda f:f.path), sorted(projects),
                     dict(sorted(other.items())), skipped, errors)
