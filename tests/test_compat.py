# SPDX-License-Identifier: AGPL-3.0-only
"""Bộ tệp mẫu phải dựng lại được từng byte, đọc lại đúng đáp án, và bộ đọc phải nhận ra khi có gì đó bị mất."""
import hashlib
import io
import json
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / "compat"), str(HERE / "m0")]
import content  # noqa: E402
import features as F  # noqa: E402
import make  # noqa: E402
from corpus import docs, pdfs  # noqa: E402
from corpus.crypt import aes_cbc, rc4  # noqa: E402
from corpus.legacy import tcvn3, vni  # noqa: E402

LISTED = {e["id"]: e for e in json.loads(make.MANIFEST.read_text(encoding="utf-8"))["files"]}


class Corpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        cls.dir, cls.made = Path(cls.folder.name), {}
        for info, data, text in make.build():
            (cls.dir / info["file"]).write_bytes(data)
            cls.made[info["id"]] = (info, json.loads(text))

    def read(self, key):
        info, answer = self.made[key]
        return F.read(self.dir / info["file"], answer["keep"].get("password", {}).get("open", ""))

    def test_counts(self):
        count = {}
        for e in LISTED.values():
            if "set" not in e:                                        # tệp phụ không được tráo vào 120 tệp chính
                count.setdefault(e["kind"], []).append(e["origin"])
        self.assertEqual({k: len(v) for k, v in count.items()}, {"docx": 35, "xlsx": 40, "pptx": 20, "pdf": 25})
        self.assertTrue(all("real" in v and "generated" in v for v in count.values()))
        self.assertGreaterEqual(sum(e["critical"] for e in LISTED.values()), 30)
        self.assertEqual(len({e["sha256"] for e in LISTED.values() if e["sha256"]}), sum(1 for e in LISTED.values() if e["sha256"]))

    def test_same_bytes_as_recorded(self):
        """Khác một byte là bộ mẫu đã đổi: chạy make.py --write khi chủ ý đổi."""
        for key, (info, _) in self.made.items():
            self.assertEqual({k: LISTED[key][k] for k in ("sha256", "answer_sha256", "file")}, {k: info[k] for k in ("sha256", "answer_sha256", "file")}, key)

    def test_reader_agrees_with_every_answer(self):
        for key, (info, answer) in self.made.items():
            with self.subTest(key):
                self.assertEqual(F.compare(answer["keep"], self.read(key)), [], key)

    def test_packages_are_sound(self):
        for key, (info, _) in self.made.items():
            if info["kind"] != "pdf":
                self.assertEqual(content.package_faults(self.dir / info["file"]), [], key)

    def damaged(self, key, change):
        """change(tên phần, nội dung) trả về nội dung mới, hoặc None để bỏ phần đó. Trả về những chỗ bộ đọc thấy khác."""
        info, answer = self.made[key]
        out = io.BytesIO()
        touched = False
        with zipfile.ZipFile(self.dir / info["file"]) as a, zipfile.ZipFile(out, "w") as b:
            for n in a.namelist():
                old = a.read(n)
                new = change(n, old.decode("utf-8")) if n.endswith((".xml", ".rels")) else change(n, old)
                touched |= new is None or new != (old.decode("utf-8") if isinstance(new, str) else old)
                if new is not None:
                    b.writestr(n, new)
        self.assertTrue(touched, f"{key}: phép làm hỏng không đụng tới gì")
        path = self.dir / f"hong.{info['kind']}"
        path.write_bytes(out.getvalue())
        return " ".join(w for w, _, _ in F.compare(answer["keep"], F.read(path)))

    def test_losses_are_noticed(self):
        def swap(part, old, new, count=1):
            return lambda n, t: re.sub(old, new, t, count=count, flags=re.S) if n == part else t
        doc, sheet = "word/document.xml", "xl/worksheets/sheet1.xml"
        for key, change, where in (
                ("DOCX-01", swap(doc, "Hành chính đề nghị", "Hành chánh đề nghị"), "text"), ("DOCX-02", swap(doc, '<w:ilvl w:val="2"/>', '<w:ilvl w:val="1"/>'), "labels"), ("DOCX-03", swap("word/document.xml", r"TOC \\o", "XYZ"), "fields"),
                ("DOCX-04", swap(doc, '<w:vMerge w:val="restart"/>', ""), "merged"), ("DOCX-06", swap(doc, 'w:leader="dot"', ""), "tabs"), ("DOCX-07", lambda n, t: b"" if n.endswith(".png") else t, "images"), ("DOCX-09", swap(doc, r"<w:del .*?</w:del>", ""), "deleted"),
                ("DOCX-10", swap("word/comments.xml", "ký gửi chưa", "ký gởi chưa"), "comments"), ("DOCX-11", swap("word/footnotes.xml", "Bát Tràng", "Bát Tràn"), "footnotes"), ("DOCX-12", swap(doc, 'w:w="16838" w:h="11906"', 'w:w="11906" w:h="16838"'), "sections"),
                ("DOCX-13", swap(doc, 'w:num="2"', 'w:num="1"'), "sections"), ("DOCX-14", swap(doc, r"<wps:txbx>.*?</wps:txbx>", ""), "textboxes"), ("DOCX-15", swap(doc, "wrapSquare", "wrapTight"), "images"), ("DOCX-16", swap(doc, "<m:t>2a</m:t>", "<m:t>2b</m:t>"), "math"),
                ("DOCX-17", swap("word/_rels/document.xml.rels", "muc=1", "muc=2"), "links"), ("DOCX-18", swap(doc, "<w:dropDownList>.*?</w:dropDownList>", "<w:text/>"), "controls"), ("DOCX-19", swap("word/settings.xml", 'w:enforcement="1"', 'w:enforcement="0"'), "protection"),
                ("DOCX-21", swap("word/styles.xml", '<w:sz w:val="40"/>', '<w:sz w:val="30"/>'), "look"), ("DOCX-23", swap(doc, 'w:lang w:val="cs-CZ"', 'w:lang w:val="vi-VN"', 0), "langs"), ("DOCX-24", swap("word/charts/chart1.xml", "<c:v>298</c:v>", "<c:v>299</c:v>"), "charts"),
                ("DOCX-25", swap(doc, r"<o:OLEObject.*?/>", ""), "objects"), ("DOCX-28", swap(doc, r"<w:pgBorders.*?</w:pgBorders>", ""), "borders"),
                ("XLSX-01", swap(sheet, "<v>453600</v>", "<v>453601</v>"), "cells"), ("XLSX-02", swap("xl/sharedStrings.xml", ">000001<", ">1<"), "cells"), ("XLSX-05", swap("xl/worksheets/sheet2.xml", r"\$D\$61", "$D$60"), "formulas"), ("XLSX-07", swap(sheet, "<mergeCell ref=\"A1:F1\"/>", ""), "merged"),
                ("XLSX-10", swap("xl/pivotTables/pivotTable1.xml", "Tổng Doanh thu", "Doanh thu"), "pivots"), ("XLSX-11", swap(sheet, r"<conditionalFormatting sqref=\"C2.*?</conditionalFormatting>", ""), "rules"), ("XLSX-12", swap(sheet, "Nam,Nữ", "Nam"), "limits"), ("XLSX-14", swap(sheet, r"<sheetProtection.*?/>", ""), "protected"),
                ("XLSX-15", swap("xl/workbook.xml", 'state="veryHidden"', 'state="hidden"'), "sheets"), ("XLSX-15", swap(sheet, '<row r="6" hidden="1">', '<row r="6">'), "hidden_rows"), ("XLSX-16", swap("xl/workbook.xml", r"\$1:\$3", "$1:$2"), "print"), ("XLSX-17", swap("xl/styles.xml", r"\[h\]:mm", "h:mm"), "formats"),
                ("XLSX-19", swap(sheet, 't="array" ref="B8"', ""), "arrays"), ("XLSX-20", swap("xl/workbook.xml", "150000", "160000"), "names"), ("XLSX-21", swap("xl/tables/table1.xml", 'totalsRowCount="1"', ""), "tables"), ("XLSX-22", swap(sheet, r"<autoFilter.*?</autoFilter>", ""), "filters"), ("XLSX-23", swap("xl/comments1.xml", "17 giờ", "18 giờ"), "comments"),
                ("XLSX-24", lambda n, t: b"" if n.endswith(".jpeg") else t, "images"), ("XLSX-27", swap("xl/externalLinks/_rels/externalLink1.xml.rels", "bang-gia", "bang-khac"), "external"), ("XLSX-28", swap(sheet, "<x14:sparkline>.*?</x14:sparkline>", ""), "sparklines"), ("XLSX-29", swap("xl/workbook.xml", 'date1904="1"', ""), "date1904"), ("XLSX-30", swap("xl/styles.xml", 'textRotation="45"', ""), "looks"),
                ("PPTX-01", swap("ppt/slides/slide2.xml", "Bán lẻ", "Bán le"), "slides"), ("PPTX-02", swap("ppt/slides/slide1.xml", "1.500 đồng", "1.600 đồng"), "tables"), ("PPTX-04", swap("ppt/diagrams/data1.xml", "Báo giá", "Báo gía"), "diagrams"), ("PPTX-05", lambda n, t: b"" if n.endswith(".avi") else t, "media"), ("PPTX-06", swap("ppt/slides/slide2.xml", "<p:push/>", "<p:fade/>"), "transitions"),
                ("PPTX-07", swap("ppt/slides/slide1.xml", 'presetClass="entr"', 'presetClass="exit"'), "animations"), ("PPTX-08", swap("ppt/notesSlides/notesSlide1.xml", "Chào khách", "Chào"), "notes"), ("PPTX-09", swap("ppt/slides/slide3.xml", ' show="0"', ""), "hidden"), ("PPTX-10", swap("ppt/slides/_rels/slide1.xml.rels", "mau=2", "mau=3"), "links"), ("PPTX-12", swap("ppt/slides/slide1.xml", '<a:srcRect l="5000"', '<a:srcRect l="9000"'), "images"),
                ("PPTX-13", swap("ppt/comments/comment1.xml", "tháng 4", "tháng 5"), "comments"), ("PPTX-15", swap("ppt/theme/theme1.xml", "8B1E3F", "0B7A66"), "theme")):
            with self.subTest(key):
                self.assertIn(where, self.damaged(key, change), f"{key}: không nhận ra chỗ bị mất")

    def test_pdf_losses_are_noticed(self):
        for key, old, new, where in (("PDF-07", b"/V /Toi", b"/V /Off", "fields"), ("PDF-08", b"/Subtype /Ink", b"/Subtype /Fun", "notes"), ("PDF-13", b"/P -3904", b"/P -1   ", None), ("PDF-14", b"/ByteRange [0 0", b"/ByteRange [0 1", "signatures"), ("PDF-15", b"/S /H1", b"/S /H2", "tags"), ("PDF-16", b"/OFF [", b"/OFX [", "layers")):
            info, answer = self.made[key]
            data = (self.dir / info["file"]).read_bytes()
            self.assertIn(old, data, key)
            path = self.dir / "hong.pdf"
            path.write_bytes(data.replace(old, new, 1))
            try:
                found = " ".join(w for w, _, _ in F.compare(answer["keep"], F.read(path)))
            except F.Unreadable:
                found = where or "không đọc được"
            self.assertTrue(where in found if where else found, f"{key}: không nhận ra chỗ bị đổi")

    def test_signature_covers_the_file(self):
        d, _ = pdfs.chu_ky()
        d.bytes()
        import base64
        blob = base64.b64decode((HERE / "compat/corpus/chu-ky.txt").read_text(encoding="ascii"))
        self.assertIn(hashlib.sha256(d.to_sign).digest(), blob, "nội dung đã đổi, phải ký lại chu-ky.txt")


class Tools(unittest.TestCase):
    def test_ciphers(self):
        key = bytes.fromhex("603deb1015ca71be2b73aef0857d77811f352c073b6108d72d9810a30914dff4")
        self.assertEqual(aes_cbc(key, bytes(16), bytes.fromhex("6bc1bee22e409f96e93d7e117393172a")).hex(), "f3eed1bdb5d2a03c064b5a7e3db181f8")
        self.assertEqual(rc4(b"Key", b"Plaintext").hex(), "bbf316e8d940af0ad3")

    def test_old_vietnamese_codes(self):
        self.assertEqual(tcvn3("Cộng hòa xã hội chủ nghĩa Việt Nam"), "Céng hßa x· héi chñ nghÜa ViÖt Nam")
        self.assertEqual(vni("Độc lập - Tự do - Hạnh phúc"), "Ñoäc laäp - Töï do - Haïnh phuùc")

    def test_shared_formula_moves(self):
        self.assertEqual(F.moved("F3", 'ROUND(C3*$D$1,0)&"A1"&\'Tháng 1\'!B2', "F5"), 'ROUND(C5*$D$1,0)&"A1"&\'Tháng 1\'!B4')
        self.assertEqual(F.moved("B2", "LOG10(A2)+SUM(A$1:A2)", "C3"), "LOG10(B3)+SUM(B$1:B3)")

    def test_manifest_problems_stop_the_run(self):
        real = make.MANIFEST
        with tempfile.TemporaryDirectory() as d:
            data = json.loads(real.read_text(encoding="utf-8"))
            for e in data["files"]:
                if e["id"] == "DOCX-19":
                    e["sha256"] = "0" * 64
            make.MANIFEST = Path(d) / "manifest.json"
            make.MANIFEST.write_text(json.dumps(data), encoding="utf-8")
            try:
                self.assertEqual(make.main([d, "--only", "DOCX-19"]), 1)
                self.assertEqual(make.main([d, "--only", "DOCX-20"]), 0)
                self.assertEqual(make.main([d, "--only", "DOCX-30"]), 3, "thiếu tệp thật thì không được coi là đủ")
            finally:
                make.MANIFEST = real

    def test_edits_name_something_real(self):
        for key, slug, build, *_ in docs.FILES:
            made, edit = build()
            texts = [t for t in made.keep["text"] if isinstance(t, str)]
            while edit:
                self.assertEqual(sum(t == " ".join(edit["after"].split()) for t in texts), 1, f"{key}: {edit['after'][:50]}")
                edit = edit.get("then")


if __name__ == "__main__":
    unittest.main()
