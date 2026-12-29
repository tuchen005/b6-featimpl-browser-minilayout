"""Generate metadata.json with SHA-256 fingerprints of all core benchmark files."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CORE_FILES = [
    "instruction.md",
    "task.toml",
    "LICENSE",
    "PROVENANCE_AND_LICENSE.md",
    "environment/Dockerfile",
    "environment/requirements-lock.txt",
    "environment/setup_venv.py",
    "environment/repo/minilayout/__init__.py",
    "environment/repo/minilayout/dom.py",
    "environment/repo/minilayout/selector.py",
    "environment/repo/minilayout/cascade.py",
    "environment/repo/minilayout/flex_layout.py",
    "environment/repo/minilayout/dirty_tree.py",
    "environment/repo/tests/test_minilayout.py",
    "solution/solve.sh",
    "solution/reference.patch",
    "rubric/rubric.json",
    "rubric/blocking_criteria.json",
    "tests/check_package.py",
    "tests/grade_rubric.py",
    "tests/verify_trial_artifact.py",
    "tests/check_license.py",
]

TRIAL_FILES = [
    "model_trials/prompt.md",
    "model_trials/model_patch.diff",
    "model_trials/trial_grading_report.json",
]


def main() -> int:
    files = list(CORE_FILES)
    trials_present = all((ROOT / rel).exists() for rel in TRIAL_FILES)
    if trials_present:
        files.extend(TRIAL_FILES)

    manifest = {
        rel: hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()
        for rel in files
    }
    meta = {
        "problem_id": 22598,
        "series_item": "#13585",
        "category": "B6 Feature Implementation · 浏览器引擎 · 专家",
        "topic_slug": "b6-featimpl-browser-minilayout-13585",
        "format": "Harbor + Pure Python 3.12+ stdlib",
        "license": "MIT",
        "ai_training_and_modification_granted": True,
        "rubric_axes": ["code_quality", "test_quality", "modification_scope", "code_style"],
        "rubric_checks_count": 16,
        "blocking_criteria_count": 4,
        "blind_model_trials_count": 1 if trials_present else 0,
        "sha256_manifest": manifest,
    }
    (ROOT / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Generated metadata.json with {len(manifest)} SHA-256 entries (trials_present={trials_present}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
