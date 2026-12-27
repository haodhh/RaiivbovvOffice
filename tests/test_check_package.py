# SPDX-License-Identifier: AGPL-3.0-only
"""Gói thiếu tệp, sai commit, sai tên hay sai mã băm đều phải bị chặn. Dùng một gói giả nhỏ nhất có thể."""
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_package as C  # noqa: E402

BRAND = json.loads((ROOT / "brand" / "brand.json").read_text(encoding="utf-8"))
SHA = "a" * 40
NAME, REPO = BRAND["name"], BRAND["repo"]
sys.path.insert(0, str(ROOT / "tools" / "brand"))
import templates  # noqa: E402
CORE = json.loads((ROOT / "core-patches" / "allowed.json").read_text(encoding="utf-8"))


def build(folder):
    """Một thư mục cài giả qua được mọi mục kiểm."""
    text = {
        "NOTICE": f"{NAME} is a modified version of Euro-Office ONLYOFFICE Ascensio System SIA {REPO}/tree/{SHA}",
        "MODIFICATIONS.txt": f"Modifications to {NAME} {BRAND['modified_since']}", "LICENSE": "Additional Terms",
        "index.html": f"{NAME} is a modified version of Euro-Office {REPO}/commit/{SHA}",
        **{f"editors/web-apps/apps/{e}/main/index.html": f"<title>{NAME}</title>" for e in C.EDITORS},
        **{f"editors/web-apps/apps/{e}/main/app.js": NAME for e in C.EDITORS},
        **{f"editors/sdkjs/{e}/sdk-all.js": NAME for e in ("word", "cell", "slide")},
        "converter/templates/EN/a.docx": "x",
        "dictionaries/vi_VN/vi_VN.dic": "12\nhóa\nhoá\nxóa\nxoá\nkhóa\nhủy\ntùy\nủy\nthủy\nthỏa\nquý\ntoán\n",
        "converter/core.json": json.dumps({"tree": CORE["tree"], "commit": CORE["core_commit"], "patches": [{"file": p["file"], "sha256": p["sha256"]} for p in CORE["patches"]]}),
    }
    for name in [*C.COMMON, *C.WINDOWS, *text, *(f"fonts/{i}.ttf" for i in range(2000))]:
        p = Path(folder) / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text.get(name, "x"), encoding="utf-8")
    for name, data in templates.build().items():
        dst = Path(folder) / "converter/templates" / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
    for ours in (ROOT / "brand/files/document-templates/new").rglob("new.*"):
        dst = Path(folder) / "converter/empty" / ours.parent.name / ours.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ours, dst)
    return Path(folder)


class Package(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.app = build(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def faults(self, commit=SHA):
        return C.check(C.Folder(self.app), True, commit)[0]

    def changed(self, name, content=None):
        """Lỗi khi một tệp bị bỏ đi hoặc đổi nội dung, rồi trả lại như cũ."""
        p = self.app / name
        old = p.read_bytes()
        try:
            p.unlink() if content is None else p.write_text(content, encoding="utf-8")
            return "\n".join(self.faults())
        finally:
            p.write_bytes(old)

    def test_good_package(self):
        self.assertEqual(self.faults(), [])

    def test_missing_files(self):
        for name in ("Qt6Core.dll", "libcef.dll", "converter/x2t.exe", "NOTICE", "MODIFICATIONS.txt", "LICENSE", "dictionaries/vi_VN/vi_VN.dic",
                     *(f"editors/web-apps/apps/{e}/main/locale/{lang}.json" for e in C.EDITORS for lang in ("vi", "cs"))):
            self.assertIn(name, self.changed(name), name)

    def test_wrong_commit(self):
        self.assertIn("cần bbbbbbbbbbbb", "\n".join(self.faults("b" * 40)))
        self.assertIn("commit", self.changed("NOTICE", f"{NAME} is a modified version of Euro-Office ONLYOFFICE Ascensio System SIA {REPO}/tree/"))

    def test_old_core_is_refused(self):
        if CORE["patches"]:
            self.assertIn("bản vá", self.changed("converter/core.json", json.dumps({"commit": CORE["core_commit"], "tree": "0" * 40, "patches": []})))
        self.assertIn("lõi trong gói", self.changed("converter/core.json", json.dumps({"commit": "0" * 40})))
        self.assertIn("lõi trong gói", self.changed("converter/core.json"))

    def test_vietnamese_dictionary_knows_both_spellings(self):
        self.assertIn("thiếu: hóa, xóa", self.changed("dictionaries/vi_VN/vi_VN.dic", "10\nhoá\nxoá\nkhóa\nhủy\ntùy\nủy\nthủy\nthỏa\nquý\ntoán\n"))

    def test_upstream_names_and_templates(self):
        self.assertIn("tiêu đề", self.changed("editors/web-apps/apps/pdfeditor/main/index.html", "<title>Euro-Office</title>"))
        self.assertIn("mẫu trống", self.changed("converter/empty/vi-VN/new.docx", "bản gốc"))
        (self.app / "converter/templates/DE").mkdir()
        (self.app / "converter/templates/DE/a.docx").write_text("x")
        self.assertIn("bộ mẫu", "\n".join(self.faults()))
        shutil.rmtree(self.app / "converter/templates/DE")

    def test_vietnamese_templates_are_the_declared_ones(self):
        first = next(k for k in templates.build() if k.startswith("VI/Documents"))
        self.assertIn("mẫu tiếng Việt", self.changed(f"converter/templates/{first}"))
        self.assertIn("mẫu tiếng Việt", self.changed(f"converter/templates/{first}", "khác"))
        self.assertIn("mẫu tiếng Việt", self.changed("converter/templates/manifest.json", "{}"))
        extra = self.app / "converter/templates/VI/Documents/la.dotx"
        extra.write_text("x")
        self.assertIn("mẫu tiếng Việt", "\n".join(self.faults()))
        extra.unlink()


class Files(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.names = [f"{NAME}-0.0.1-5-windows-x64.{e}" for e in ("zip", "exe")]
        for n in self.names:
            (self.folder / n).write_bytes(n.encode())
        self.sums({n: hashlib.sha256(n.encode()).hexdigest() for n in self.names})

    def sums(self, table):
        (self.folder / "SHA256SUMS.txt").write_bytes("".join(f"{h}  {n}\n" for n, h in table.items()).encode())

    def faults(self, **kw):
        return "\n".join(C.check_files(self.folder, **kw)[0])

    def test_good(self):
        self.assertEqual(self.faults(), "")
        (self.folder / self.names[0]).unlink()
        self.assertEqual(self.faults(expect=("exe",)), "")
        self.assertIn("thiếu gói .zip", self.faults())

    def test_wrong_hash(self):
        (self.folder / self.names[1]).write_bytes(b"sua mot byte")
        self.assertIn("mã băm", self.faults())

    def test_right_hash_under_another_name(self):
        # Mã băm có trong danh sách nhưng ở dòng của tệp khác: so chung cả tệp thì sẽ lọt
        a, b = (hashlib.sha256(n.encode()).hexdigest() for n in self.names)
        self.sums({self.names[0]: b, self.names[1]: a})
        self.assertEqual(self.faults().count("mã băm"), 2)

    def test_wrong_name_and_missing_list(self):
        (self.folder / self.names[1]).rename(self.folder / "setup.exe")
        self.assertIn("quy ước", self.faults())
        (self.folder / "SHA256SUMS.txt").write_text("abc  x\n")
        self.assertIn("không hợp lệ", self.faults())
        (self.folder / "SHA256SUMS.txt").unlink()
        self.assertIn("không có SHA256SUMS.txt", self.faults())


if __name__ == "__main__":
    unittest.main()
