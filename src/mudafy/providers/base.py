"""Provider contract. Language providers consume only discovered source bytes."""
from dataclasses import dataclass, field
from typing import Protocol
from ..model import Node, Edge
from ..discovery import SourceFile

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
    language: str = "python"

@dataclass
class ProviderResult:
    language: str
    nodes: dict[str, Node] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)
    functions: list[Function] = field(default_factory=list)
    reference_names: set[str] = field(default_factory=set)
    dynamic_signals: list[dict] = field(default_factory=list)
    errors: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    inventory: dict = field(default_factory=dict)

class LanguageProvider(Protocol):
    language: str
    suffixes: tuple[str, ...]
    def extract(self, files: list[SourceFile], projects: list[str]) -> ProviderResult: ...
