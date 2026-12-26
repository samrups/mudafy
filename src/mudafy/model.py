"""Canonical input and output contracts. Unknown is never zero."""
from dataclasses import dataclass, field, asdict
from hashlib import sha256
import json

@dataclass(frozen=True)
class Node:
    id: str
    label: str
    file: str = ""
    location: str | None = None
    kind: str = "unknown"
    external: bool = False
    protected: bool = False
    language: str = "unknown"
    metadata: dict = field(default_factory=dict)

@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    relation: str
    confidence: str
    file: str = ""
    directed: bool = False
    location: str | None = None

@dataclass
class Graph:
    nodes: dict[str, Node]
    edges: list[Edge]
    provider: str
    warnings: list[str] = field(default_factory=list)
    coverage: str = "unknown"

@dataclass(frozen=True)
class Finding:
    id: str
    principle: str
    detector: str
    subject: tuple[str, ...]
    observation: str
    hypothesis: str
    evidence: dict
    counter_evidence: tuple[str, ...]
    status: str = "hypothesis"
    action: str = "investigate"

    def to_dict(self):
        return asdict(self)

def finding(principle, detector, subjects, observation, hypothesis, evidence, counter=()):
    subjects = tuple(sorted(set(subjects)))
    key = json.dumps([detector, subjects], separators=(",", ":"))
    uid = f"{detector}-{sha256(key.encode()).hexdigest()[:12]}"
    return Finding(uid, principle, detector, subjects, observation, hypothesis,
                   evidence, tuple(counter))
