"""Deterministic graph diagnostics. No code modification or removal verdicts."""
from statistics import median
from .model import finding

# Only explicit, extracted use relations are included in directed projections.
EXECUTION = frozenset({"calls", "invokes"})
DEPENDENCY = EXECUTION | {"imports", "inherits", "implements", "depends_on", "uses"}
SYMBOL_KINDS = frozenset({"function", "method", "class", "symbol", "procedure", "constructor"})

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
    exe = projection(g, EXECUTION)
    incoming = reverse(dep)
    eligible = {n for n, node in g.nodes.items() if not node.protected and not node.external}
    known_edges = any(e.directed and e.confidence == "EXTRACTED" and e.relation in DEPENDENCY for e in g.edges)
    executable_edges = any(e.directed and e.confidence == "EXTRACTED" and e.relation in EXECUTION for e in g.edges)
    roots = set(g.roots)
    if roots - set(g.nodes):
        raise ValueError(f"Unknown root IDs: {sorted(roots - set(g.nodes))}")
    roots |= {n for n, node in g.nodes.items() if node.protected}
    if not g.roots or not executable_edges:
        unavailable["MUDA-001"] = "Requires explicitly declared entry points and extracted directed call edges."
    else:
        visited = reach(exe, roots)
        # Treat uncertain and non-execution relationships conservatively:
        # nodes with such edges are not emitted as unreachable symbols.
        uncertain = {x for e in g.edges if e.confidence != "EXTRACTED" or not e.directed
                     or e.relation not in EXECUTION for x in (e.source, e.target)}
        uncertain = reach(exe, uncertain)
        for n in sorted(eligible - visited - uncertain):
            if g.nodes[n].kind.lower() not in SYMBOL_KINDS:
                continue
            findings.append(finding("muda", "MUDA-001", [n],
                "Symbol not reachable from declared entry points in extracted call projection.",
                "Potential unused symbol; absence of recorded calls is not proof of non-use.",
                {"declared_roots": sorted(g.roots), "root_coverage": g.coverage,
                 "runtime_usage": "unknown", "source_file": g.nodes[n].file},
                ("Dynamic invocation, external APIs and incomplete extraction could explain missing reachability.",)))
    if not known_edges:
        for key in ("MURA-001", "MURI-001", "MURI-002", "MURI-003"):
            unavailable[key] = "Requires extracted directed dependency relationships."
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
                    "Directed dependency cycle recorded.",
                    "Possible coupled changes or ownership burden.",
                    {"member_count": len(group), "relations": "extracted directed dependencies"},
                    ("Some cycles are intentional; build and runtime impact require investigation.",)))
    return sorted(findings, key=lambda f: (f.principle, f.detector, f.id)), unavailable
