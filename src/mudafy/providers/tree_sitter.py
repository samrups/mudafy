"""Reusable Tree-sitter parser driver; parsers receive bytes, never execute code."""
from tree_sitter import Language, Parser

class TreeSitterEngine:
    def __init__(self, grammar):
        self._parser = Parser(Language(grammar.language()))

    def parse(self, data):
        # Most repositories are UTF-8; handle common BOMs without guessing encodings.
        if data.startswith((b"\xff\xfe", b"\xfe\xff")):
            data = data.decode("utf-16").encode("utf-8")
        else:
            data = data.decode("utf-8-sig").encode("utf-8")
        return self._parser.parse(data)

def walk(node, *, stop=frozenset()):
    stack = [node]
    while stack:
        item = stack.pop()
        yield item
        if item.type not in stop:
            stack.extend(reversed(item.named_children))

def text(node):
    return node.text.decode("utf-8") if node is not None else ""

def field(node, name):
    return node.child_by_field_name(name)

def line(node):
    return node.start_point.row + 1
