"""Correlate independent observations; do not infer causality."""
from collections import defaultdict

def correlate(graph, findings, history):
    if history is None:
        return []
    by_file = defaultdict(list)
    for f in findings:
        if f.principle not in {"mura", "muri"}:
            continue
        for file in {graph.nodes[n].file for n in f.subject if n in graph.nodes} - {""}:
            by_file[file].append(f)
    counts = history["changed_files"]
    return [{"source_file": file, "change_commits": counts[file],
             "observations": sorted(f.id for f in related),
             "hypothesis": "Structural observations and recent changes coexist; investigate whether they contribute to maintenance burden.",
             "counter_evidence": ["Feature growth or central responsibility may explain churn.",
                                  "The graph snapshot may not align with Git HEAD."],
             "status": "hypothesis", "causality": "unestablished"}
            for file, related in sorted(by_file.items()) if counts.get(file, 0) >= 2]
