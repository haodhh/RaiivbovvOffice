# SPDX-License-Identifier: AGPL-3.0-only
"""Bảng thành phần của một bản dựng: ghi đủ, và chỉ ra đúng chỗ khác giữa hai bản."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import components  # noqa: E402


class Components(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.app, self.src = self.dir / "app", self.dir / "nguồn"
        for name, text in {"app/editors.exe": "MZ1", "app/converter/core.json": '{"patched": true, "tree": "abc"}', "app/index.html": "x", "app/editors/common/a.js": "y", "nguồn/common/package-lock.json": "{}", "nguồn/build/docker-bake.hcl": 'target "a" {}',
                           "nguồn/.docker/a.Dockerfile": "FROM node:20.1@sha256:aa AS base\nFROM base\nFROM scratch\n", "nguồn/web/package-lock.json": "{}",
                           "nguồn/core/vcpkg_installed/vcpkg/status": "Package: icu\nVersion: 74.2\nPort-Version: 1\nArchitecture: x64-windows\nStatus: install ok installed\n\nPackage: icu\nFeature: tools\nArchitecture: x64-windows\nVersion: 74.2\nStatus: install ok installed\n\nPackage: zlib\nVersion: 1.3\nArchitecture: x64-windows\nStatus: purge ok not-installed\n"}.items():
            p = self.dir / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t.invalid", *a], cwd=self.src, capture_output=True, check=True)  # noqa: E731
        git("init", "-q")
        git("remote", "add", "origin", "https://example.invalid/DesktopEditors")
        git("add", "-A")
        git("commit", "-q", "-m", "x")

    def make(self, name="a.json"):
        out = self.dir / name
        self.assertEqual(components.main([str(self.app), "--out", str(out), "--source", str(self.src), "--download", f"{self.app / 'index.html'}=https://example.invalid/tệp?x=1"]), 0)
        return out, json.loads(out.read_text(encoding="utf-8"))

    def test_everything_is_listed(self):
        _, d = self.make()
        self.assertEqual((d["core"]["tree"], d["package"]["files"], list(d["package"]["binaries"])), ("abc", 4, ["editors.exe"]))
        self.assertEqual(d["recipes"]["ports"], {"icu:x64-windows": "74.2#1"})
        self.assertEqual(d["recipes"]["images"], ["node:20.1@sha256:aa"])
        self.assertEqual(sorted(d["recipes"]["locks"]), ["build/docker-bake.hcl", "web/package-lock.json"])
        self.assertRegex(d["sources"][0]["commit"], r"^[0-9a-f]{40}$")
        self.assertEqual((d["downloads"][0]["url"], d["downloads"][0]["bytes"]), ("https://example.invalid/tệp?x=1", 1))
        self.assertNotIn(str(Path.home()), json.dumps(d))

    def test_a_change_is_named(self):
        a, _ = self.make("a.json")
        b, _ = self.make("b.json")
        self.assertEqual(components.main(["--diff", str(a), str(b)]), 0)
        (self.app / "editors.exe").write_text("MZ2", encoding="utf-8")
        (self.src / "web/package-lock.json").write_text('{"x": 1}', encoding="utf-8")
        b, new = self.make("b.json")
        found = components.diff(json.loads(a.read_text(encoding="utf-8")), new)
        self.assertEqual(sorted(w for w, _, _ in found), ["package.binaries.editors.exe.sha256", "package.sha256", "package.tree.editors.exe", "recipes.locks.web/package-lock.json"])
        self.assertEqual(components.main(["--diff", str(a), str(b)]), 1)

    def test_one_byte_in_any_resource_counts(self):
        """Số tệp không đổi, chỉ một byte ở tệp không phải DLL hay EXE."""
        for name in ("editors/web-apps/apps/x/main/locale/vi.json", "editors/sdkjs/cell/sdk-all.js", "converter/templates/VI/a.xltx", "dictionaries/vi_VN/vi_VN.dic"):
            p = self.app / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"abcdef")
        a, _ = self.make("a.json")
        for name in ("editors/web-apps/apps/x/main/locale/vi.json", "editors/sdkjs/cell/sdk-all.js", "converter/templates/VI/a.xltx", "dictionaries/vi_VN/vi_VN.dic"):
            (self.app / name).write_bytes(b"abcdeg")
            b, new = self.make("b.json")
            found = [w for w, _, _ in components.diff(json.loads(a.read_text(encoding="utf-8")), new)]
            self.assertEqual(found, ["package.sha256", f"package.tree.{name}"])
            self.assertEqual(components.main(["--diff", str(a), str(b)]), 1, name)
            (self.app / name).write_bytes(b"abcdef")
        b, _ = self.make("b.json")
        self.assertEqual(components.main(["--diff", str(a), str(b)]), 0, "chỉ khác giờ dựng thì không phải là khác")

    def test_a_record_without_the_list_of_files(self):
        """Bản ghi của những bản dựng trước chỉ có mã băm chung. Khác thì vẫn phải nói là khác."""
        a, old = self.make("a.json")
        del old["package"]["tree"]
        a.write_text(json.dumps(old), encoding="utf-8")
        (self.app / "editors/common/a.js").write_text("z", encoding="utf-8")
        _, new = self.make("b.json")
        self.assertEqual([w for w, _, _ in components.diff(old, new)], ["package.sha256", "package.tree"])


if __name__ == "__main__":
    unittest.main()
