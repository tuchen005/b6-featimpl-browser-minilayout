"""Incremental dirty-subtree relayout engine (baseline stub)."""

from __future__ import annotations

from collections.abc import Sequence

from minilayout.cascade import compute_style
from minilayout.dom import (
    ComputedStyle,
    LayoutBox,
    LayoutConstraint,
    LayoutStats,
    Node,
    Rule,
    ensure_tree_links,
    layout_block_box,
)
from minilayout.flex_layout import layout_flex_container


class RelayoutEngine:
    """Maintains layout state across incremental DOM/style mutations.

    Baseline stub: always re-lays out every node in the entire tree on every call.
    """

    def __init__(
        self,
        root: Node,
        rules: Sequence[Rule],
        viewport_w: float,
        viewport_h: float,
    ) -> None:
        self.root = root
        self.rules = list(rules)
        self.viewport_w = float(viewport_w)
        self.viewport_h = float(viewport_h)
        ensure_tree_links(self.root)

    def mark_dirty(self, node: Node, *, subtree: bool = False) -> None:
        """Mark a node (and optionally its subtree) dirty for the next relayout."""
        _ = (node, subtree)

    def set_inline_style(self, node: Node, inline_style: str) -> None:
        """Update a node's inline style and schedule minimal dirty relayout."""
        node.inline_style = inline_style
        self.mark_dirty(node, subtree=False)

    def update_viewport(self, viewport_w: float, viewport_h: float) -> None:
        """Update viewport dimensions and invalidate layout as needed."""
        self.viewport_w = float(viewport_w)
        self.viewport_h = float(viewport_h)

    def update_rules(self, rules: Sequence[Rule]) -> None:
        """Replace active stylesheet rules and invalidate layout."""
        self.rules = list(rules)

    def layout(self) -> tuple[LayoutBox, LayoutStats]:
        """Compute document layout and return (root_box, LayoutStats)."""
        ensure_tree_links(self.root)
        visited: list[str] = []
        styles: dict[int, ComputedStyle] = {}

        def get_style(node: Node) -> ComputedStyle:
            nid = id(node)
            if nid not in styles:
                parent_style = styles.get(id(node.parent)) if node.parent is not None else None
                styles[nid] = compute_style(node, self.rules, parent_style)
            return styles[nid]

        def layout_node(node: Node, constraint: LayoutConstraint) -> LayoutBox:
            visited.append(node.node_id or node.uid)
            style = get_style(node)
            if style.display == "none":
                return LayoutBox(
                    node=node,
                    style=style,
                    x=constraint.origin_x + style.margin_left,
                    y=constraint.origin_y + style.margin_top,
                    width=0.0,
                    height=0.0,
                )
            if style.display == "flex":
                return layout_flex_container(node, style, constraint, get_style, layout_node)
            return layout_block_box(node, style, constraint, layout_node)

        root_constraint = LayoutConstraint(avail_w=self.viewport_w, avail_h=self.viewport_h)
        root_box = layout_node(self.root, root_constraint)
        stats = LayoutStats(
            nodes_visited=len(visited),
            reused_subtrees=0,
            visited_ids=tuple(visited),
        )
        return root_box, stats
