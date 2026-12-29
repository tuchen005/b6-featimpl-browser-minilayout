"""W3C CSS Flexbox layout solver (baseline stub)."""

from __future__ import annotations

from minilayout.dom import (
    ChildLayoutFn,
    ComputedStyle,
    LayoutBox,
    LayoutConstraint,
    Node,
    StyleLookupFn,
    layout_block_box,
)


def layout_flex_container(
    node: Node,
    style: ComputedStyle,
    constraint: LayoutConstraint,
    get_style: StyleLookupFn,
    layout_child: ChildLayoutFn,
) -> LayoutBox:
    """Lay out a display:flex container and its flex items.

    Baseline stub: falls back to normal block stacking without flex sizing or alignment.
    """
    _ = get_style
    return layout_block_box(node, style, constraint, layout_child)
