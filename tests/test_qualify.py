# SPDX-License-Identifier: AGPL-3.0-only
"""Kết quả chỉ được nhận khi gắn đúng gói: tráo một tệp, nhầm bản, thiếu báo cáo, ghép nhiều lượt hay chỉ chạy một phần đều không được nghiệm thu."""
import copy
import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "tools")]
import components  # noqa: E402
import qualify as Q  # noqa: E402
from test_manifest import NOTICE  # noqa: E402

COMMIT, CLEAN = "a" * 40, {"commit": "f" * 40, "changed": []}
JOBS = {
    "zip": {"name": "Bản ZIP", "form": "zip", "ci": True, "suites": {
        "một": {"name": "Bộ một", "run": ["{python}", "-c", "print('ĐẠT   việc một'); print('ĐẠT   việc hai')"]},
        "hai": {"name": "Bộ có sổ", "run": ["{python}", "-c", "import sys; print('ĐẠT   x')"], "book": "so"}}},
    "cai": {"name": "Bản cài", "form": "installer", "ci": True, "suites": {"ba": {"name": "Bộ ba", "run": ["{python}", "-c", "print('ĐẠT   việc ba')"]}}},
    "wps": {"name": "Máy có WPS", "form": "zip", "ci": False, "suites": {"bốn": {"name": "Bộ bốn", "run": ["{python}", "-c", "print('ĐẠT')"]}}},
}


class Qualify(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.app = self.dir / "app"
        for name, body in {"NOTICE": NOTICE, "editors.exe": "MZ", "editors/sdkjs/cell/sdk-all.js": "abc", "editors/web-apps/apps/x/main/locale/vi.json": '{"a": "Lưu"}'}.items():
            (self.app / name).parent.mkdir(parents=True, exist_ok=True)
            (self.app / name).write_text(body, encoding="utf-8")
        self.zip, self.exe = self.dir / "RaiivbovvOffice-0.0.1.99-windows-x64.zip", self.dir / "RaiivbovvOffice-0.0.1.99-windows-x64.exe"
        with zipfile.ZipFile(self.zip, "w") as z:
            for p in self.app.rglob("*"):
                if p.is_file():
                    z.write(p, p.relative_to(self.app).as_posix())
        self.exe.write_bytes(b"MZ bo cai")
        sums = self.dir / "SHA256SUMS.txt"
        sums.write_text("".join(f"{components.digest(p)}  {p.name}\n" for p in (self.zip, self.exe)), encoding="utf-8")
        with mock.patch.object(components, "versions", lambda paths: {str(p): "0.0.1.99|RaiivbovvOffice" for p in paths}), mock.patch.object(components, "machine", lambda: {}):
            table = components.collect(self.app, sums=sums)
        table["product"]["commit"] = COMMIT
        self.table = self.dir / "THANH-PHAN.json"
        self.table.write_text(json.dumps(table), encoding="utf-8")
        self.version = "0.0.1.99"
        for target, new in ((Q.manifest, {"machine": lambda: {"os": "thử"}, "file_version": lambda path: self.version}), (Q, {"tests_now": lambda: copy.deepcopy(CLEAN), "suites": lambda: JOBS})):
            p = mock.patch.multiple(target, **new)
            p.start()
            self.addCleanup(p.stop)

    def know(self, package=None, app=None):
        r = Q.identify("zip", app or self.app, package or self.zip, self.table)
        return r["status"], r["reason"] or ""

    # --- đúng là của gói này không
    def test_the_right_copy_is_known(self):
        self.assertEqual(self.know(), ("PASS", ""))
        for made in ("editors/sdkjs/cell/sdk-all.cache", "unins000.exe", "unins000.dat"):
            (self.app / made).write_bytes(b"x")
        (self.app / "converter").mkdir()
        (self.app / "converter/package.config").write_text("package=exe", encoding="utf-8")
        self.assertEqual(self.know(self.exe), ("PASS", ""), "bộ cài để lại chương trình gỡ")
        self.assertIn("thừa", self.know(self.zip)[1], "ZIP thì không có chương trình gỡ")

    def test_an_installed_copy_needs_the_table_of_its_build(self):
        r = Q.identify("cai", self.app, self.exe, None)
        self.assertEqual(r["status"], "BLOCKED")
        self.assertIn("bảng thành phần", r["reason"])

    def test_a_swapped_script_or_translation_is_found(self):
        for name in ("editors/sdkjs/cell/sdk-all.js", "editors/web-apps/apps/x/main/locale/vi.json"):
            was = (self.app / name).read_bytes()
            (self.app / name).write_bytes(was.replace(was[:1], b"~", 1))
            self.assertEqual(self.know(self.exe)[0], "BLOCKED")
            self.assertIn(f"khác {name}", self.know(self.exe)[1])
            (self.app / name).unlink()
            self.assertIn(f"thiếu {name}", self.know(self.exe)[1])
            (self.app / name).write_bytes(was)
        (self.app / "version.dll").write_bytes(b"la")
        self.assertIn("thừa version.dll", self.know(self.exe)[1])

    def test_an_installer_of_another_build_is_refused(self):
        other = self.dir / "RaiivbovvOffice-0.0.1.98-windows-x64.exe"
        other.write_bytes(b"MZ ban khac")
        self.assertIn("không có trong bảng thành phần", self.know(other)[1])

    def test_another_version_or_commit_is_refused(self):
        self.version = "0.0.1.98"
        self.assertIn("0.0.1.98", self.know(self.exe)[1])
        self.version = "0.0.1.99"
        (self.app / "NOTICE").write_text(NOTICE.replace(COMMIT, "b" * 40), encoding="utf-8")
        self.assertIn("bbbbbbb", self.know(self.exe)[1])

    # --- cả lượt
    def round(self, *jobs, book=True, **more):
        out, self.codes = self.dir / "kq", {}
        for key in jobs or ("zip", "cai"):
            where = out / f"ket-qua-{key}"
            if book and key == "zip":
                self.book(where / "so", [])
            package = self.zip if JOBS[key]["form"] == "zip" else self.exe
            with mock.patch("sys.stdout"), mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "", "GITHUB_STEP_SUMMARY": "", "PYTHON": sys.executable}):
                self.codes[key] = Q.main(["job", key, "--out", str(where), "--app", str(self.app), "--package", str(package), "--product", str(self.table), *more.get("args", [])])
        return out

    def book(self, folder, open_cases):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "results.json").write_text(json.dumps({"profile": "qualification", "cases": [{"id": "a.1", "status": "PASS", "required": True}, *open_cases], "verdict": {"accepted": not open_cases, "counts": {"PASS": 1}, "problems": []}}), encoding="utf-8")

    def judge(self, out, ci=True):
        verdict, code = Q.judge(out, self.table, ci)
        return code, " | ".join(verdict["wrong"]), " | ".join(verdict["missing"]), verdict

    def test_a_full_round_is_accepted_only_with_every_machine(self):
        out = self.round()
        self.assertEqual(self.codes, {"zip": 0, "cai": 0})
        code, wrong, missing, verdict = self.judge(out)
        self.assertEqual((code, wrong, missing, verdict["accepted"]), (0, "", "", False), "đủ phần của GitHub thì vẫn chưa phải nghiệm thu")
        self.assertIn("Máy có WPS", " ".join(verdict["notes"]))
        self.assertEqual(self.judge(out, ci=False)[0], 3)
        out = self.round("wps")
        code, _, _, verdict = self.judge(out, ci=False)
        self.assertEqual((code, verdict["accepted"]), (0, True))
        self.assertEqual(verdict["product"]["commit"], COMMIT)
        one = json.loads((out / "ket-qua-zip/bao-cao/một.json").read_text(encoding="utf-8"))
        self.assertEqual((one["product"]["package"], one["tests"]["commit"], one["good"], one["code"]), (self.zip.name, CLEAN["commit"], 2, 0))

    def test_a_missing_report_or_machine_is_named(self):
        out = self.round()
        (out / "ket-qua-zip/bao-cao/một.json").unlink()
        self.assertEqual(self.judge(out)[0], 3)
        self.assertIn("zip.một", self.judge(out)[2])
        out = self.round("zip")
        for f in (out / "ket-qua-cai/bao-cao").glob("*"):
            f.unlink()
        self.assertIn("cai: không có báo cáo", self.judge(out)[2])

    def test_a_partial_run_does_not_count(self):
        out = self.round()
        self.round("zip", args=["--only", "một"])
        self.assertIn("một phần", self.judge(out)[2])
        self.assertEqual(self.judge(out)[0], 3)

    def test_blocked_and_wrong_cases_are_listed_by_name(self):
        out, jobs = self.dir / "kq", copy.deepcopy(JOBS)
        for code, status, spot in ((3, "BLOCKED", 2), (1, "FAIL", 1)):
            jobs["zip"]["suites"]["hai"]["run"][2] = f"import sys; print('VƯỚNG x'); sys.exit({code})"
            with mock.patch.object(Q, "suites", lambda: jobs):
                self.book(out / "ket-qua-zip/so", [{"id": "save.full.docx", "status": status, "required": True, "reason": "cần quyền quản trị"}])
                self.round(book=False)
                result = self.judge(out)
            self.assertEqual(self.codes, {"zip": 1, "cai": 0}, "máy có bộ chưa đạt thì cả máy chưa đạt")
            self.assertEqual(result[0], code)
            self.assertIn("save.full.docx", result[spot])

    def test_a_suite_without_its_book_is_not_a_pass(self):
        out = self.round(book=False)
        self.assertIn("không có sổ kết quả", self.judge(out)[2])

    def test_results_of_two_packages_or_two_test_versions_do_not_add_up(self):
        out = self.round()
        f = out / "ket-qua-cai/bao-cao/nguon.json"
        was = json.loads(f.read_text(encoding="utf-8"))
        for change, said in ((lambda d: d["product"].update(product_sha256="0" * 64), "mã băm chung"), (lambda d: d["product"].update(package_sha256="0" * 64), "không phải của lượt dựng"),
                             (lambda d: d["tests"].update(commit="e" * 40), "bài thử"), (lambda d: d["tests"].update(changed=["tests/m0/x.mjs"]), "chưa ghi vào Git"),
                             (lambda d: d["product"].update(package="a.zip"), "phải thử bộ cài")):
            now = copy.deepcopy(was)
            change(now)
            f.write_text(json.dumps(now), encoding="utf-8")
            code, wrong, _, _ = self.judge(out)
            self.assertEqual(code, 1, said)
            self.assertIn(said, wrong)

    def test_a_copy_that_changed_during_the_tests_is_noticed(self):
        jobs = copy.deepcopy(JOBS)
        jobs["zip"]["suites"]["một"]["run"] = ["{python}", "-c", "import sys; open(sys.argv[1], 'a').write('~')", "{app}/editors/sdkjs/cell/sdk-all.js"]
        with mock.patch.object(Q, "suites", lambda: jobs):
            out = self.round("zip")
            self.assertEqual(self.codes, {"zip": 1})
            self.assertIn("không còn khớp gói", self.judge(out)[1])

    def test_the_real_list_is_sound(self):
        jobs = json.loads(Q.LIST.read_text(encoding="utf-8"))["jobs"]
        import re
        known = {"python", "powershell", "app", "package", "out", "results"}
        for key, one in jobs.items():
            self.assertTrue(one["suites"], key)
            self.assertIn(one.get("form"), ("zip", "installer") if not one.get("from") else (None,))
            for name, suite in one["suites"].items():
                self.assertLessEqual({x for a in suite["run"] for x in re.findall(r"\{(\w+)\}", a)}, known, f"{key}.{name}")
                script = next(a for a in suite["run"] if a.startswith("tests/"))
                self.assertTrue((HERE.parent / script).is_file(), script)
                self.assertRegex(name, r"^[a-z-]+$", "tên báo cáo là tên tệp")
                self.assertEqual("known_code" in suite, "known_why" in suite, "mã khác 0 được nhận thì phải nói vì sao")


if __name__ == "__main__":
    unittest.main()
