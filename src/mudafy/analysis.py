"""Deterministic graph diagnostics. No code modification or removal verdicts."""
from statistics import median
from .model import finding

# Only explicit, extracted use relations are included in directed projections.
DEPENDENCY = frozenset({"imports"})

def projection(g, relations):
    adj = {n: set() for n in g.nodes}
    for e in g.edges:
        if e.directed and e.confidence == "EXTRACTED" and e.relation in relations:
            adj[e.source].add(e.target)
    return adj

def reverse(adj):
    out = {n: set() for n in adj}
    for n, targets in adj.items():
        for t in targets:
            out[t].add(n)
    return out

def reach(adj, roots):
    seen, stack = set(), list(roots)
    while stack:
        n = stack.pop()
        if n not in seen:
            seen.add(n)
            stack.extend(adj[n] - seen)
    return seen

def components(adj):
    """Iterative Kosaraju; no recursion limit on deep dependency graphs."""
    visited, order = set(), []
    for root in sorted(adj):
        if root in visited:
            continue
        visited.add(root)
        stack = [(root, iter(sorted(adj[root])))]
        while stack:
            node, children = stack[-1]
            child = next(children, None)
            if child is None:
                order.append(node)
                stack.pop()
            elif child not in visited:
                visited.add(child)
                stack.append((child, iter(sorted(adj[child]))))
    rev = reverse(adj)
    visited.clear()
    for root in reversed(order):
        if root not in visited:
            group = set()
            stack = [root]
            while stack:
                node = stack.pop()
                if node not in visited:
                    visited.add(node)
                    group.add(node)
                    stack.extend(rev[node] - visited)
            yield group

def diagnose(g, *, fan_threshold=8, imbalance_ratio=3.0):
    if fan_threshold < 1 or imbalance_ratio <= 1:
        raise ValueError("fan threshold must be >= 1; imbalance ratio must be > 1")
    findings, unavailable = [], {}
    dep = projection(g, DEPENDENCY)
    incoming = reverse(dep)
    eligible = {n for n, node in g.nodes.items() if node.kind == "module" and node.language in {"python","unknown"} and not node.protected and not node.external}
    known_edges = any(e.directed and e.confidence == "EXTRACTED" and e.relation in DEPENDENCY for e in g.edges)
    if not known_edges:
        for key in ("MURA-001", "MURI-001", "MURI-002", "MURI-003"):
            unavailable[key] = "Requires resolved internal Python import relationships."
    else:
        population = sorted(eligible)
        counts = [len(dep[n]) + len(incoming[n]) for n in population]
        reference = median(counts) if counts else 0
        if len(counts) < 4 or reference <= 0:
            unavailable["MURA-001"] = "Requires at least four comparable nodes and positive median degree."
        else:
            for n in population:
                degree = len(dep[n]) + len(incoming[n])
                if degree >= fan_threshold and degree >= reference * imbalance_ratio:
                    findings.append(finding("mura", "MURA-001", [n],
                        "Dependency degree exceeds configured comparison threshold.",
                        "Possible uneven responsibility distribution.",
                        {"degree": degree, "median_degree": reference,
                         "population": len(counts), "ratio_threshold": imbalance_ratio},
                        ("Node roles may differ; central components may legitimately have higher degree.",)))
        for n in population:
            for code, peers, label in (("MURI-001", incoming[n], "fan-in"),
                                       ("MURI-002", dep[n], "fan-out")):
                if len(peers) >= fan_threshold:
                    findings.append(finding("muri", code, [n],
                        f"Recorded {label} is {len(peers)}.",
                        "Possible change or maintenance burden.",
                        {"count": len(peers), "threshold": fan_threshold, "dependencies": sorted(peers)},
                        ("High coupling does not establish actual workload or maintenance cost.",)))
        for group in components(dep):
            if (len(group) > 1 or any(n in dep[n] for n in group)) and group & eligible:
                findings.append(finding("muri", "MURI-003", group,
                    "Directed internal import cycle recorded.",
                    "Possible coupled changes or ownership burden.",
                    {"member_count": len(group), "relations": "resolved internal import references"},
                    ("Some cycles are intentional; build and runtime impact require investigation.",)))
    return sorted(findings, key=lambda f: (f.principle, f.detector, f.id)), unavailable
