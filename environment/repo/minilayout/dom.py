"""DOM structures, deterministic HTML/CSS parsers, box model helpers, and block-flow layout.

Box model contract (border-box sizing):
- All explicit lengths (`width`, `height`, `min-*`, `max-*`, `flex-basis`) refer to border-box
  dimensions (content + padding; borders are 0 in MiniLayoutEngine).
- `LayoutBox.x` and `LayoutBox.y` are the top-left border-box coordinates in viewport space.
- Margins offset a box outside its border box; padding insets child boxes inside its border box.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from html.parser import HTMLParser

_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_RULE_RE = re.compile(r"([^{]+)\{([^}]*)\}")
_VOID_TAGS = frozenset({"br", "hr", "img", "input", "meta", "link"})


@dataclass(frozen=True)
class Declaration:
    """Single parsed CSS property-value declaration."""

    prop: str
    value: str


@dataclass(frozen=True)
class Rule:
    """Single CSS rule with selector, declarations, and 0-based source order."""

    selector: str
    declarations: tuple[Declaration, ...]
    order: int


@dataclass
class Node:
    """DOM element node with tag, id, classes, inline style, text, and child links."""

    tag: str
    node_id: str = ""
    classes: tuple[str, ...] = ()
    inline_style: str = ""
    text: str = ""
    children: list[Node] = field(default_factory=list)
    parent: Node | None = field(default=None, repr=False, compare=False)
    uid: str = ""

    def append_child(self, child: Node) -> Node:
        """Attach a child node and link its parent reference."""
        child.parent = self
        self.children.append(child)
        return child

    def iter_preorder(self) -> Iterator[Node]:
        """Yield this node followed by all descendants in preorder traversal."""
        yield self
        for child in self.children:
            yield from child.iter_preorder()


@dataclass
class ComputedStyle:
    """Resolved CSS properties for a DOM node."""

    display: str = "block"
    width: float | None = None
    height: float | None = None
    min_width: float = 0.0
    max_width: float | None = None
    min_height: float = 0.0
    max_height: float | None = None
    margin_top: float = 0.0
    margin_right: float = 0.0
    margin_bottom: float = 0.0
    margin_left: float = 0.0
    padding_top: float = 0.0
    padding_right: float = 0.0
    padding_bottom: float = 0.0
    padding_left: float = 0.0
    color: str = "#000000"
    font_size: float = 16.0
    flex_direction: str = "row"
    flex_wrap: str = "nowrap"
    justify_content: str = "flex-start"
    align_items: str = "stretch"
    row_gap: float = 0.0
    column_gap: float = 0.0
    flex_grow: float = 0.0
    flex_shrink: float = 1.0
    flex_basis: float | None = None

    @classmethod
    def copy_inherited(cls, parent: ComputedStyle | None) -> ComputedStyle:
        """Create a default ComputedStyle inheriting color and font_size from parent."""
        if parent is None:
            return cls()
        return cls(color=parent.color, font_size=parent.font_size)


@dataclass(frozen=True)
class LayoutConstraint:
    """Available space, origin, and optional forced border-box dimensions for a layout pass."""

    avail_w: float
    avail_h: float
    origin_x: float = 0.0
    origin_y: float = 0.0
    forced_w: float | None = None
    forced_h: float | None = None


@dataclass
class LayoutBox:
    """Computed geometric border box and child boxes for a DOM node."""

    node: Node
    style: ComputedStyle
    x: float = 0.0
    y: float = 0.0
    width: float = 0.0
    height: float = 0.0
    children: list[LayoutBox] = field(default_factory=list)

    def find_by_id(self, node_id: str) -> LayoutBox | None:
        """Return the first descendant (or self) matching node_id."""
        if self.node.node_id == node_id:
            return self
        for child in self.children:
            found = child.find_by_id(node_id)
            if found is not None:
                return found
        return None

    def find_all_by_class(self, class_name: str) -> list[LayoutBox]:
        """Return all boxes in this subtree containing class_name."""
        out: list[LayoutBox] = []
        if class_name in self.node.classes:
            out.append(self)
        for child in self.children:
            out.extend(child.find_all_by_class(class_name))
        return out

    def shifted(self, dx: float, dy: float) -> LayoutBox:
        """Return a new LayoutBox subtree translated by (dx, dy)."""
        return LayoutBox(
            node=self.node,
            style=self.style,
            x=self.x + dx,
            y=self.y + dy,
            width=self.width,
            height=self.height,
            children=[child.shifted(dx, dy) for child in self.children],
        )


@dataclass(frozen=True)
class LayoutStats:
    """Diagnostic counters returned by a layout or incremental relayout pass."""

    nodes_visited: int = 0
    reused_subtrees: int = 0
    visited_ids: tuple[str, ...] = ()


ChildLayoutFn = Callable[[Node, LayoutConstraint], LayoutBox]
StyleLookupFn = Callable[[Node], ComputedStyle]


def ensure_tree_links(root: Node) -> None:
    """Ensure every node under root has valid parent pointers and deterministic uids."""
    counter = 0

    def walk(node: Node, parent: Node | None) -> None:
        nonlocal counter
        node.parent = parent
        if not node.uid:
            node.uid = f"n{counter}"
        counter += 1
        for child in node.children:
            walk(child, node)

    walk(root, None)


def clamp_dimension(val: float, min_val: float, max_val: float | None) -> float:
    """Clamp a length value to [min_val, max_val] (with optional upper bound)."""
    upper = min(val, max_val) if max_val is not None else val
    return max(min_val, upper)


def parse_declarations(raw: str) -> tuple[Declaration, ...]:
    """Parse a semicolon-delimited CSS declaration block into Declaration tuples."""
    items: list[Declaration] = []
    for chunk in raw.split(";"):
        piece = chunk.strip()
        if not piece or ":" not in piece:
            continue
        prop, val = piece.split(":", 1)
        clean_prop = prop.strip().lower()
        clean_val = val.strip()
        if clean_prop and clean_val:
            items.append(Declaration(prop=clean_prop, value=clean_val))
    return tuple(items)


def parse_css(css_text: str) -> list[Rule]:
    """Parse stylesheet text into ordered Rule instances."""
    stripped = _COMMENT_RE.sub("", css_text)
    rules: list[Rule] = []
    order = 0
    for match in _RULE_RE.finditer(stripped):
        selectors_raw = match.group(1).strip()
        decls = parse_declarations(match.group(2))
        if not decls:
            continue
        for sel in selectors_raw.split(","):
            clean_sel = " ".join(sel.strip().split())
            if clean_sel:
                rules.append(Rule(selector=clean_sel, declarations=decls, order=order))
                order += 1
    return rules


class _MiniHTMLBuilder(HTMLParser):
    """Minimal deterministic HTML parser producing a Node tree."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.roots: list[Node] = []
        self.stack: list[Node] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        classes = tuple(tok for tok in attr_map.get("class", "").split() if tok)
        node = Node(
            tag=tag.lower(),
            node_id=attr_map.get("id", "").strip(),
            classes=classes,
            inline_style=attr_map.get("style", "").strip(),
        )
        if self.stack:
            self.stack[-1].append_child(node)
        else:
            self.roots.append(node)
        if node.tag not in _VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if self.stack and self.stack[-1].tag == tag.lower():
            self.stack.pop()

    def handle_endtag(self, tag: str) -> None:
        target = tag.lower()
        for idx in range(len(self.stack) - 1, -1, -1):
            if self.stack[idx].tag == target:
                del self.stack[idx:]
                break

    def handle_data(self, data: str) -> None:
        if self.stack and data.strip():
            existing = self.stack[-1].text
            piece = data.strip()
            self.stack[-1].text = f"{existing} {piece}".strip() if existing else piece


def parse_html(html_text: str) -> Node:
    """Parse HTML markup into a linked Node tree with deterministic uids."""
    parser = _MiniHTMLBuilder()
    parser.feed(html_text)
    parser.close()
    if not parser.roots:
        root = Node(tag="div")
    elif len(parser.roots) == 1:
        root = parser.roots[0]
    else:
        root = Node(tag="div")
        for child in parser.roots:
            root.append_child(child)
    ensure_tree_links(root)
    return root


def _parse_px(raw: str) -> float | None:
    token = raw.strip().lower()
    if token in ("auto", "none", ""):
        return None
    if token.endswith("px"):
        token = token[:-2].strip()
    try:
        return float(token)
    except ValueError:
        return None


def _parse_box_edges(raw: str) -> tuple[float, float, float, float] | None:
    parts = [_parse_px(tok) for tok in raw.split()]
    vals = [v for v in parts if v is not None]
    if len(vals) == 1:
        return (vals[0], vals[0], vals[0], vals[0])
    if len(vals) == 2:
        return (vals[0], vals[1], vals[0], vals[1])
    if len(vals) == 3:
        return (vals[0], vals[1], vals[2], vals[1])
    if len(vals) >= 4:
        return (vals[0], vals[1], vals[2], vals[3])
    return None


def _apply_box_dimensions(style: ComputedStyle, prop: str, value: str) -> bool:
    opt_fields = {
        "width": "width",
        "height": "height",
        "max-width": "max_width",
        "max-height": "max_height",
        "flex-basis": "flex_basis",
    }
    if prop in opt_fields:
        setattr(style, opt_fields[prop], _parse_px(value))
        return True
    req_fields = {
        "min-width": "min_width",
        "min-height": "min_height",
        "margin-top": "margin_top",
        "margin-right": "margin_right",
        "margin-bottom": "margin_bottom",
        "margin-left": "margin_left",
        "padding-top": "padding_top",
        "padding-right": "padding_right",
        "padding-bottom": "padding_bottom",
        "padding-left": "padding_left",
        "row-gap": "row_gap",
        "column-gap": "column_gap",
    }
    if prop in req_fields:
        num = _parse_px(value)
        if num is not None:
            setattr(style, req_fields[prop], num)
        return True
    return False


def _apply_gap_shorthand(style: ComputedStyle, value: str) -> None:
    nums = [v for v in (_parse_px(tok) for tok in value.split()) if v is not None]
    if len(nums) == 1:
        style.row_gap = nums[0]
        style.column_gap = nums[0]
    elif len(nums) >= 2:
        style.row_gap = nums[0]
        style.column_gap = nums[1]


def _apply_shorthands(style: ComputedStyle, prop: str, value: str) -> bool:
    if prop == "margin":
        edges = _parse_box_edges(value)
        if edges is not None:
            style.margin_top, style.margin_right, style.margin_bottom, style.margin_left = edges
        return True
    if prop == "padding":
        edges = _parse_box_edges(value)
        if edges is not None:
            style.padding_top, style.padding_right, style.padding_bottom, style.padding_left = edges
        return True
    if prop == "gap":
        _apply_gap_shorthand(style, value)
        return True
    return False


def _apply_flex_shorthand(style: ComputedStyle, value: str) -> None:
    low = value.strip().lower()
    if low == "none":
        style.flex_grow = 0.0
        style.flex_shrink = 0.0
        style.flex_basis = None
        return
    parts = low.split()
    if len(parts) == 1:
        num = _parse_px(parts[0])
        if num is not None:
            style.flex_grow = num
            style.flex_shrink = 1.0
            style.flex_basis = 0.0
        return
    if len(parts) >= 2:
        grow = _parse_px(parts[0])
        shrink = _parse_px(parts[1])
        if grow is not None:
            style.flex_grow = grow
        if shrink is not None:
            style.flex_shrink = shrink
        if len(parts) >= 3:
            style.flex_basis = _parse_px(parts[2])


def _apply_enum_or_flex_prop(style: ComputedStyle, prop: str, value: str) -> bool:
    low = value.strip().lower()
    enum_fields = {
        "display": "display",
        "flex-direction": "flex_direction",
        "flex-wrap": "flex_wrap",
        "justify-content": "justify_content",
        "align-items": "align_items",
    }
    if prop in enum_fields:
        setattr(style, enum_fields[prop], low)
        return True
    if prop == "flex-grow":
        num = _parse_px(low)
        if num is not None:
            style.flex_grow = max(0.0, num)
        return True
    if prop == "flex-shrink":
        num = _parse_px(low)
        if num is not None:
            style.flex_shrink = max(0.0, num)
        return True
    if prop == "flex":
        _apply_flex_shorthand(style, low)
        return True
    return False


def _apply_inherited_prop(
    style: ComputedStyle,
    prop: str,
    value: str,
    parent_style: ComputedStyle | None,
) -> None:
    if prop == "color":
        if value.lower() == "inherit":
            style.color = parent_style.color if parent_style is not None else "#000000"
        else:
            style.color = value
        return
    if prop == "font-size":
        if value.lower() == "inherit":
            style.font_size = parent_style.font_size if parent_style is not None else 16.0
        else:
            num = _parse_px(value)
            if num is not None:
                style.font_size = max(0.0, num)


def apply_declaration(
    style: ComputedStyle,
    prop: str,
    value: str,
    parent_style: ComputedStyle | None = None,
) -> None:
    """Apply a single CSS declaration to a mutable ComputedStyle object."""
    clean_prop = prop.strip().lower()
    clean_val = value.strip()
    if _apply_box_dimensions(style, clean_prop, clean_val):
        return
    if _apply_shorthands(style, clean_prop, clean_val):
        return
    if _apply_enum_or_flex_prop(style, clean_prop, clean_val):
        return
    _apply_inherited_prop(style, clean_prop, clean_val, parent_style)


def _resolve_block_width(style: ComputedStyle, constraint: LayoutConstraint) -> float:
    if constraint.forced_w is not None:
        return clamp_dimension(constraint.forced_w, style.min_width, style.max_width)
    if style.width is not None:
        return clamp_dimension(style.width, style.min_width, style.max_width)
    auto_w = max(0.0, constraint.avail_w - style.margin_left - style.margin_right)
    return clamp_dimension(auto_w, style.min_width, style.max_width)


def _resolve_block_height(style: ComputedStyle, constraint: LayoutConstraint, content_h: float) -> float:
    if constraint.forced_h is not None:
        return clamp_dimension(constraint.forced_h, style.min_height, style.max_height)
    if style.height is not None:
        return clamp_dimension(style.height, style.min_height, style.max_height)
    total_h = content_h + style.padding_top + style.padding_bottom
    return clamp_dimension(total_h, style.min_height, style.max_height)


def layout_block_box(
    node: Node,
    style: ComputedStyle,
    constraint: LayoutConstraint,
    layout_child: ChildLayoutFn,
) -> LayoutBox:
    """Compute normal-flow block layout for a single container node."""
    box_x = constraint.origin_x + style.margin_left
    box_y = constraint.origin_y + style.margin_top
    box_w = _resolve_block_width(style, constraint)
    inner_w = max(0.0, box_w - style.padding_left - style.padding_right)
    inner_x = box_x + style.padding_left
    cursor_y = box_y + style.padding_top

    base_h = (
        constraint.forced_h
        if constraint.forced_h is not None
        else (style.height if style.height is not None else constraint.avail_h)
    )
    inner_avail_h = max(0.0, base_h - style.padding_top - style.padding_bottom)

    child_boxes: list[LayoutBox] = []
    for child in node.children:
        child_constraint = LayoutConstraint(
            avail_w=inner_w,
            avail_h=inner_avail_h,
            origin_x=inner_x,
            origin_y=cursor_y,
        )
        cbox = layout_child(child, child_constraint)
        if cbox.style.display == "none":
            continue
        child_boxes.append(cbox)
        cursor_y = cbox.y + cbox.height + cbox.style.margin_bottom

    content_h = cursor_y - (box_y + style.padding_top)
    if not child_boxes and node.text.strip():
        content_h = style.font_size
    box_h = _resolve_block_height(style, constraint, content_h)
    return LayoutBox(
        node=node,
        style=style,
        x=box_x,
        y=box_y,
        width=box_w,
        height=box_h,
        children=child_boxes,
    )


def layout_document(
    root: Node,
    rules: Sequence[Rule],
    viewport_w: float,
    viewport_h: float,
) -> tuple[LayoutBox, LayoutStats]:
    """Perform a full style cascade and geometric layout pass for a document."""
    from minilayout.dirty_tree import RelayoutEngine

    engine = RelayoutEngine(root, rules, viewport_w, viewport_h)
    return engine.layout()
