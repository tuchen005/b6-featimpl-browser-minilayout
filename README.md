# MiniLayoutEngine — B6 Browser Engine Feature Implementation Benchmark (`#22598`)

> **ClawHunt Order `#22598`** · Category: **B6 Feature Implementation · 浏览器引擎 · 专家 · #13585**

## 1. Overview
This Harbor-structured repository delivers a complete, 100% original, offline-reproducible expert benchmark task for **browser layout engine feature engineering**:

- **Domain**: Pure-Python Browser Layout Engine (`minilayout/`, zero third-party runtime dependencies) featuring a locked deterministic HTML/CSS parser & normal-flow block layout baseline (`minilayout/dom.py`) and four expert subsystems to implement:
  1. **CSS Selector Engine (`minilayout/selector.py`)**: W3C Selectors Level 4 `(id, class, tag)` specificity, compound selectors, descendant (` `) and direct-child (`>`) combinators with right-to-left ancestor backtracking.
  2. **CSS Cascade & Inheritance (`minilayout/cascade.py`)**: Full rule merging sorted by `(specificity, source_order)`, inline `style="..."` override priority, and `color` / `font-size` inheritance.
  3. **W3C CSS Flexbox Level 1 Solver (`minilayout/flex_layout.py`)**: `flex-direction: row | column`, multi-line `flex-wrap`, iterative freezing `flex-grow`/`flex-shrink` with `min`/`max` clamping, all 5 `justify-content` modes, all 4 `align-items` modes (including two-pass auto-cross stretching), `row-gap`/`column-gap`, and nested flex/block geometry (`<= 0.5px`).
  4. **Incremental Dirty-Subtree Relayout (`minilayout/dirty_tree.py`)**: `RelayoutEngine` caching per-node styles and `LayoutBox` constraints, invalidating only the dirty ancestor chain (plus inherited descendants when `color`/`font-size` mutates), and reusing/translating clean sibling subtrees with `0` clean-subtree visits and `<= 25%` nodes visited.
- **Reference Solution Results**:
  - **Baseline (`environment/repo/`)**: `10 passed, 14 failed` (`BLK-01`, `BLK-02` FAIL)
  - **Reference Patch (`solution/reference.patch`)**: **`24/24` pytest PASS**, `0` clean sibling visits (`4/57 = 7.02%` nodes visited, `9` subtrees reused on single-leaf mutation), `ruff` 0 warnings, `max_cc <= 10`, **`16/16` 4-axis Rubric PASS**, **`0` Blocking Violations**, **`2/2` adversarial mutants rejected**.

## 2. Harbor Directory Layout

```text
b6-featimpl-browser-minilayout/
├── README.md                          # Overview & clean-room verification commands
├── instruction.md                     # Self-contained expert feature implementation brief
├── task.toml                          # Harbor task manifest
├── LICENSE                            # MIT License
├── PROVENANCE_AND_LICENSE.md          # Full provenance & AI training/modification grant
├── .gitignore                         # Clean cache ignore rules
├── metadata.json                      # Machine-readable manifest & SHA-256 hashes
├── verification_report.json           # Generated 16/16 PASS grading report
├── environment/
│   ├── Dockerfile                     # Harbor Python 3.12-slim container spec
│   ├── requirements-lock.txt          # Dev/test dependencies (pytest==9.2.0, ruff==0.17.8)
│   ├── setup_venv.py                  # Offline environment verification helper
│   └── repo/                          # Baseline repository (10 pass / 14 fail)
│       ├── minilayout/                # __init__.py, dom.py (locked), selector/cascade/flex_layout/dirty_tree
│       └── tests/test_minilayout.py   # 24 locked WPT-style geometry & relayout tests
├── solution/
│   ├── solve.sh                       # Standard Harbor patch application script
│   └── reference.patch                # Minimal pure-LF unified diff (4 feature modules only)
├── rubric/
│   ├── rubric.json                    # 16 executable binary checks across all 4 axes
│   ├── blocking_criteria.json         # 4 strict auto-fail blocking gates
│   └── RUBRIC.md                      # Human-readable rubric & blocking specification
├── tests/
│   ├── test.sh                        # Harbor verifier entrypoint
│   ├── check_package.py               # AC1: Harbor structure, schemas & git apply --check
│   ├── grade_rubric.py                # AC2: 4-axis Rubric + Blocking + 2-mutant grader
│   ├── verify_trial_artifact.py       # AC3: Independently reproduces blind model trial score
│   ├── check_license.py               # AC4: License allowlist, grant clauses & 0 secret hits
│   └── build_metadata.py              # Generates metadata.json SHA-256 manifest
└── model_trials/                      # Genuine blind frontier-model trial artifacts
```

## 3. Clean-Room Offline Verification Commands

Requires only **Python 3.12+** with `pytest==9.2.0` and `ruff==0.17.8` (`pip install -r environment/requirements-lock.txt`); runs **100% offline**:

```bash
# AC1: Package completeness, Harbor layout, rubric schemas & git apply --check
python tests/check_package.py

# AC2 (negative): Confirm unpatched baseline passes 10 block tests, fails 14 feature tests & triggers blocking gates
python tests/grade_rubric.py --target=baseline --expect-fail

# AC2 (positive): Grade reference patch across all 4 axes (16/16 PASS, 0 blocking, 2/2 mutants caught)
python tests/grade_rubric.py --target=solution --output=verification_report.json

# AC3: Re-apply blind frontier-model diff onto clean base & reproduce trial_grading_report.json
python tests/verify_trial_artifact.py

# AC4: Audit provenance, MIT + AI training/modification grant, dep licenses & 0 secret hits
python tests/check_license.py
```
