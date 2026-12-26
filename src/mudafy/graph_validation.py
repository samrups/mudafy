"""Fail closed on inconsistent native evidence."""
def validate_graph(graph):
    if any(key != node.id for key, node in graph.nodes.items()):
        raise ValueError("Node identity mismatch")
    for edge in graph.edges:
        if edge.source not in graph.nodes or edge.target not in graph.nodes:
            raise ValueError(f"Dangling evidence edge: {edge.source} -> {edge.target}")
        if edge.confidence not in {"EXTRACTED", "INFERRED", "AMBIGUOUS"}:
            raise ValueError("Unknown confidence tier")
        if not edge.relation or not edge.directed:
            raise ValueError("Native evidence edges require a relation and explicit direction")
