# SPDX-License-Identifier: AGPL-3.0-only
"""Hồ sơ của lượt thử phải nói đúng đang thử gói nào, và từ chối khi không biết."""
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent / "m0"))
import manifest as M  # noqa: E402

PIN = json.loads((M.ROOT / "brand" / "brand.json").read_text(encoding="utf-8"))["upstream_commit"]
NOTICE = f"""The complete corresponding source code of this version, 0.0.1 with editors
9.4.0-5, is commit {'a' * 40} of RaiivbovvOffice:
https://github.com/haodhh/RaiivbovvOffice/tree/{'a' * 40}
with these components, from https://github.com/Euro-Office, at these commits:
DesktopEditors {PIN}
sdkjs {'b' * 40}
The written offers above refer to this version.
"""


class Manifest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.app = Path(self.tmp.name) / "app"
        (self.app / "editors/sdkjs/cell").mkdir(parents=True)
        (self.app / "NOTICE").write_text(NOTICE, encoding="utf-8")
        (self.app / "a.dll").write_bytes(b"abc")
        self.zip = Path(self.tmp.name) / "goi.zip"
        with zipfile.ZipFile(self.zip, "w") as z:
            for f in ("NOTICE", "a.dll"):
                z.write(self.app / f, f)

    def collect(self, package=None, here={"os": "thử"}):
        with mock.patch.object(M, "machine", lambda: here):      # hỏi Windows mất vài giây, mà không đổi kết luận nào ở đây
            return M.collect(self.app, None, package)

    def test_known_package(self):
        data, status, why = self.collect(self.zip)
        self.assertEqual((status, why), ("PASS", None))
        self.assertEqual(data["product"]["commit"], "a" * 40)
        self.assertEqual(data["product"]["components"]["sdkjs"], "b" * 40)
        self.assertEqual(data["product"]["form"], "zip")

    def test_changed_missing_and_extra_files_are_named(self):
        (self.app / "a.dll").write_bytes(b"abd")
        self.assertIn("khác a.dll", self.collect(self.zip)[2])
        (self.app / "a.dll").unlink()
        self.assertIn("thiếu a.dll", self.collect(self.zip)[2])
        (self.app / "a.dll").write_bytes(b"abc")
        (self.app / "version.dll").write_bytes(b"la")
        self.assertIn("thừa version.dll", self.collect(self.zip)[2])

    def test_script_cache_made_by_the_app_is_listed_but_accepted(self):
        (self.app / "editors/sdkjs/cell/sdk-all.cache").write_bytes(b"x")
        data, status, _ = self.collect(self.zip)
        self.assertEqual((status, data["product"]["generated_files"]), ("PASS", ["editors/sdkjs/cell/sdk-all.cache"]))

    def test_unknown_source_is_blocked(self):
        self.assertIn("--package", self.collect()[2])
        (self.app / "NOTICE").write_text(NOTICE.replace(PIN, "c" * 40), encoding="utf-8")
        self.assertIn("đang ghim", self.collect(self.zip)[2])
        (self.app / "NOTICE").write_text("khác", encoding="utf-8")
        self.assertIn("NOTICE", self.collect(self.zip)[2])
        self.assertEqual(self.collect(self.zip)[1], "BLOCKED")
        (self.app / "NOTICE").write_text(NOTICE, encoding="utf-8")
        self.assertIn("thông tin máy", self.collect(self.zip, here={})[2])

    def test_paths_do_not_carry_the_user_name(self):
        home = str(Path.home())
        self.assertEqual(M.tidy(home + "/tai-lieu"), "~/tai-lieu")
        self.assertEqual(M.tidy("D:/x"), "D:/x")


if __name__ == "__main__":
    unittest.main()
