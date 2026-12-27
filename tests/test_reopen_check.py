# SPDX-License-Identifier: AGPL-3.0-only
"""WPS tự sửa tệp hỏng mà không báo, nên phải so tới từng ô và từng đoạn."""
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fakes  # noqa: E402
import content  # noqa: E402
import reopen_check as R  # noqa: E402

HASH = {"ok": True, "before": "a", "after": "a"}


@fakes.needs_readers
class Reopen(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = fakes.samples(Path(tmp.name))
        self.doc, self.show = self.folder / "de-nghi-thanh-toan.docx", self.folder / "bao-cao.pptx"

    def heard(self, path, text=None, slides=None, sheets=None, **more):
        return {**HASH, "name": path.name, "text": text, "slides": slides, "sheets": sheets, "pages": 2, **more}

    def words(self):
        out = ""
        for b in content.read(self.doc)["blocks"]:
            out += b[1] + "\r" if b[0] == "p" else "".join("".join(c + "\r\x07" for c in r) + "\r\x07" for r in b[1])
        return out.replace("GIẤY", "\x01\rGIẤY", 1)                # WPS để một ký tự điều khiển ở chỗ của ảnh

    def test_same_text(self):
        self.assertEqual(R.check(self.doc, self.heard(self.doc, self.words()))[0], "PASS")
        slides = content.read(self.show)["slides"]
        self.assertEqual(R.check(self.show, self.heard(self.show, slides=[s + [""] for s in slides]))[0], "PASS")

    def fails(self, path, heard, *words):
        status, why, _ = R.check(path, heard)
        self.assertEqual(status, "FAIL")
        for w in words:
            self.assertIn(w, why)

    def test_differences_are_named(self):
        self.fails(self.doc, self.heard(self.doc, self.words()[:200]), "đoạn")
        self.fails(self.doc, self.heard(self.doc, self.words().replace("1.950.000", "1.950.001")), "1.950.000", "1.950.001")
        self.fails(self.show, self.heard(self.show, slides=content.read(self.show)["slides"][:1]), "số trang chiếu")
        self.fails(self.doc, {"ok": False, "error": "0xFFF4001A"}, "0xFFF4001A")
        self.fails(self.doc, {**self.heard(self.doc, self.words()), "after": "b"}, "đổi sau khi WPS mở")
        self.fails(self.doc, {**self.heard(self.doc, self.words()), "name": "[Đã sửa] a.docx"}, "phục hồi")

    def damage(self, name, edit):
        out = self.folder / name
        with zipfile.ZipFile(self.doc) as a, zipfile.ZipFile(out, "w") as b:
            for n in a.namelist():
                data = edit(n, a.read(n))
                if data is not None:
                    b.writestr(n, data)
        return out

    def test_damage_that_wps_repairs_is_still_a_failure(self):
        text = self.words()
        cut = self.folder / "cut.docx"
        cut.write_bytes(self.doc.read_bytes()[:-300])
        self.fails(cut, self.heard(cut, text), "không mở được gói")
        for name, edit, word in (("xml.docx", lambda n, d: d.replace(b"</w:p>", b"</w:q>", 1) if n == "word/document.xml" else d, "XML hỏng"),
                                 ("anh.docx", lambda n, d: None if "media" in n else d, "media/logo.png không có"),
                                 ("loai.docx", lambda n, d: d.replace(b'Extension="png"', b'Extension="jpg"') if n.startswith("[") else d, "không khai báo loại nội dung")):
            f = self.damage(name, edit)
            self.fails(f, self.heard(f, text), word)

    def test_sheet_values_formulas_and_types(self):
        source = {"sheets": [{"name": "S", "charts": 1, "cells": {"A1": {"value": ["text", "0012"]}, "B1": {"value": ["number", 12.0]}, "C1": {"formula": "SUM(B1:B2)", "value": ["number", 12.0]}}}]}

        def wps(**change):
            cells = {"A1": {"value": "0012"}, "B1": {"value": 12}, "C1": {"value": 12, "formula": "=SUM(B1:B2)"}}
            for k, v in change.items():
                cells[k] = v
            return [{"name": "S", "charts": 1, "cells": {k: v for k, v in cells.items() if v}}]
        self.assertEqual(R.compare_sheets(source, wps()), ([], 1))
        for change, where in (({"A1": {"value": 12}}, "S!A1"), ({"B1": {"value": "12"}}, "S!B1"), ({"C1": {"value": 12}}, "S!C1 công thức"),
                              ({"C1": {"value": 13, "formula": "=SUM(B1:B2)"}}, "S!C1"), ({"B1": None}, "S!B1"), ({"D1": {"value": "x"}}, "S!D1")):
            self.assertEqual(R.compare_sheets(source, wps(**change))[0][0][0], where, change)
        source["sheets"][0]["cells"]["C1"]["value"] = None
        self.assertIn("lưu sẵn giá trị", str(R.compare_sheets(source, wps())[0]))
        self.assertEqual(R.compare_sheets(source, [])[0][0][0], "danh sách trang tính")


if __name__ == "__main__":
    unittest.main()
