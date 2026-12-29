"""MiniLayoutEngine: lightweight deterministic CSS cascade, Flexbox, and incremental layout engine."""

from __future__ import annotations

from minilayout.cascade import INHERITED_PROPERTIES, compute_style, compute_styles_tree
from minilayout.dirty_tree import RelayoutEngine
from minilayout.dom import (
    ChildLayoutFn,
    ComputedStyle,
    Declaration,
    LayoutBox,
    LayoutConstraint,
    LayoutStats,
    Node,
    Rule,
    StyleLookupFn,
    apply_declaration,
    clamp_dimension,
    ensure_tree_links,
    layout_block_box,
    layout_document,
    parse_css,
    parse_declarations,
    parse_html,
)
from minilayout.flex_layout import layout_flex_container
from minilayout.selector import Specificity, compute_specificity, matches_selector

__all__ = [
    "INHERITED_PROPERTIES",
    "ChildLayoutFn",
    "ComputedStyle",
    "Declaration",
    "LayoutBox",
    "LayoutConstraint",
    "LayoutStats",
    "Node",
    "RelayoutEngine",
    "Rule",
    "Specificity",
    "StyleLookupFn",
    "apply_declaration",
    "clamp_dimension",
    "compute_specificity",
    "compute_style",
    "compute_styles_tree",
    "ensure_tree_links",
    "layout_block_box",
    "layout_document",
    "layout_flex_container",
    "matches_selector",
    "parse_css",
    "parse_declarations",
    "parse_html",
]
