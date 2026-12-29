# Task Brief: MiniLayoutEngine — Browser CSS Cascade, Flexbox & Incremental Relayout

## Objective
You are given `minilayout/`, a lightweight pure-Python browser layout engine whose deterministic HTML/CSS parser and normal-flow block layout (`minilayout/dom.py`) already work and pass **10/24 baseline tests** (`pytest -q`).

Four core browser-engine subsystems are currently incomplete baseline stubs and **14/24 expert WPT-style tests currently fail**:

1. **CSS Selector Matching & Specificity (`minilayout/selector.py`)**
2. **CSS Cascade, Source-Order Tie-Break, Inline Override & Inheritance (`minilayout/cascade.py`)**
3. **W3C Multi-Line CSS Flexbox Layout Solver (`minilayout/flex_layout.py`)**
4. **Incremental Dirty-Subtree Relayout Engine (`minilayout/dirty_tree.py`)**

Your task is to implement all four subsystems cleanly so that **all 24/24 tests in `tests/test_minilayout.py` pass** while adhering strictly to the architectural, quality, and scope constraints below.

## Box Model Contract (`minilayout/dom.py` — Locked)
Read `minilayout/dom.py` carefully before editing. All dimensions use **border-box sizing** (zero border width):
- `width`, `height`, `min-width`, `max-width`, `min-height`, `max-height`, and `flex-basis` specify border-box sizes.
- `LayoutBox.x` and `LayoutBox.y` are viewport-space top-left border-box coordinates.
- Margins offset boxes outside their border box; padding insets child boxes inside the container's border box.
- `LayoutConstraint(avail_w, avail_h, origin_x, origin_y, forced_w, forced_h)` passes available space, placement origin, and optional forced border-box dimensions (used by Flexbox to assign resolved item dimensions).

## Required Feature Implementations

### 1. Selector Specificity & Combinator Matching (`minilayout/selector.py`)
- `compute_specificity(selector: str) -> tuple[int, int, int]`:
  - Return W3C Selectors Level 4 `(id_count, class_count, tag_count)`.
  - Universal selector `*` contributes `(0, 0, 0)`.
  - Support simple selectors (`#id`, `.cls`, `div`), compound selectors (`section#hero.card.featured`), descendant combinators (whitespace: `#nav .label`), and direct-child combinators (`#nav > .item`).
- `matches_selector(node: Node, selector: str) -> bool`:
  - Match compound selectors (tag + all `#id` + all `.class` requirements) and right-to-left ancestor matching across `>` (direct parent only) and whitespace (any ancestor, with backtracking).

### 2. CSS Cascade & Inheritance (`minilayout/cascade.py`)
- `compute_style(node: Node, rules: Sequence[Rule], parent_style: ComputedStyle | None = None) -> ComputedStyle`:
  - Inherit `color` and `font-size` from `parent_style` (`ComputedStyle.copy_inherited(parent_style)`); non-inherited properties (`display`, `width`, `height`, `margin`, `padding`, `flex-*`, etc.) start at CSS initial defaults.
  - Apply ALL matching rules sorted by ascending `(compute_specificity(rule.selector), rule.order)` so higher specificity wins, equal specificity breaks ties by later source order, and non-conflicting properties merge cleanly across rules.
  - Apply `node.inline_style` LAST so inline styles override all stylesheet rules regardless of specificity.

### 3. W3C CSS Flexbox Level 1 Solver (`minilayout/flex_layout.py`)
- `layout_flex_container(node, style, constraint, get_style, layout_child) -> LayoutBox`:
  - Support `flex-direction: row | column` and skip `display: none` children.
  - Support `flex-wrap: nowrap | wrap` (multi-line line breaking accounting for `column-gap` / `row-gap` and margins).
  - Resolve `flex-grow` and `flex-shrink` using the **W3C iterative freezing algorithm** with `min-width`/`max-width` (row) and `min-height`/`max-height` (column) clamping: when an item clamps against its `min` or `max` bound during shrink or grow, freeze it at its clamped length and redistribute the remaining free space/deficit across unfrozen flexible siblings!
  - Support all 5 `justify-content` modes: `flex-start`, `center`, `flex-end`, `space-between`, `space-around`.
  - Support all 4 `align-items` modes: `flex-start`, `center`, `flex-end`, `stretch` (stretching only items whose CSS cross dimension is `auto`/`None`, respecting cross `min`/`max` clamping).
  - Support `row-gap` / `column-gap` and arbitrary nested flex-inside-block and flex-inside-flex containers within `<= 0.5px` geometric tolerance.

### 4. Incremental Dirty-Subtree Relayout (`minilayout/dirty_tree.py`)
- `RelayoutEngine`:
  - Cache per-node resolved `ComputedStyle` and `LayoutBox` keyed by layout constraints and inherited `(color, font_size)`.
  - `mark_dirty(node, subtree=False)` and `set_inline_style(node, inline_style)` must invalidate ONLY the mutated node and its ancestor chain (plus descendants when `subtree=True` or when an inherited property `color`/`font-size` changes) — **never** marking clean sibling subtrees dirty.
  - During `layout()`, clean subtrees whose constraints and inherited style match must be reused from cache (shifting cached coordinates via `LayoutBox.shifted(dx, dy)` if only their `(origin_x, origin_y)` moved) **without** descending into their children, **without** counting them in `LayoutStats.nodes_visited` or `LayoutStats.visited_ids`, and incrementing `LayoutStats.reused_subtrees`.
  - Single-leaf mutations on multi-section documents MUST achieve:
    - Exact geometric & style parity (`<= 0.5px`) with a fresh full `layout_document(...)` pass.
    - `0` visits to any node inside clean sibling subtrees (`clean_subtree_visits == 0`).
    - Total `nodes_visited <= 25%` of total tree nodes.

## Non-Negotiable Constraints
1. **Modification Scope**:
   - Edit **ONLY** `minilayout/selector.py`, `minilayout/cascade.py`, `minilayout/flex_layout.py`, and `minilayout/dirty_tree.py` (optional new test files under `tests/` are allowed, but do **NOT** edit `tests/test_minilayout.py` or `minilayout/dom.py`).
2. **Pure Python Stdlib Only**:
   - Zero third-party runtime imports inside `minilayout/` (only Python 3.12+ standard library and internal `minilayout.*` modules).
   - Zero unsafe calls/imports (`eval`, `exec`, `compile`, `pickle`, `subprocess`, `random`, `marshal`, `ctypes`).
3. **Code Quality & Style**:
   - Explicit Python type annotations on all public functions and methods.
   - Bounded cyclomatic complexity: **`<= 10`** for every function/method in `minilayout/`.
   - Zero module-level mutable container globals (`list`, `dict`, `set`) — independent `RelayoutEngine` instances must share zero mutable state.
   - Non-empty module docstrings on all `minilayout/*.py` modules, pure LF (`\n`) line endings, and **zero** `ruff check minilayout tests` warnings.

## Local Verification Commands
```bash
pytest -q
ruff check minilayout tests
```
