"""C# graph-based investigation signals, separate from confirmed import relations."""
from statistics import median
from .analysis import reverse, components
from .model import finding

def diagnose_csharp(graph, *, fan_threshold=8, imbalance_ratio=3.0):
    nodes = {n.id:n for n in graph.nodes.values() if n.language=="csharp" and n.kind=="type" and not n.metadata.get("generated")}
    if not nodes:
        return [], {}
    adj = {nid:set() for nid in nodes}
    for e in graph.edges:
        if e.confidence!="INFERRED" or not e.directed:
            continue
        if e.relation in {"inherits","implements"}:
            source,target=e.source,e.target
        elif e.relation in {"calls","extension_call_candidate"}:
            source=graph.nodes[e.source].metadata.get("owner")
            target=graph.nodes[e.target].metadata.get("owner")
        elif e.relation=="creates":
            source=graph.nodes[e.source].metadata.get("owner")
            target=e.target
        else:
            continue  # dispatch is not a static dependency direction
        if source in nodes and target in nodes and source!=target:
            adj[source].add(target)
    if not any(adj.values()):
        return [], {code:"No constrained C# type/call dependency candidates; coverage is incomplete." for code in ("MURA-003","MURI-005","MURI-006")}
    findings,unavailable=[],{}
    rev=reverse(adj)
    degrees={i:len(adj[i])+len(rev[i]) for i in adj}
    med=median(degrees.values())
    counter=("Counts reflect only inferred source relationships, not compiler bindings or runtime load; unresolved edges may change the result.",)
    if len(nodes)<4 or med<=0:
        unavailable["MURA-003"]="Requires at least four comparable C# types and a positive median candidate degree."
    for i in sorted(nodes):
        if "MURA-003" not in unavailable and degrees[i]>=fan_threshold and degrees[i]>=med*imbalance_ratio:
            findings.append(finding("mura","MURA-003",[i],
                "C# candidate dependency degree exceeds its cohort threshold.",
                "Investigate uneven responsibility distribution.",
                {"degree":degrees[i],"median":med,"threshold":fan_threshold,"confidence":"INFERRED"},counter))
        if len(adj[i])>=fan_threshold:
            findings.append(finding("muri","MURI-005",[i],
                "C# type has high inferred outgoing dependency count.",
                "Investigate maintenance coupling.",
                {"count":len(adj[i]),"threshold":fan_threshold,"dependencies":sorted(adj[i]),"confidence":"INFERRED"},counter))
    for group in components(adj):
        if len(group)>1:
            findings.append(finding("muri","MURI-006",group,
                "Cycle exists in the inferred C# type-dependency projection.",
                "Investigate whether the coupled dependencies add maintenance burden.",
                {"types":len(group),"confidence":"INFERRED"},counter))
    return findings,unavailable
