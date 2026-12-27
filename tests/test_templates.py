# SPDX-License-Identifier: AGPL-3.0-only
"""Mẫu tài liệu: danh sách, tên, loại tệp, mã băm, chữ đọc số tiền, và cách trình bày văn bản hành chính theo Nghị định 30/2020/NĐ-CP."""
import hashlib
import io
import json
import re
import subprocess
import sys
import unicodedata
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools" / "brand"), str(ROOT / "brand" / "templates")]
import office  # noqa: E402
import templates as T  # noqa: E402

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
OFFICIAL = ("vi-cong-van", "vi-to-trinh", "vi-quyet-dinh", "vi-thong-bao", "vi-ke-hoach", "vi-giay-moi", "vi-bien-ban-hop")
MM = 1440 / 25.4


class Templates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = T.build()
        cls.rows = json.loads(cls.files["manifest.json"])["templates"]

    def part(self, key, name):
        row = next(r for r in self.rows if r["id"] == key)
        with zipfile.ZipFile(io.BytesIO(self.files[row["path"]])) as z:
            return z.read(name).decode("utf-8")

    def test_manifest_describes_every_file(self):
        self.assertEqual({r["path"] for r in self.rows} | {"manifest.json"}, set(self.files))
        self.assertEqual(len({r["id"] for r in self.rows}), len(self.rows))
        for r in self.rows:
            self.assertEqual(hashlib.sha256(self.files[r["path"]]).hexdigest(), r["sha256"])
            self.assertEqual(T.shown_name(r["path"]), r["name"])
            self.assertEqual(unicodedata.normalize("NFC", r["name"]), r["name"])
            self.assertLess(len(r["path"]), 130, "đường dẫn dài quá thì bộ cài và ZIP vướng giới hạn của Windows")
        self.assertGreaterEqual(len(self.rows), 30)

    def test_the_same_bytes_every_time(self):
        self.assertEqual(T.build(), self.files)

    def test_product_files_need_nothing_from_the_tests_folder(self):
        """Đổi gì trong tests thì không dựng lại sản phẩm (build.yml). Vậy mã sinh ra tệp của sản phẩm không được nằm trong đó."""
        code = "import sys; sys.path.insert(0, sys.argv[1]); import templates; templates.build(); print(*(m.__file__ for m in list(sys.modules.values()) if getattr(m, '__file__', None)), sep=chr(10))"
        r = subprocess.run([sys.executable, "-X", "utf8", "-c", code, str(ROOT / "tools" / "brand")], capture_output=True, text=True, encoding="utf-8", cwd=ROOT / "docs")
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        used = [Path(line) for line in r.stdout.splitlines()]
        self.assertTrue(any(p.name == "sheets.py" for p in used))
        self.assertEqual([p for p in used if (ROOT / "tests") in p.parents], [])
        self.assertIn('paths-ignore: ["**.md", "tests/**"', (ROOT / ".github/workflows/build.yml").read_text(encoding="utf-8"))

    def test_files_are_templates_without_a_person_in_them(self):
        for r in self.rows:
            with zipfile.ZipFile(io.BytesIO(self.files[r["path"]])) as z:
                self.assertIsNone(z.testzip())
                self.assertIn("template.main+xml", z.read("[Content_Types].xml").decode("utf-8"), r["id"])
                self.assertIn("<dc:creator>RaiivbovvOffice</dc:creator>", z.read("docProps/core.xml").decode("utf-8"), r["id"])
                for n in z.namelist():
                    if n.endswith((".xml", ".rels")):
                        ET.fromstring(z.read(n))

    def test_amounts_in_words(self):
        for n, want in ((0, "Không đồng."), (1, "Một đồng."), (4, "Bốn đồng."), (5, "Năm đồng."), (15, "Mười lăm đồng."), (21, "Hai mươi mốt đồng."), (24, "Hai mươi tư đồng."), (25, "Hai mươi lăm đồng."), (105, "Một trăm lẻ năm đồng."), (110, "Một trăm mười đồng."),
                        (1000, "Một nghìn đồng chẵn."), (1001, "Một nghìn không trăm lẻ một đồng."), (1950000, "Một triệu chín trăm năm mươi nghìn đồng chẵn."), (1001000, "Một triệu không trăm lẻ một nghìn đồng chẵn."), (1250000000, "Một tỷ hai trăm năm mươi triệu đồng chẵn."),
                        (1000000005, "Một tỷ không trăm lẻ năm đồng."), (3000000000000, "Ba nghìn tỷ đồng chẵn."), (3250000000000, "Ba nghìn hai trăm năm mươi tỷ đồng chẵn."), (-15000, "Âm mười lăm nghìn đồng chẵn.")):
            self.assertEqual(office.words(n), want)

    def test_official_documents_follow_the_decree(self):
        """Phụ lục I, Nghị định 30/2020/NĐ-CP: khổ A4, lề trên và dưới 20-25 mm, trái 30-35 mm, phải 15-20 mm; Times New Roman; số trang ở giữa lề trên, bỏ trang đầu."""
        for key in OFFICIAL:
            doc, styles = self.part(key, "word/document.xml"), self.part(key, "word/styles.xml")
            root = ET.fromstring(doc)
            size, edge = root.find(f".//{W}sectPr/{W}pgSz"), root.find(f".//{W}sectPr/{W}pgMar")
            self.assertEqual([round(int(size.get(W + k)) / MM) for k in ("w", "h")], [210, 297], key)
            top, right, bottom, left = (int(edge.get(W + k)) / MM for k in ("top", "right", "bottom", "left"))
            self.assertTrue(19.9 <= top <= 25.1 and 19.9 <= bottom <= 25.1 and 29.9 <= left <= 35.1 and 14.9 <= right <= 20.1, (key, top, right, bottom, left))
            self.assertIn('w:ascii="Times New Roman"', styles, key)
            self.assertEqual(set(re.findall(r'w:ascii="([^"]+)"', doc)) - {"Times New Roman", "Symbol"}, set(), key)
            sizes = {}
            for p in root.iter(W + "p"):
                text = "".join(t.text or "" for t in p.iter(W + "t"))
                r = p.find(f"{W}r/{W}rPr")
                if r is not None:
                    sizes[text] = (int(r.find(W + "sz").get(W + "val")) / 2 if r.find(W + "sz") is not None else 14, r.find(W + "b") is not None, r.find(W + "i") is not None)
            nation, motto = sizes[office.NATION], sizes[office.MOTTO]
            self.assertTrue(12 <= nation[0] <= 13 and nation[1] and not nation[2], (key, nation))
            self.assertTrue(13 <= motto[0] <= 14 and motto[1] and not motto[2], (key, motto))
            if key != "vi-bien-ban-hop":                             # biên bản không có nơi nhận
                self.assertEqual(sizes["Nơi nhận:"], (12, True, True), key)
            if key != "vi-giay-moi":                                 # giấy mời một trang
                self.assertIn("<w:titlePg/>", doc, key)
                self.assertIn("PAGE", self.part(key, next(n for n in self.names(key) if n.startswith("word/header"))))

    def names(self, key):
        row = next(r for r in self.rows if r["id"] == key)
        with zipfile.ZipFile(io.BytesIO(self.files[row["path"]])) as z:
            return z.namelist()

    def test_sheets_keep_formulas_apart_from_input(self):
        """Ô tính không được để trống giá trị sẵn, ô nhập có nền riêng."""
        for r in self.rows:
            if r["kind"] == "xlsx":
                xml = self.part(r["id"], "xl/worksheets/sheet1.xml")
                self.assertGreater(xml.count("<f>"), 0, r["id"])
                self.assertNotIn("_xludf", xml, r["id"])
                self.assertIn(f"FF{office.INPUT}", self.part(r["id"], "xl/styles.xml"), r["id"])


if __name__ == "__main__":
    unittest.main()
