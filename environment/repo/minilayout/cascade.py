"""CSS cascade resolution, specificity ordering, and inheritance (baseline stub)."""

from __future__ import annotations

from collections.abc import Sequence

from minilayout.dom import (
    ComputedStyle,
    Node,
    Rule,
    apply_declaration,
    ensure_tree_links,
    parse_declarations,
)
from minilayout.selector import matches_selector

INHERITED_PROPERTIES: frozenset[str] = frozenset({"color", "font-size"})


def compute_style(
    node: Node,
    rules: Sequence[Rule],
    parent_style: ComputedStyle | None = None,
) -> ComputedStyle:
    """Resolve ComputedStyle for a single DOM node.

    Baseline stub: uses naive first-matching rule, ignores specificity ordering,
    does not inherit color/font-size, and applies inline styles before rules.
    """
    _ = parent_style
    style = ComputedStyle()
    if node.inline_style:
        for decl in parse_declarations(node.inline_style):
            apply_declaration(style, decl.prop, decl.value)
    for rule in rules:
        if matches_selector(node, rule.selector):
            for decl in rule.declarations:
                apply_declaration(style, decl.prop, decl.value)
            break
    return style


def compute_styles_tree(root: Node, rules: Sequence[Rule]) -> dict[str, ComputedStyle]:
    """Compute styles for all nodes in the DOM tree keyed by node.uid."""
    ensure_tree_links(root)
    result: dict[str, ComputedStyle] = {}

    def walk(node: Node, parent_style: ComputedStyle | None) -> None:
        resolved = compute_style(node, rules, parent_style)
        result[node.uid] = resolved
        for child in node.children:
            walk(child, resolved)

    walk(root, None)
    return result
