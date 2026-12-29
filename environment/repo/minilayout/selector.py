"""CSS selector matching and specificity calculation (baseline stub)."""

from __future__ import annotations

from minilayout.dom import Node

Specificity = tuple[int, int, int]


def compute_specificity(selector: str) -> Specificity:
    """Compute CSS specificity tuple (id_count, class_count, tag_count).

    Baseline stub: ignores #id, .class, compound selectors, and combinators.
    """
    _ = selector
    return (0, 0, 1)


def matches_selector(node: Node, selector: str) -> bool:
    """Return True if node matches selector.

    Baseline stub: only matches a single simple #id, .class, or tag selector.
    """
    token = selector.strip()
    if not token or " " in token or ">" in token:
        return False
    if token == "*":
        return True
    if token.startswith("#"):
        return node.node_id == token[1:]
    if token.startswith("."):
        return token[1:] in node.classes
    return node.tag == token.lower()
