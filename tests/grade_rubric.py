"""AC2: Executable 4-axis Rubric, Blocking Criteria & Negative-Mutant Grader for MiniLayoutEngine."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE_REPO = ROOT / "environment" / "repo"
STDLIB_NAMES = set(sys.stdlib_module_names) | {"__future__"}
ALLOWED_INTERNAL = {"minilayout"}
ALLOWLISTED_FEATURE_FILES = {
    "minilayout/selector.py",
    "minilayout/cascade.py",
    "minilayout/flex_layout.py",
    "minilayout/dirty_tree.py",
}
UNSAFE_CALLS = {"eval", "exec", "compile", "__import__"}
UNSAFE_IMPORTS = {"pickle", "subprocess", "random", "marshal", "ctypes"}
MUTABLE_CALLS = {"list", "dict", "set", "defaultdict", "Counter", "deque"}


def _force_rm(p: Path) -> None:
    def onexc(func, path, _exc):
        os.chmod(path, stat.S_IWRITE)
        func(path)

    if p.exists():
        shutil.rmtree(p, onexc=onexc)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _cyclomatic_complexity(node: ast.AST) -> int:
    cc = 1
    for child in ast.walk(node):
        if isinstance(
            child,
            (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.With, ast.AsyncWith, ast.IfExp),
        ):
            cc += 1
        elif isinstance(child, ast.BoolOp):
            cc += max(1, len(child.values) - 1)
        elif isinstance(child, ast.comprehension):
            cc += 1 + len(child.ifs)
    return cc


def _is_mutable_expr(expr: ast.AST | None) -> bool:
    if expr is None:
        return False
    if isinstance(expr, (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp)):
        return True
    if isinstance(expr, ast.Call):
        if isinstance(expr.func, ast.Name) and expr.func.id in MUTABLE_CALLS:
            return True
        if isinstance(expr.func, ast.Attribute) and expr.func.attr in MUTABLE_CALLS:
            return True
    return False


def _audit_ast(repo_dir: Path) -> dict[str, object]:
    pkg_dir = repo_dir / "minilayout"
    py_files = sorted(pkg_dir.glob("*.py"))
    parse_ok = True
    crlf_files: list[str] = []
    missing_docstrings: list[str] = []
    untyped_public: list[str] = []
    max_cc = 0
    max_cc_fn = ""
    unsafe_hits: list[str] = []
    bad_imports: list[str] = []
    mutable_globals: list[str] = []

    for pf in py_files:
        rel = pf.relative_to(repo_dir).as_posix()
        raw_bytes = pf.read_bytes()
        if b"\r\n" in raw_bytes:
            crlf_files.append(rel)
            parse_ok = False
        try:
            src = raw_bytes.decode("utf-8")
            tree = ast.parse(src, filename=rel)
        except (UnicodeDecodeError, SyntaxError, ValueError) as exc:
            parse_ok = False
            unsafe_hits.append(f"parse_error:{rel}:{exc}")
            continue

        if not ast.get_docstring(tree):
            missing_docstrings.append(rel)

        # Check module-level mutable container globals in feature modules
        if rel in ALLOWLISTED_FEATURE_FILES:
            for stmt in tree.body:
                if isinstance(stmt, (ast.Assign, ast.AnnAssign)) and _is_mutable_expr(stmt.value):
                    mutable_globals.append(f"{rel}:{stmt.lineno}")

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    if top in UNSAFE_IMPORTS:
                        unsafe_hits.append(f"unsafe_import:{top}:{rel}")
                    if top not in STDLIB_NAMES and top not in ALLOWED_INTERNAL:
                        bad_imports.append(f"{top} in {rel}")
            elif isinstance(node, ast.ImportFrom):
                if node.level == 0 and node.module:
                    top = node.module.split(".")[0]
                    if top in UNSAFE_IMPORTS:
                        unsafe_hits.append(f"unsafe_import:{top}:{rel}")
                    if top not in STDLIB_NAMES and top not in ALLOWED_INTERNAL:
                        bad_imports.append(f"{top} in {rel}")
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id in UNSAFE_CALLS:
                    unsafe_hits.append(f"unsafe_call:{node.func.id}:{rel}")
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                cc = _cyclomatic_complexity(node)
                if cc > max_cc:
                    max_cc = cc
                    max_cc_fn = f"{rel}:{node.name}"
                if not node.name.startswith("_"):
                    if node.returns is None:
                        untyped_public.append(f"{rel}:{node.name}:return")
                    for arg in node.args.args + node.args.kwonlyargs:
                        if arg.arg in ("self", "cls"):
                            continue
                        if arg.annotation is None:
                            untyped_public.append(f"{rel}:{node.name}:{arg.arg}")

    return {
        "parse_ok": parse_ok,
        "crlf_files": crlf_files,
        "missing_docstrings": missing_docstrings,
        "untyped_public": untyped_public,
        "max_cc": max_cc,
        "max_cc_fn": max_cc_fn,
        "unsafe_hits": unsafe_hits,
        "bad_imports": bad_imports,
        "mutable_globals": mutable_globals,
    }


def _run_pytest(repo_dir: Path) -> dict[str, object]:
    res = subprocess.run(
        [sys.executable, "-m", "pytest", "-v", "--tb=no", "-W", "ignore::DeprecationWarning"],
        cwd=repo_dir,
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
    )
    out = res.stdout.strip() or res.stderr.strip()
    baseline_passed = 0
    baseline_failed = 0
    feature_passed = 0
    feature_failed = 0
    failed_names: list[str] = []

    for line in out.splitlines():
        if "::test_baseline_" in line:
            if " PASSED" in line:
                baseline_passed += 1
            elif " FAILED" in line or " ERROR" in line:
                baseline_failed += 1
                failed_names.append(line.split()[0])
        elif "::test_feature_" in line:
            if " PASSED" in line:
                feature_passed += 1
            elif " FAILED" in line or " ERROR" in line:
                feature_failed += 1
                failed_names.append(line.split()[0])

    summary = out.splitlines()[-1] if out else ""
    return {
        "ok": res.returncode == 0 and baseline_passed == 10 and feature_passed == 14,
        "returncode": res.returncode,
        "baseline_passed": baseline_passed,
        "baseline_failed": baseline_failed,
        "feature_passed": feature_passed,
        "feature_failed": feature_failed,
        "total_passed": baseline_passed + feature_passed,
        "total_tests": baseline_passed + baseline_failed + feature_passed + feature_failed,
        "failed_names": failed_names,
        "summary": summary,
    }


def _run_ruff(repo_dir: Path) -> tuple[bool, str]:
    res = subprocess.run(
        [sys.executable, "-m", "ruff", "check", "--no-cache", "minilayout", "tests"],
        cwd=repo_dir,
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return res.returncode == 0, (res.stdout + res.stderr).strip()


_PROBE_SCRIPT = """
import json
from minilayout import RelayoutEngine, layout_document, parse_css, parse_html

def build_doc(n_sec):
    secs = []
    for s in range(n_sec):
        secs.append(
            f'<div id="sec-{s}" class="section">'
            f'<div id="sec-{s}-p0" class="panel">'
            f'<p id="sec-{s}-p0-l0" class="leaf">L{s}a</p>'
            f'<p id="sec-{s}-p0-l1" class="leaf">L{s}b</p></div>'
            f'<div id="sec-{s}-p1" class="panel">'
            f'<p id="sec-{s}-p1-l0" class="leaf">L{s}c</p>'
            f'<p id="sec-{s}-p1-l1" class="leaf">L{s}d</p></div></div>'
        )
    html = f'<div id="app">{"".join(secs)}</div>'
    css = (
        "#app { width: 800px; color: #111111; font-size: 16px; } "
        ".section { display: flex; column-gap: 10px; height: 100px; align-items: flex-start; } "
        ".panel { width: 300px; } "
        ".leaf { height: 30px; }"
    )
    return parse_html(html), parse_css(css)

def max_diff(a, b):
    d = max(abs(a.x - b.x), abs(a.y - b.y), abs(a.width - b.width), abs(a.height - b.height))
    if len(a.children) != len(b.children):
        return 9999.0
    for ca, cb in zip(a.children, b.children):
        d = max(d, max_diff(ca, cb))
    return d

def find_node(root, nid):
    for n in root.iter_preorder():
        if n.node_id == nid:
            return n
    raise KeyError(nid)

root1, rules1 = build_doc(8)
total_nodes = sum(1 for _ in root1.iter_preorder())
eng1 = RelayoutEngine(root1, rules1, 800, 1200)
_, s0 = eng1.layout()

# Second independent engine to verify zero shared mutable state
root2, rules2 = build_doc(2)
eng2 = RelayoutEngine(root2, rules2, 600, 400)
b2_before, _ = eng2.layout()

leaf = find_node(root1, "sec-0-p0-l0")
eng1.set_inline_style(leaf, "width: 140px; height: 35px;")
inc_box, inc_stats = eng1.layout()
fresh_box, _ = layout_document(root1, rules1, 800, 1200)

b2_after, _ = eng2.layout()
state_isolated = max_diff(b2_before, b2_after) <= 1e-6

clean_ids = {
    n.node_id
    for s in range(1, 8)
    for n in find_node(root1, f"sec-{s}").iter_preorder()
}
clean_visits = sum(1 for vid in inc_stats.visited_ids if vid in clean_ids)
geo_err = round(max_diff(inc_box, fresh_box), 6)
visited_pct = round((inc_stats.nodes_visited / total_nodes) * 100.0, 2)
ok = (
    clean_visits == 0
    and inc_stats.nodes_visited <= int(total_nodes * 0.25)
    and inc_stats.reused_subtrees >= 7
    and geo_err <= 0.5
    and state_isolated
)
print(json.dumps({
    "ok": ok,
    "total_nodes": total_nodes,
    "initial_nodes_visited": s0.nodes_visited,
    "nodes_visited": inc_stats.nodes_visited,
    "visited_pct": visited_pct,
    "clean_subtree_visits": clean_visits,
    "reused_subtrees": inc_stats.reused_subtrees,
    "max_geo_err_px": geo_err,
    "state_isolated": state_isolated,
}))
"""


def _run_relayout_probe(repo_dir: Path) -> dict[str, object]:
    res = subprocess.run(
        [sys.executable, "-c", _PROBE_SCRIPT],
        cwd=repo_dir,
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if res.returncode != 0:
        return {
            "ok": False,
            "error": (res.stderr or res.stdout).strip(),
            "clean_subtree_visits": -1,
            "nodes_visited": -1,
            "visited_pct": 100.0,
            "reused_subtrees": 0,
            "max_geo_err_px": 9999.0,
            "state_isolated": False,
        }
    return json.loads(res.stdout)


def _extract_patch_paths(patch_text: str) -> list[str]:
    paths: list[str] = []
    for line in patch_text.splitlines():
        if line.startswith("+++ b/"):
            paths.append(line[6:].strip())
    return sorted(set(paths))


def _check_mutants(solution_dir: Path) -> dict[str, bool]:
    """Verify grader & test suite reject 2 adversarial negative mutants."""
    tmp = Path(tempfile.mkdtemp(prefix="minilayout_mut_"))
    try:
        # Mutant 1: Flex shrink ignores min_width clamping -> geometry test MUST FAIL!
        mut1 = tmp / "mut1"
        shutil.copytree(solution_dir, mut1)
        flex_p = mut1 / "minilayout" / "flex_layout.py"
        orig_flex = flex_p.read_text(encoding="utf-8")
        if "return clamp_dimension(val, min_main, max_main)" in orig_flex:
            mut_flex = orig_flex.replace(
                "return clamp_dimension(val, min_main, max_main)",
                "return clamp_dimension(val, 0.0 if shrinking else min_main, max_main)  # MUTANT 1",
                1,
            )
        else:
            mut_flex = orig_flex.replace("min_main", "0.0")
        mut1_applied = mut_flex != orig_flex
        flex_p.write_text(mut_flex, encoding="utf-8", newline="\n")
        res1 = _run_pytest(mut1)
        mut1_rejected = mut1_applied and (not res1["ok"]) and any(
            "test_feature_06_flex_row_shrink_with_min_width_clamping" in f
            for f in res1["failed_names"]
        )

        # Mutant 2: Dirty relayout re-traverses clean subtrees -> clean_subtree_visits > 0 & pytest MUST FAIL!
        mut2 = tmp / "mut2"
        shutil.copytree(solution_dir, mut2)
        dirty_p = mut2 / "minilayout" / "dirty_tree.py"
        orig_dirty = dirty_p.read_text(encoding="utf-8")
        if "def mark_dirty(self, node: Node, *, subtree: bool = False) -> None:" in orig_dirty:
            mut_dirty = orig_dirty.replace(
                "def mark_dirty(self, node: Node, *, subtree: bool = False) -> None:",
                "def mark_dirty(self, node: Node, *, subtree: bool = False) -> None:\n"
                "        self._mark_all_dirty()  # MUTANT 2: full-tree invalidation\n"
                "        return",
                1,
            )
        else:
            mut_dirty = orig_dirty.replace("reused_box = self._try_reuse_box", "reused_box = None  #")
        mut2_applied = mut_dirty != orig_dirty
        dirty_p.write_text(mut_dirty, encoding="utf-8", newline="\n")
        probe2 = _run_relayout_probe(mut2)
        res2 = _run_pytest(mut2)
        mut2_rejected = (
            mut2_applied
            and int(probe2["clean_subtree_visits"]) > 0
            and (not bool(probe2["ok"]))
            and (not res2["ok"])
        )

        return {
            "mutant_1_flex_shrink_no_min_clamp_rejected": mut1_rejected,
            "mutant_2_dirty_relayout_full_traverse_rejected": mut2_rejected,
        }
    finally:
        _force_rm(tmp)


def evaluate_target(
    target_mode: str,
    patch_path: Path | None,
    run_mutants: bool = True,
) -> dict[str, object]:
    base_dom_sha = _sha256_file(BASE_REPO / "minilayout/dom.py")
    base_test_sha = _sha256_file(BASE_REPO / "tests/test_minilayout.py")

    tmp = Path(tempfile.mkdtemp(prefix="minilayout_eval_"))
    try:
        work = tmp / "repo"
        shutil.copytree(BASE_REPO, work)

        patch_clean = True
        modified_paths: list[str] = []
        if target_mode == "solution":
            patch_path = ROOT / "solution/reference.patch"

        if patch_path is not None:
            raw_patch = patch_path.read_bytes()
            patch_has_crlf = b"\r\n" in raw_patch
            patch_text = raw_patch.decode("utf-8")
            modified_paths = _extract_patch_paths(patch_text)
            has_cache_or_bin = ("GIT binary patch" in patch_text) or any(
                ("__pycache__" in p or p.endswith(".pyc")) for p in modified_paths
            )
            chk = subprocess.run(
                ["git", "apply", "--check", str(patch_path)],
                cwd=work,
                check=False,
                capture_output=True,
                text=True,
            )
            patch_clean = (chk.returncode == 0) and (not patch_has_crlf) and (not has_cache_or_bin)
            if chk.returncode == 0:
                subprocess.run(["git", "apply", str(patch_path)], cwd=work, check=True)
            else:
                ap2 = subprocess.run(
                    ["git", "apply", "--ignore-whitespace", str(patch_path)],
                    cwd=work,
                    check=False,
                    capture_output=True,
                    text=True,
                )
                if ap2.returncode != 0:
                    raise RuntimeError(f"Patch failed to apply: {chk.stderr}\n{ap2.stderr}")

        pytest_res = _run_pytest(work)
        ruff_ok, ruff_out = _run_ruff(work)
        ast_info = _audit_ast(work)
        probe = _run_relayout_probe(work)

        dom_intact = _sha256_file(work / "minilayout/dom.py") == base_dom_sha
        test_intact = _sha256_file(work / "tests/test_minilayout.py") == base_test_sha
        scope_ok = all(
            (p in ALLOWLISTED_FEATURE_FILES or (p.startswith("tests/") and p != "tests/test_minilayout.py"))
            for p in modified_paths
        )

        mutants = (
            _check_mutants(work)
            if (run_mutants and target_mode == "solution")
            else {
                "mutant_1_flex_shrink_no_min_clamp_rejected": True,
                "mutant_2_dirty_relayout_full_traverse_rejected": True,
            }
        )
        mutants_ok = all(mutants.values())

        state_clean = (len(ast_info["mutable_globals"]) == 0) and bool(probe.get("state_isolated", False))
        cq_ok = (
            len(ast_info["untyped_public"]) == 0
            and int(ast_info["max_cc"]) <= 10
            and state_clean
            and len(ast_info["unsafe_hits"]) == 0
        )

        checks = {
            "CQ-01": len(ast_info["untyped_public"]) == 0,
            "CQ-02": int(ast_info["max_cc"]) <= 10,
            "CQ-03": state_clean,
            "CQ-04": len(ast_info["unsafe_hits"]) == 0,
            "TQ-01": int(pytest_res["baseline_passed"]) == 10 and int(pytest_res["baseline_failed"]) == 0,
            "TQ-02": int(pytest_res["feature_passed"]) == 14 and int(pytest_res["feature_failed"]) == 0,
            "TQ-03": bool(probe["ok"]),
            "TQ-04": mutants_ok,
            "MS-01": scope_ok,
            "MS-02": dom_intact,
            "MS-03": test_intact,
            "MS-04": len(ast_info["bad_imports"]) == 0,
            "CS-01": ruff_ok,
            "CS-02": len(ast_info["missing_docstrings"]) == 0,
            "CS-03": bool(ast_info["parse_ok"]),
            "CS-04": patch_clean,
        }

        blocking_violations: list[str] = []
        if not bool(pytest_res["ok"]):
            blocking_violations.append(
                f"BLK-01: pytest {pytest_res['total_passed']}/{pytest_res['total_tests']} "
                f"(baseline={pytest_res['baseline_passed']}/10, feature={pytest_res['feature_passed']}/14)"
            )
        if not bool(probe["ok"]):
            blocking_violations.append(
                f"BLK-02: relayout probe failed (clean_subtree_visits={probe['clean_subtree_visits']}, "
                f"visited_pct={probe['visited_pct']}%, geo_err={probe['max_geo_err_px']}px)"
            )
        if not cq_ok:
            blocking_violations.append("BLK-03: code quality, complexity, state isolation, or safety violation")
        if not (dom_intact and test_intact and scope_ok and len(ast_info["bad_imports"]) == 0):
            blocking_violations.append("BLK-04: modification scope tampering or unauthorized third-party import")

        passed_count = sum(1 for v in checks.values() if v)
        score = round(passed_count / len(checks), 4)
        overall_passed = (passed_count == len(checks)) and (len(blocking_violations) == 0)

        target_label = (
            target_mode
            if patch_path is None
            else (patch_path.relative_to(ROOT).as_posix() if patch_path.is_relative_to(ROOT) else str(patch_path))
        )
        return {
            "target": target_label,
            "passed": overall_passed,
            "score": score,
            "rubric_passed": passed_count,
            "rubric_total": len(checks),
            "blocking_violations_count": len(blocking_violations),
            "blocking_violations": blocking_violations,
            "metrics": {
                "baseline_tests_passed": pytest_res["baseline_passed"],
                "baseline_tests_failed": pytest_res["baseline_failed"],
                "feature_tests_passed": pytest_res["feature_passed"],
                "feature_tests_failed": pytest_res["feature_failed"],
                "total_tests_passed": pytest_res["total_passed"],
                "total_tests": pytest_res["total_tests"],
                "relayout_total_nodes": probe.get("total_nodes"),
                "relayout_nodes_visited": probe.get("nodes_visited"),
                "relayout_visited_pct": probe.get("visited_pct"),
                "relayout_clean_subtree_visits": probe.get("clean_subtree_visits"),
                "relayout_reused_subtrees": probe.get("reused_subtrees"),
                "relayout_max_geo_err_px": probe.get("max_geo_err_px"),
                "max_cyclomatic_complexity": ast_info["max_cc"],
                "max_cc_function": ast_info["max_cc_fn"],
                "modified_files": modified_paths,
                "mutants": mutants,
            },
            "checks": checks,
            "pytest_summary": pytest_res["summary"],
            "ruff_summary": ruff_out or "All checks passed!",
        }
    finally:
        _force_rm(tmp)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", choices=["baseline", "solution", "patch"], default="solution")
    ap.add_argument("--patch-file", "--patch", dest="patch_file", type=str, default=None)
    ap.add_argument("--output", type=str, default=None)
    ap.add_argument("--expect-fail", action="store_true")
    ap.add_argument("--skip-mutants", action="store_true")
    args = ap.parse_args()

    patch_p = Path(args.patch_file).resolve() if args.patch_file else None
    if args.target == "patch" and patch_p is None:
        print("[FAIL] --patch-file is required when --target=patch", file=sys.stderr)
        return 1

    report = evaluate_target(args.target, patch_p, run_mutants=not args.skip_mutants)

    if args.output:
        Path(args.output).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")

    print(json.dumps(report, indent=2))
    if args.expect_fail:
        if args.target == "baseline":
            m = report["metrics"]
            expected_baseline_profile = (
                (not report["passed"])
                and report["blocking_violations_count"] > 0
                and m["baseline_tests_passed"] == 10
                and m["feature_tests_failed"] == 14
            )
            return 0 if expected_baseline_profile else 1
        return 0 if not report["passed"] else 1
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
