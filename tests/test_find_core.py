# SPDX-License-Identifier: AGPL-3.0-only
"""Chọn gói lõi cho từng nền: gói hỏng, hết hạn, sai cây, sai nguồn không được dùng, và cũng không được làm việc dựng bị bỏ qua."""
import contextlib
import io
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import find_core as F  # noqa: E402

REPO, TREE, OLD = "haodhh/RaiivbovvOffice", "a" * 40, "b" * 40
ALLOWED = {"core_commit": "c" * 40, "tree": TREE, "patches": [{"file": "0001-x.patch", "wasm": True}]}


class GitHub:
    """GitHub giả: danh sách gói và danh sách lượt chạy."""

    def __init__(self, artifacts, runs):
        self.artifacts, self.runs, self.asked = artifacts, runs, []

    def __call__(self, path):
        self.asked.append(path)
        m = re.match(r"actions/artifacts\?name=([^&]+)", path)
        if m:
            return {"artifacts": [a for a in self.artifacts if a["name"] == m[1]]}
        return self.runs[int(path.rsplit("/", 1)[1])]


def artifact(platform, run, tree=TREE, expired=False, when="2026-12-27T10:00:00Z"):
    return {"name": f"core-{platform}-{tree}", "expired": expired, "created_at": when, "workflow_run": {"id": run}}


def run(number, conclusion="success", path=".github/workflows/core.yml", repo=REPO, branch="main"):
    return {"id": number, "status": "completed" if conclusion else "in_progress", "conclusion": conclusion, "path": path, "head_repository": {"full_name": repo}, "head_branch": branch}


class FindCore(unittest.TestCase):
    def ask(self, artifacts, runs, this="", allowed=ALLOWED):
        return F.plan(allowed, REPO, this, GitHub(artifacts, {r["id"]: r for r in runs}))

    def test_both_in_one_run(self):
        out, missing = self.ask([artifact("windows-x64", 1), artifact("wasm", 1)], [run(1)])
        self.assertEqual((out["run_windows"], out["run_wasm"], missing), ("1", "1", {}))

    def test_each_platform_from_its_own_run(self):
        """Lượt 1 dựng cả hai; lượt 2 chỉ phải dựng lại Windows. Trước đây WebAssembly bị tìm ở lượt của Windows và không thấy."""
        out, missing = self.ask([artifact("wasm", 1), artifact("windows-x64", 2, when="2026-12-27T12:00:00Z")], [run(1), run(2, branch="core")])
        self.assertEqual((out["run_windows"], out["run_wasm"], missing), ("2", "1", {}))

    def test_one_platform_missing(self):
        out, missing = self.ask([artifact("windows-x64", 1)], [run(1)])
        self.assertEqual((out["run_windows"], out["run_wasm"], missing), ("1", "", {"wasm": []}))

    def test_a_failed_run_with_a_package_left_is_built_again(self):
        """Lượt hỏng ở nền này vẫn có thể đã tải lên gói của nền kia. Quy trình Core từng thấy gói đó và không dựng gì, còn Build thì từ chối nó: kẹt mãi."""
        out, missing = self.ask([artifact("windows-x64", 1), artifact("wasm", 1)], [run(1, "failure")])
        self.assertEqual((out["run_windows"], out["run_wasm"]), ("", ""))
        self.assertIn("failure", missing["windows"][0])

    def test_an_older_good_run_behind_a_bad_one(self):
        out, _ = self.ask([artifact("windows-x64", 1), artifact("windows-x64", 2, when="2026-12-27T12:00:00Z"), artifact("wasm", 1)], [run(1), run(2, "cancelled")])
        self.assertEqual(out["run_windows"], "1")

    def test_expired_and_wrong_tree(self):
        out, missing = self.ask([artifact("windows-x64", 1, expired=True), artifact("wasm", 1, tree=OLD)], [run(1)])
        self.assertEqual((out["run_windows"], out["run_wasm"]), ("", ""))
        self.assertEqual(missing, {"windows": ["lượt 1: đã hết hạn"], "wasm": []})

    def test_empty(self):
        self.assertEqual(self.ask([], [])[1], {"windows": [], "wasm": []})

    def test_packages_from_elsewhere(self):
        for bad in (run(1, path=".github/workflows/try-build.yml"), run(1, repo="ai/do"), run(1, branch="thu"), run(1, None)):
            self.assertEqual(self.ask([artifact("windows-x64", 1), artifact("wasm", 1)], [bad])[0]["run_windows"], "", bad)

    def test_the_run_that_is_going_on(self):
        """Build gọi Core rồi dùng gói vừa dựng, lúc chính lượt đó chưa có kết luận. Lượt đang chạy của ai khác thì không được dùng."""
        built = [artifact("windows-x64", 9), artifact("wasm", 9)]
        now = [run(9, None, ".github/workflows/build.yml")]
        self.assertEqual(self.ask(built, now, this="9")[0]["run_wasm"], "9")
        self.assertEqual(self.ask(built, now, this="10")[0]["run_wasm"], "")

    def test_two_pushes_one_after_the_other(self):
        """Lần đẩy sau đổi cây: gói của cây trước không khớp tên, nên nền nào cũng phải dựng cho cây mới."""
        out, missing = self.ask([artifact("windows-x64", 1, tree=OLD), artifact("wasm", 1, tree=OLD)], [run(1)])
        self.assertEqual((out["tree"], set(missing)), (TREE, {"windows", "wasm"}))

    def test_nothing_patched_needs_nothing(self):
        out, missing = self.ask([], [], allowed={**ALLOWED, "patches": []})
        self.assertEqual((out["patched"], missing), (False, {}))
        out, missing = self.ask([artifact("windows-x64", 1)], [run(1)], allowed={**ALLOWED, "patches": [{"file": "x", "wasm": False}]})
        self.assertEqual((out["wasm"], out["run_wasm"], missing), (False, "", {}))

    def test_github_does_not_answer(self):
        """Không hỏi được thì dừng, không được coi là "chưa có gói" rồi dựng lại cả giờ."""
        def down(_):
            raise F.Unreachable("actions/artifacts: HTTP 502")
        said = io.StringIO()
        with mock.patch.object(F, "ask", down), mock.patch.object(F, "plan", lambda a, r, t="": F.find("x", r, t, down)), mock.patch.dict(F.os.environ, {"GITHUB_REPOSITORY": REPO}), contextlib.redirect_stderr(said), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(F.main([]), 1)
        self.assertIn("502", said.getvalue())


class Workflows(unittest.TestCase):
    """Các quy trình phải dùng đúng công cụ này, và lấy từng gói ở đúng lượt của nó."""

    def text(self, name):
        return (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")

    def test_build_takes_each_package_from_its_own_run(self):
        build = self.text("build.yml")
        for name, key in (("core-wasm-", "run_wasm"), ("core-windows-x64-", "run_windows")):
            at = build.index(f"name: {name}")
            self.assertIn(f"run-id: ${{{{ needs.check.outputs.core_{key} }}}}", build[at:at + 400], name)
        self.assertIn("uses: ./.github/workflows/core.yml", build)
        self.assertIn("tools/find_core.py --need", build)

    def test_core_builds_what_is_missing(self):
        core = self.text("core.yml")
        self.assertIn("tools/find_core.py", core)
        self.assertIn("workflow_call:", core)
        self.assertNotIn("branches: [main, core]", core, "Build gọi Core cho nhánh main; hai lượt cùng dựng một cây thì phí")


if __name__ == "__main__":
    unittest.main()
