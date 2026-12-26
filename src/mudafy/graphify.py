"""Graphify v8 node-link JSON adapter; strict validation, conservative direction."""
import json
from pathlib import Path
from .model import Graph, Node, Edge

def _string(value, context):
    if not isinstance(value, str) or not value:
        raise ValueError(f"{context} must be a non-empty string")
    return value

def load_graph(path: Path) -> Graph:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not isinstance(raw.get("nodes"), list):
        raise ValueError("Expected a node-link object with a nodes array")
    links = raw.get("edges", raw.get("links"))
    if not isinstance(links, list):
        raise ValueError("Expected an edges or links array")
    if "edges" in raw and "links" in raw and raw["edges"] != raw["links"]:
        raise ValueError("Conflicting edges and links arrays")
    if "directed" in raw and not isinstance(raw["directed"], bool):
        raise ValueError("directed must be boolean")
    directed = raw.get("directed") is True
    nodes = {}
    for n in raw["nodes"]:
        if not isinstance(n, dict):
            raise ValueError("Node must be an object")
        ident = _string(n.get("id"), "node id")
        if ident in nodes:
            raise ValueError(f"Duplicate node id: {ident}")
        external = n.get("external") is True or n.get("type") == "external"
        kind = str(n.get("kind") or n.get("type") or n.get("file_type") or "unknown")
        file_type = n.get("file_type")
        protected = external or n.get("protected") is True or n.get("public") is True
        protected |= file_type in ("document", "paper", "image", "rationale", "concept")
        nodes[ident] = Node(ident, str(n.get("label", ident)), str(n.get("source_file") or ""),
                            n.get("source_location"), kind, external, protected)
    edges = []
    for e in links:
        if not isinstance(e, dict):
            raise ValueError("Edge must be an object")
        source = _string(e.get("source"), "edge source")
        target = _string(e.get("target"), "edge target")
        if source not in nodes or target not in nodes:
            raise ValueError(f"Dangling edge: {source} -> {target}")
        relation = _string(e.get("relation"), "edge relation").lower()
        confidence = str(e.get("confidence", "AMBIGUOUS")).upper()
        if confidence not in {"EXTRACTED", "INFERRED", "AMBIGUOUS"}:
            confidence = "AMBIGUOUS"
        edges.append(Edge(source, target, relation, confidence,
                          str(e.get("source_file") or ""), directed, e.get("source_location")))
    warnings = ["Graphify input is a snapshot; freshness and extraction completeness are unverified.",
                "External consumers, dynamic dispatch and runtime usage are not established."]
    if not directed:
        warnings.append("Undirected or unspecified graph: directed analyses are unavailable.")
    return Graph(nodes, edges, "graphify-node-link", warnings)
