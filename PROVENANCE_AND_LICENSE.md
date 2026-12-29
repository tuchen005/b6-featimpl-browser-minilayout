# Provenance, Rights & Licensing Statement

## 1. Original Authorship & Traceability
Every component in this Harbor-structured repository (`b6-featimpl-browser-minilayout`, ClawHunt Order `#22598` — *B6 Feature Implementation · 浏览器引擎 · 专家 · #13585*) was **100% originally authored** for this benchmark deliverable:

- **Task Specification (`instruction.md`, `task.toml`)**: Original expert browser-engine feature implementation brief and Harbor manifest.
- **Reproducible Environment & Baseline Repository (`environment/`)**: Original pure-Python stdlib browser layout engine baseline (`minilayout/dom.py` deterministic HTML/CSS parser + block-flow layout, baseline stubs in `selector.py`, `cascade.py`, `flex_layout.py`, `dirty_tree.py`) and 24 WPT-style geometry, CSS cascade, Flexbox, and incremental relayout tests (`tests/test_minilayout.py`).
- **Reference Solution (`solution/solve.sh`, `solution/reference.patch`)**: Original minimal unified diff implementing W3C Selectors Level 4 specificity & combinator matching, CSS cascade with inline override and inheritance, W3C CSS Flexbox Level 1 multi-line solver with iterative `min`/`max` clamping, and incremental dirty-subtree relayout (`0` clean sibling visits, `<= 25%` nodes visited).
- **Executable 4-Axis Rubric & Blocking Criteria (`rubric/`, `tests/`)**: Original 16-check executable rubric covering Code Quality, Test Quality, Modification Scope, and Code Style plus 4 Blocking Criteria auto-fail gates and 2 adversarial negative-mutant rejection checks.
- **Frontier Model Blind Trial (`model_trials/`)**: Populated exclusively from genuine blind evaluation in an isolated workspace containing only `instruction.md` and the baseline `environment/repo/` (zero access to `solution/`, `rubric/`, or grading scripts).

## 2. Explicit AI Training, Evaluation & Modification Grant
All original files in this repository are released under the **MIT License** (see `LICENSE`). The author explicitly grants perpetual, irrevocable, worldwide, royalty-free permission to use, copy, modify, rewrite, and distribute any part of this repository for:

1. **AI Model Training** (pre-training, SFT, RL, reward modeling, and synthetic data generation).
2. **AI Model Evaluation & Benchmarking**.
3. **Derivative Modification & Rewriting**.

## 3. Permissive Open-Source Dependencies
| Package | Purpose | License |
|---|---|---|
| Python Standard Library (`dataclasses`, `html.parser`, `re`, `ast`, `hashlib`, `json`) | 100% of `minilayout/` runtime (zero third-party runtime deps) | PSF-2.0 |
| `pytest==9.2.0` | Deterministic WPT-style unit & geometry test execution | MIT |
| `ruff==0.17.8` | Static code style & lint enforcement | MIT |

Zero proprietary browser engine code, zero copied WPT/Chromium/Gecko/WebKit source, zero third-party runtime dependencies, zero network APIs, and zero PII/secrets are included. Verified by `python tests/check_license.py` (`0` secret hits, `0` disallowed licenses).
