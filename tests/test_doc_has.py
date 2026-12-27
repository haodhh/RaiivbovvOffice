# SPDX-License-Identifier: AGPL-3.0-only
"""Phép so cả tài liệu sau một lần lưu: tệp còn mở được và còn chữ vừa gõ, nhưng mất bảng, công thức, ảnh hay trang thì phải thấy."""
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / "m0"), str(HERE / "compat")]
import doc_has as D  # noqa: E402
import make_samples as M  # noqa: E402

TYPED = ["q001w", "q002w chữ đệm dài"]


class Whole(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(tmp.cleanup)
        cls.dir = Path(tmp.name)
        for kind, make in (("docx", M.docx), ("xlsx", M.xlsx), ("pptx", M.pptx)):
            make(cls.dir / f"goc.{kind}")

    def change(self, kind, edits, drop=()):
        """Bản mới của tệp mẫu: sửa từng phần bằng hàm, bỏ các phần trong drop."""
        out = self.dir / f"moi.{kind}"
        with zipfile.ZipFile(self.dir / f"goc.{kind}") as a, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as b:
            for n in a.namelist():
                if n in drop:
                    continue
                data = a.read(n)
                if n in edits:
                    text = data.decode("utf-8")
                    new = edits[n](text)
                    self.assertNotEqual(new, text, f"bài kiểm không sửa được gì ở {n}")
                    data = new.encode("utf-8")
                b.writestr(n, data)
        return out

    def ask(self, kind, edits, drop=(), typed=TYPED):
        return D.whole(self.change(kind, edits, drop), self.dir / f"goc.{kind}", typed)

    def same(self, r):
        self.assertEqual((r["readable"], r["missing"], r["changed"]), (True, [], []), r)

    def lost(self, r, what):
        self.assertTrue(r["readable"], r)
        self.assertEqual(r["missing"], [])
        self.assertRegex(" ".join(r["changed"]), what)

    # ---------- văn bản ----------
    @staticmethod
    def more(x):
        return x.replace("<w:sectPr>", "".join(f'<w:p><w:r><w:rPr><w:highlight w:val="none"/></w:rPr><w:t>{t}</w:t></w:r></w:p>' for t in TYPED) + "<w:sectPr>", 1)

    def docx(self, edit=lambda x: x, others=None, **how):
        return self.ask("docx", {"word/document.xml": lambda x: self.more(edit(x)), **(others or {})}, **how)

    def test_only_the_typed_text_is_new(self):
        self.same(self.docx())
        # Ứng dụng tự cắt một đoạn dài thành hai mẩu chữ cùng kiểu, và ghi thêm thẻ rỗng
        self.same(self.docx(lambda x: x.replace("Hai bên cam kết", 'Hai bên </w:t></w:r><w:r><w:rPr></w:rPr><w:t xml:space="preserve">cam kết', 1).replace("<w:pPr>", "<w:pPr><w:pBdr></w:pBdr>", 1)))

    def test_document_that_lost_something(self):
        row = r"<w:tr>(?:(?!</w:tr>).)*Bút bi Thiên Long.*?</w:tr>"
        for edit, what in ((lambda x: re.sub(r"<w:tbl>.*?</w:tbl>", "", x), "“bảng .*thành “”"), (lambda x: re.sub(row, "", x), "Bút bi"), (lambda x: x.replace("1.950.000", "1.950.001", 1), "1.950.00"),
                           (lambda x: x.replace("<w:b/>", "", 1), "b"), (lambda x: re.sub(r"<w:drawing>.*?</w:drawing>", "", x), "drawing"), (lambda x: x.replace('<w:pgMar w:top="1134"', '<w:pgMar w:top="567"'), "pgMar"),
                           (lambda x: x.replace("Độc lập - Tự do", "Độc lập -  Tự do"), "Độc lập")):
            self.lost(self.docx(edit), what)
        self.lost(self.docx(others={"word/header1.xml": lambda x: re.sub(r"(<w:t[^>]*>)[^<]+", r"\1khác", x, count=1)}), "header1")
        self.lost(self.docx(drop=("word/header1.xml",)), "mất phần word/header1.xml")
        media = next(n for n in zipfile.ZipFile(self.dir / "goc.docx").namelist() if "media/" in n)
        out = self.change("docx", {"word/document.xml": self.more})
        with zipfile.ZipFile(out) as a:
            parts = {n: a.read(n) for n in a.namelist()}
        parts[media] = b"\x89PNG" + b"0" * 40
        with zipfile.ZipFile(out, "w") as b:
            for n, data in parts.items():
                b.writestr(n, data)
        self.lost(D.whole(out, self.dir / "goc.docx", TYPED), "media")

    def test_typed_text_must_be_whole(self):
        r = self.ask("docx", {"word/document.xml": lambda x: self.more(x).replace("chữ đệm dài", "chữ đệm")})
        self.assertEqual(r["missing"], ["q002w chữ đệm dài"])

    # ---------- bảng tính ----------
    @staticmethod
    def cells(x):
        return x.replace("</sheetData>", "".join(f'<row r="{40 + i}"><c r="A{40 + i}" t="inlineStr"><is><t>{t}</t></is></c></row>' for i, t in enumerate(TYPED)) + "</sheetData>")

    def xlsx(self, edit=lambda x: x, **how):
        return self.ask("xlsx", {"xl/worksheets/sheet1.xml": lambda x: self.cells(edit(x))}, **how)

    def test_workbook(self):
        self.same(self.xlsx())
        self.lost(self.xlsx(lambda x: x.replace("<f>SUM(F3:F7)</f>", "")), "SUM")
        self.lost(self.xlsx(lambda x: x.replace("<v>35000</v>", "<v>35001</v>")), "35001")
        self.lost(self.xlsx(lambda x: re.sub(r'<c r="C3"([^>]*?)(?: t="n")?><v>12</v></c>', r'<c r="C3"\1 t="str"><v>12</v></c>', x)), "loại=str")
        self.lost(self.xlsx(lambda x: re.sub(r"<mergeCells.*?</mergeCells>", "", x)), "mergeCell")
        self.lost(self.xlsx(lambda x: re.sub(r'<c r="B4".*?</c>', "", x)), "Phở bò")
        self.lost(self.xlsx(drop=("xl/charts/chart1.xml",)), "mất phần xl/charts/chart1.xml")
        self.lost(self.xlsx(drop=("xl/worksheets/sheet2.xml",)), "sheet2")

    # ---------- trình chiếu ----------
    def test_presentation(self):
        def more(x):
            return x.replace("</p:txBody></p:sp></p:spTree>", "".join(f'<a:p><a:r><a:rPr lang="vi-VN"/><a:t>{t}</a:t></a:r></a:p>' for t in TYPED) + "</p:txBody></p:sp></p:spTree>")
        self.same(self.ask("pptx", {"ppt/slides/slide1.xml": more}))
        # Mã của khung chữ là số ngẫu nhiên, mỗi lần lưu mỗi khác
        self.same(self.ask("pptx", {"ppt/slides/slide1.xml": lambda x: more(x).replace('id="2"', 'id="92"').replace('id="3"', 'id="93"')}))
        self.lost(self.ask("pptx", {"ppt/slides/slide1.xml": lambda x: more(x).replace("Mở thêm hai cửa hàng tại Hà Nội", "")}), "Mở thêm")
        self.lost(self.ask("pptx", {"ppt/slides/slide1.xml": more}, drop=("ppt/slides/slide2.xml",)), "slide2")
        self.lost(self.ask("pptx", {"ppt/slides/slide1.xml": lambda x: more(x).replace('sz="4000"', 'sz="2000"')}), "2000")

    # ---------- PDF ----------
    def paper(self, name, *pages, picture=True):
        from corpus.pdfs import Pdf
        d, path = Pdf("Phiếu thu"), self.dir / name
        for lines in pages:
            p = d.page()
            for i, t in enumerate(lines):
                p.text(60, 80 + 24 * i, t)
            p.rect(60, 400, 200, 80, line="0 0 0 RG")
            if picture:
                p.image(d.gray(8, 8, bytes(8)), 300, 400, 40, 40)
        path.write_bytes(d.bytes())
        return path

    def test_pdf(self):
        one, two = ["PHIẾU THU TIỀN MẶT", "Số tiền: 1.950.000 ₫"], ["Trang hai"]
        base = self.paper("goc.pdf", one, two)
        self.same(D.whole(self.paper("moi.pdf", one + TYPED, two), base, TYPED))
        self.lost(D.whole(self.paper("moi.pdf", one[:1] + TYPED, two), base, TYPED), "1.950.000")
        self.lost(D.whole(self.paper("moi.pdf", [one[0], "Số tiền: 1.950.001 ₫"] + TYPED, two), base, TYPED), "1.950.001")
        self.lost(D.whole(self.paper("moi.pdf", one + TYPED), base, TYPED), "2 trang thành 1 trang")
        self.lost(D.whole(self.paper("moi.pdf", one + TYPED, two, picture=False), base, TYPED), "ảnh")
        self.assertEqual(D.whole(self.paper("moi.pdf", one + TYPED[:1], two), base, TYPED)["missing"], TYPED[1:])

    # ---------- hỏng hẳn, và lần lưu đầu ----------
    def test_unreadable(self):
        bad = self.dir / "moi.docx"
        for data in (b"", b"PK nua tep", (self.dir / "goc.docx").read_bytes()[:3000]):
            bad.write_bytes(data)
            self.assertFalse(D.whole(bad, self.dir / "goc.docx", TYPED)["readable"])

    def test_first_save_against_the_sample(self):
        good = self.change("docx", {"word/document.xml": self.more})
        self.same(D.whole(good, self.dir / "goc.docx", TYPED, True))
        bad = self.change("docx", {"word/document.xml": lambda x: self.more(re.sub(r"<w:tbl>.*?</w:tbl>", "", x))})
        self.assertTrue(D.whole(bad, self.dir / "goc.docx", TYPED, True)["changed"])
        good = self.change("xlsx", {"xl/worksheets/sheet1.xml": self.cells})
        self.same(D.whole(good, self.dir / "goc.xlsx", TYPED, True))
        bad = self.change("xlsx", {"xl/worksheets/sheet1.xml": lambda x: self.cells(x.replace("<f>SUM(F3:F7)</f>", ""))})
        self.assertTrue(D.whole(bad, self.dir / "goc.xlsx", TYPED, True)["changed"])


if __name__ == "__main__":
    unittest.main()
