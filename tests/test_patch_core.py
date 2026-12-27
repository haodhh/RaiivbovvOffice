# SPDX-License-Identifier: AGPL-3.0-only
"""core chỉ được sửa bằng bản vá đã duyệt, và gói lõi phải được dựng từ đúng cây mã nguồn đó."""
import hashlib
import json
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import patch_core as P  # noqa: E402

DIFF = """diff --git a/TxtFile/a.cpp b/TxtFile/a.cpp
--- a/TxtFile/a.cpp
+++ b/TxtFile/a.cpp
@@ -1,2 +1,2 @@
 giu
-cu
+moi
"""


class Core(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.core, self.folder = self.root / "core", self.root / "patches"
        (self.core / "TxtFile").mkdir(parents=True)
        (self.core / "TxtFile/a.cpp").write_bytes(b"giu\ncu\n")
        (self.core / ".gitattributes").write_bytes(b"* text=auto\n")
        P.git(self.core, "init", "-q")
        P.git(self.core, "add", "-A")
        P.git(self.core, "commit", "-q", "-m", "goc")
        self.base = P.git(self.core, "rev-parse", "HEAD")
        self.folder.mkdir()
        self.write(DIFF)

    def write(self, diff, **change):
        (self.folder / "0001.patch").write_bytes(diff.encode())
        entry = {"file": "0001.patch", "sha256": hashlib.sha256(diff.encode()).hexdigest(), "paths": ["TxtFile/"], "wasm": False, "why": "vì", "test": "bài thử", **change}
        self.allowed = {"core_commit": self.base, "tree": "", "patches": [entry]}
        # Cây đúng: tính bằng một bản sao, mỗi lần một thư mục vì Windows khóa tệp của git
        copy = Path(tempfile.mkdtemp(dir=self.root)) / "core"
        subprocess.run(["git", "clone", "-q", str(self.core), str(copy)], check=True, capture_output=True)
        try:
            P.apply(copy, self.allowed, self.folder)
        except P.Refused as e:
            found = str(e).split("cây sau khi vá là ")
            self.allowed["tree"] = found[1].split(",")[0] if len(found) > 1 else ""
        self.save()

    def save(self):
        (self.folder / "allowed.json").write_text(json.dumps(self.allowed), encoding="utf-8")

    def test_patch_gives_the_recorded_tree(self):
        allowed = P.load(self.folder)
        tree = P.apply(self.core, allowed, self.folder)
        self.assertEqual((tree, (self.core / "TxtFile/a.cpp").read_bytes().replace(b"\r\n", b"\n")), (allowed["tree"], b"giu\nmoi\n"))
        self.assertEqual(P.git(self.core, "status", "--porcelain"), "")
        self.assertEqual(P.apply(self.core, allowed, self.folder), tree, "chạy lại không đổi gì")

    def test_sources_fetched_with_windows_line_endings(self):
        """Git trên máy dựng Windows đổi LF thành CRLF khi lấy mã. Đó không phải là có người sửa mã."""
        (self.core / ".gitattributes").unlink()
        P.git(self.core, "commit", "-q", "-am", "bo thuoc tinh")
        self.base = P.git(self.core, "rev-parse", "HEAD")
        self.write(DIFF)
        copy = self.root / "windows"
        subprocess.run(["git", "clone", "-q", "-c", "core.autocrlf=true", str(self.core), str(copy)], check=True, capture_output=True)
        self.assertEqual((copy / "TxtFile/a.cpp").read_bytes(), b"giu\r\ncu\r\n")
        allowed = P.load(self.folder)
        self.assertEqual(P.apply(copy, allowed, self.folder), allowed["tree"])
        self.assertEqual((copy / "TxtFile/a.cpp").read_bytes().replace(b"\r\n", b"\n"), b"giu\nmoi\n")
        (copy / "TxtFile/a.cpp").write_bytes(b"giu\r\nsua tay\r\n")
        P.git(copy, "reset", "-q", "--soft", self.base)
        self.refused("thay đổi khác", lambda: P.apply(copy, allowed, self.folder))

    def refused(self, words, call):
        with self.assertRaises(P.Refused) as e:
            call()
        self.assertIn(words, str(e.exception))

    def test_only_listed_and_unchanged_patches(self):
        (self.folder / "0001.patch").write_bytes(DIFF.replace("moi", "khac").encode())
        self.refused("đã đổi", lambda: P.load(self.folder))
        self.write(DIFF)
        (self.folder / "0002.patch").write_bytes(DIFF.encode())
        self.refused("khác các tệp đang có", lambda: P.load(self.folder))
        (self.folder / "0002.patch").unlink()
        (self.folder / "0001.patch").unlink()
        self.refused("khác các tệp đang có", lambda: P.load(self.folder))

    def test_scope_and_reason(self):
        self.write(DIFF, paths=["OdfFile/"])
        self.refused("ngoài phạm vi", lambda: P.load(self.folder))
        self.write(DIFF, why="")
        self.refused("thiếu why", lambda: P.load(self.folder))
        self.write(DIFF.replace("TxtFile", "PdfFile"), paths=["PdfFile/"])
        self.refused("WebAssembly", lambda: P.load(self.folder))

    def test_wrong_core(self):
        allowed = P.load(self.folder)
        (self.core / "TxtFile/a.cpp").write_bytes(b"giu\nkhac\n")
        self.refused("thay đổi khác", lambda: P.apply(self.core, allowed, self.folder))
        P.git(self.core, "commit", "-q", "-am", "khac")
        self.refused("bản vá viết cho", lambda: P.apply(self.core, allowed, self.folder))

    def test_tree_must_be_the_recorded_one(self):
        self.allowed["tree"] = "0" * 40
        self.save()
        self.refused("danh sách ghi", lambda: P.apply(self.core, P.load(self.folder), self.folder))

    def test_package_of_another_tree_is_refused(self):
        P.apply(self.core, P.load(self.folder), self.folder)
        pack, dest = self.root / "goi", self.root / "core-prebuilt"
        pack.mkdir()
        (self.root / "x2t.exe").write_bytes(b"moi")
        with tarfile.open(pack / "windows-x64--desktop.tar.gz", "w:gz") as t:
            t.add(self.root / "x2t.exe", "bin/x2t.exe")
        sha = hashlib.sha256((pack / "windows-x64--desktop.tar.gz").read_bytes()).hexdigest()

        def manifest(**change):
            (pack / "windows-x64--desktop.json").write_text(json.dumps({"format": 1, "tree": self.allowed["tree"], "platform": "windows-x64", "product": "desktop", "sha256": sha, "size": 1, **change}))
        manifest(tree=P.git(self.core, "rev-parse", "HEAD~1^{tree}"))
        self.refused("tree là", lambda: P.install(self.core, pack, dest, "windows-x64", "desktop"))
        manifest(sha256="0" * 64)
        self.refused("không khớp mã băm", lambda: P.install(self.core, pack, dest, "windows-x64", "desktop"))
        self.assertFalse(dest.exists())
        manifest()
        P.install(self.core, pack, dest, "windows-x64", "desktop")
        self.assertEqual((dest / "bin/x2t.exe").read_bytes(), b"moi")
        self.assertEqual(json.loads((dest / P.MARKER).read_text())["tree"], self.allowed["tree"])

    def test_the_build_says_which_core_it_has(self):
        allowed = P.load(self.folder)
        self.refused("chưa được vá", lambda: P.describe(self.core, allowed))
        self.assertEqual(P.describe(self.core, dict(allowed, patches=[]))["built_by"], "Euro-Office")
        P.apply(self.core, allowed, self.folder)
        info = P.describe(self.core, allowed)
        self.assertEqual((info["tree"], info["commit"], info["built_by"], len(info["patches"])), (allowed["tree"], self.base, "RaiivbovvOffice", 1))

    def test_patches_in_this_repository(self):
        allowed = P.load()
        self.assertRegex(allowed["core_commit"], r"^[0-9a-f]{40}$")
        for p in allowed["patches"]:
            self.assertTrue((ROOT / p["test"]).is_file(), f"{p['file']}: không có bài thử {p['test']}")


if __name__ == "__main__":
    unittest.main()
