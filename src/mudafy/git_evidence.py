"""Read-only Git history provider; filenames and counts, not inferred defects."""
from collections import Counter
import subprocess
from pathlib import Path

def churn(repository: Path, max_commits: int = 100):
    if not 1 <= max_commits <= 10000:
        raise ValueError("max commits must be between 1 and 10000")
    # Use only fixed arguments, never shell commands supplied by a graph.
    # Separate commit headers and filename output robustly: query commit IDs and
    # then each commit's changed paths with NUL separators.
    revs = subprocess.run(["git", "-C", str(repository), "rev-list", "--no-merges",
                           f"--max-count={max_commits}", "HEAD"], capture_output=True,
                          text=True, check=True, timeout=30).stdout.splitlines()
    counts = Counter()
    for rev in revs:
        data = subprocess.run(["git", "-C", str(repository), "diff-tree", "--root", "--no-commit-id",
                               "--no-renames", "--name-only", "-r", "-z", rev, "--"],
                              capture_output=True, check=True, timeout=30).stdout
        files = {p.decode("utf-8", errors="surrogateescape") for p in data.split(b"\0") if p}
        counts.update(files)
    return {"provider": "git", "commit_count": len(revs), "head": revs[0] if revs else None,
            "changed_files": dict(sorted(counts.items())),
            "qualification": "Counts of non-merge commits touching files; not defect counts or effort."}
