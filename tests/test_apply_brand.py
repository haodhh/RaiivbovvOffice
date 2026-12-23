# SPDX-License-Identifier: AGPL-3.0-only
"""Bộ thử của công cụ thương hiệu, chạy không cần mạng: python -m unittest discover -s tests"""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools" / "brand")]
import apply_brand as A  # noqa: E402
import rules as R  # noqa: E402

BRAND = A.load_brand()
QUIET = lambda *_: None  # noqa: E731


def packed(guid):
    a = guid.split("-")
    return a[0][::-1] + a[1][::-1] + a[2][::-1] + "".join(p[::-1] for p in re.findall("..", a[3] + a[4]))


class Brand(unittest.TestCase):
    def test_upgrade_code_is_our_own_and_consistent(self):
        self.assertEqual(packed("613C8B55-AD85-48EB-AB7B-4DF735A9945F"), "55B8C31658DABE84BAB7D47F539A49F5")
        self.assertEqual(packed(BRAND["msi_upgrade_code"]), BRAND["msi_upgrade_code_packed"])
        self.assertNotEqual(BRAND["msi_upgrade_code"], "613C8B55-AD85-48EB-AB7B-4DF735A9945F")

    def test_every_placeholder_has_a_value(self):
        used = set()
        for p in [*(ROOT / "patches").rglob("*.patch"), *(ROOT / "brand" / "files").rglob("*"), ROOT / "legal" / "MODIFICATIONS.txt"]:
            if p.suffix in A.TEXT | {".patch"}:
                used |= set(re.findall(r"@([a-z][a-z_]*)@", p.read_text(encoding="utf-8")))
        for r in R.RULES:
            used |= set(re.findall(r"@([a-z][a-z_]*)@", r.repl + r.path))
        self.assertLessEqual(used, set(BRAND))

    def test_less_variables_and_hunk_headers_survive(self):
        text = "@@ -1,2 +1,2 @@ @{common-image-const-path} @nc-primary: @name@"
        self.assertEqual(A.expander(BRAND)(text), text.replace("@name@", BRAND["name"]))

    def test_app_and_installer_agree_on_the_identity(self):
        expand = A.expander(BRAND)
        iss = expand((ROOT / "brand/files/desktop-apps/package/inno/branding.iss").read_text(encoding="utf-8-sig"))
        new = [expand(r.repl) for r in R.RULES if r.path.endswith("src/defines.h")]
        for define, c_name in (("APP_MUTEX_NAME", '"RaiivbovvOffice-DesktopEditors"'), ("APPWND_CLASS_NAME", '"RaiivbovvOfficeEditorsWindowClass"'),
                               ("APP_USER_MODEL_ID", '"RaiivbovvOffice.Documents.1"')):
            self.assertRegex(iss, rf"(?m)^#define {define}\s+{re.escape(c_name)}$")
            self.assertTrue(any(c_name in line for line in new), define)
        self.assertIn(f"'{BRAND['protocol']}'", iss)

    def test_images_are_real(self):
        for p in (ROOT / "brand" / "files").rglob("*"):
            if p.suffix == ".png":
                self.assertEqual(p.read_bytes()[:8], b"\x89PNG\r\n\x1a\n", p)
            elif p.suffix == ".ico":
                head = p.read_bytes()[:6]
                self.assertEqual((head[:4], head[4]), (b"\0\0\1\0", 16), p)
            elif p.suffix == ".svg":
                text = p.read_text(encoding="utf-8")
                self.assertTrue(text.startswith("<svg") and "<text" not in text, p)

    def test_core_is_never_touched(self):
        self.assertFalse((ROOT / "patches" / "core").exists() or (ROOT / "brand" / "files" / "core").exists())
        self.assertFalse([r.path for r in R.RULES if r.path.startswith("core/")])


class TreeHandling(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_line_endings_are_kept(self):
        (self.root / "crlf.txt").write_bytes(b"a\r\nEuro\r\n")
        (self.root / "lf.txt").write_bytes(b"a\nEuro\n")
        tree = A.Tree(self.root)
        for f in ("crlf.txt", "lf.txt"):
            tree.write_text(f, tree.read(f).replace("Euro", "Raii"))
            tree.write_text(f, tree.read(f).replace("a", "b"))         # lần hai vẫn giữ kiểu xuống dòng
        tree.flush()
        self.assertEqual((self.root / "crlf.txt").read_bytes(), b"b\r\nRbii\r\n")
        self.assertEqual((self.root / "lf.txt").read_bytes(), b"b\nRbii\n")

    def test_a_rule_that_finds_something_else_stops_everything(self):
        (self.root / "x.h").write_text("Euro-Office Euro-Office", encoding="utf-8")
        tree, old = A.Tree(self.root), R.RULES
        try:
            R.RULES = [R.Rule("x.h", "Euro-Office", "@name@", 1)]
            with self.assertRaisesRegex(A.Failure, "expected 1 .* found 2"):
                A.apply_rules(tree, A.expander(BRAND), QUIET)
            R.RULES = [R.Rule("gone.h", "Euro-Office", "@name@", 1)]
            with self.assertRaisesRegex(A.Failure, "found 0 in 0 files"):
                A.apply_rules(tree, A.expander(BRAND), QUIET)
        finally:
            R.RULES = old
        self.assertEqual((self.root / "x.h").read_text(encoding="utf-8"), "Euro-Office Euro-Office")

    def test_visible_names_are_found_and_notices_are_allowed(self):
        rel = R.SRC + "defines.h"
        (self.root / rel).parent.mkdir(parents=True)
        (self.root / rel).write_text('// Euro-Office comment\n#define A "Euro-Office"\n#define C "© Ascensio System SIA, Euro-Office contributors"\n', encoding="utf-8")
        found = A.leftovers(A.Tree(self.root))
        self.assertEqual([f.split(":")[1] for f in found], ["2"])

    def test_wrong_folder_and_wrong_commit_are_refused(self):
        with self.assertRaisesRegex(A.Failure, "not a DesktopEditors checkout"):
            A.run(self.root, log=QUIET)
        (self.root / "build").mkdir()
        (self.root / "build" / "docker-bake.hcl").write_text("", encoding="utf-8")
        for args in (["init", "-q"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "x"]):
            subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)
        with self.assertRaisesRegex(A.Failure, "brand.json pins"):
            A.run(self.root, log=QUIET)


class Patches(unittest.TestCase):
    def test_patches_are_lf_and_name_existing_components(self):
        for p in (ROOT / "patches").rglob("*.patch"):
            data = p.read_bytes()
            self.assertNotIn(b"\r\n", data, p)
            self.assertIn(p.parent.name, (*A.COMPONENTS, "DesktopEditors"))
            self.assertTrue(A.patched_files(data.decode("utf-8")), p)


class About(unittest.TestCase):
    """Những điều giấy phép buộc mục Giới thiệu phải nói."""

    def test_notices(self):
        about = json.loads(A.expander(BRAND)((ROOT / "brand/files/web-apps/theme/raiivbovv/meta/about.json").read_text(encoding="utf-8")))
        text = "\n".join(b.get("text", "") for b in about["blocks"])
        for part in ("Copyright (C) Ascensio System SIA, 2009-", "Euro-Office contributors", "is a modified version of Euro-Office",
                     "based on the original ONLYOFFICE software developed by Ascensio System SIA", "not affiliated with",
                     BRAND["modified_since"], "{buildDate}", "AGPL-3.0-only", "{licenceUrl}", "WITHOUT ANY WARRANTY", "{sourceUrl}", "{modificationsUrl}"):
            self.assertIn(part, text)
        self.assertEqual(about["repos"], {BRAND["name"]: BRAND["repo"]})


if __name__ == "__main__":
    unittest.main()
