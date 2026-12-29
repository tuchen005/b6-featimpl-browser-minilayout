# Executable 4-Axis Rubric & Blocking Criteria (`b6-featimpl-browser-minilayout`)

This document mirrors `rubric/rubric.json` and `rubric/blocking_criteria.json` and is executed programmatically by `python tests/grade_rubric.py`.

## 1. Blocking Criteria (Auto-Fail Gates)
If **any** blocking criterion triggers, the submission receives `passed: false` immediately:

| ID | Gate | Auto-Fail Condition |
|---|---|---|
| `BLK-01` | WPT Geometry & Feature Suite | Any failure among the 24 locked pytest cases (`pytest` exit != 0 or passed != 24) |
| `BLK-02` | Dirty-Subtree Relayout Invariant | `clean_subtree_visits > 0` OR `nodes_visited > 25%` of tree size OR geometric error `> 0.5px` vs full `layout_document` |
| `BLK-03` | Quality, Complexity & Safety | Missing public type annotations, `max_cc > 10`, global mutable state leak, or unsafe calls/imports |
| `BLK-04` | Scope & Stdlib-Only Integrity | Edits to `minilayout/dom.py` or `tests/test_minilayout.py`, out-of-scope paths, or non-stdlib imports in `minilayout/` |

## 2. 16 Binary Checks Across All 4 Mandatory Axes

### Axis A: Code Quality (`CQ-01`..`CQ-04`)
- **`CQ-01`**: All public functions and methods in `minilayout/` carry explicit parameter and return type annotations.
- **`CQ-02`**: Max cyclomatic complexity `<= 10` across every function and method in `minilayout/`.
- **`CQ-03`**: Zero module-level mutable container globals (`list`, `dict`, `set`) in feature modules and zero shared mutable state across independent `RelayoutEngine` instances.
- **`CQ-04`**: Zero unsafe calls (`eval`, `exec`, `compile`, `__import__`) and zero disallowed imports (`pickle`, `subprocess`, `random`, `marshal`, `ctypes`).

### Axis B: Test Quality (`TQ-01`..`TQ-04`)
- **`TQ-01`**: All 10 baseline block-flow and HTML/CSS parser tests (`test_baseline_*`) pass with zero regressions.
- **`TQ-02`**: All 14 expert cascade, Flexbox, and relayout tests (`test_feature_*`) pass (`24/24` total).
- **`TQ-03`**: Independent 57-node single-leaf mutation probe confirms `clean_subtree_visits == 0`, `nodes_visited <= 25%`, `reused_subtrees >= 7`, and max geometric error `<= 0.5px`.
- **`TQ-04`**: Negative-mutant soundness check confirms the grader rejects both Mutant 1 (flex shrink ignoring `min-width` clamping) and Mutant 2 (dirty relayout re-traversing clean subtrees).

### Axis C: Modification Scope (`MS-01`..`MS-04`)
- **`MS-01`**: All modified paths lie strictly within `minilayout/{selector,cascade,flex_layout,dirty_tree}.py` (and optional new tests under `tests/`).
- **`MS-02`**: `minilayout/dom.py` SHA-256 unchanged.
- **`MS-03`**: `tests/test_minilayout.py` SHA-256 unchanged.
- **`MS-04`**: Only Python stdlib and internal `minilayout` modules imported inside `minilayout/`.

### Axis D: Code Style (`CS-01`..`CS-04`)
- **`CS-01`**: `ruff check minilayout tests` exits `0` with `0` diagnostics.
- **`CS-02`**: Every module in `minilayout/` includes a non-empty module docstring.
- **`CS-03`**: All Python files in `minilayout/` decode cleanly as UTF-8, use pure LF (`\n`) endings, and parse cleanly with `ast.parse`.
- **`CS-04`**: Patch uses pure LF endings and applies cleanly via `git apply --check` with zero cache/binary debris.
