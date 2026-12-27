# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import io
import json
import sys
import tempfile
import unicodedata
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fakes  # noqa: E402
import report  # noqa: E402
import typing_kit as T  # noqa: E402

LETTERS = "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
WORD = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
SHEET = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
DRAWING = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
DASH = "Độc lập - Tự do - Hạnh phúc"


class Kit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def pack(self, name, parts):
        with zipfile.ZipFile(self.folder / name, "w") as z:
            for part, body in parts.items():
                z.writestr(part, body)
        return self.folder / name

    def doc(self, paragraphs, name="a.docx"):
        return self.pack(name, {"word/document.xml": f"<w:document {WORD}><w:body>" + "".join(
            f"<w:p><w:r><w:t>{s[:5]}</w:t></w:r><w:r><w:t>{s[5:]}</w:t></w:r></w:p>" for s in paragraphs) + "</w:body></w:document>"})

    def book(self, column, texts, row=1, name="a.xlsx"):
        cells = "".join(f'<row r="{row + i}"><c r="{column}{row + i}" t="inlineStr"><is><t>{t}</t></is></c></row>' for i, t in enumerate(texts))
        return self.pack(name, {"xl/workbook.xml": f"<workbook {SHEET}/>", "xl/worksheets/sheet1.xml": f"<worksheet {SHEET}><sheetData>{cells}</sheetData></worksheet>"})

    def wrong(self, *args, **kw):
        r = T.compare(*args, **kw)
        self.assertFalse(T.passed(r))
        return [b["want"] for b in r["wrong"]]

    def test_twenty_sentences_cover_every_letter(self):
        self.assertEqual((len(T.SENTENCES), len(T.CELLS)), (report.CATALOG["sentences"], report.CATALOG["cells"]))
        self.assertEqual(len(set(T.SENTENCES)), 20)
        used = set(unicodedata.normalize("NFC", "".join(T.SENTENCES)).lower())
        self.assertEqual(sorted(set(LETTERS) - used), [])

    def test_keys(self):
        self.assertEqual(T.keys("Tiếng Việt", "telex"), "Tieengs Vieetj")
        self.assertEqual(T.keys("Tiếng Việt", "vni"), "Tie6ng1 Vie6t5")
        self.assertEqual(T.keys("ĐƯỜNG", "telex"), "DDUWOWNGF")
        self.assertEqual(T.keys("đường 12", "vni"), "d9u7o7ng2 12")
        for s in T.SENTENCES:
            for m in ("telex", "vni"):
                self.assertTrue(T.keys(s, m).isascii(), s)

    def test_cells_are_typed_while_the_cell_above_is_suggested(self):
        for above, below in zip(T.CELLS[:-1:2], T.CELLS[1::2]):
            # Bỏ dấu đi thì chữ đầu của hai ô trùng nhau, nên ô trên được gợi ý ngay khi đang gõ ô dưới
            plain = lambda s: "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c)).replace("đ", "d").replace("Đ", "D")  # noqa: E731
            self.assertEqual(plain(above)[0], plain(below)[0])
            self.assertFalse(below.startswith(above[:len(below)]))
        self.assertEqual(T.keys("Công⌫", "telex"), "Coong⌫")
        good = [c.replace("⌫", "") for c in T.CELLS]
        self.assertTrue(T.passed(T.compare(self.book("K", good, 2), T.CELLS, "K2")))
        self.assertEqual(self.wrong(self.book("K", ["Côộng" if c == "Cộng" else c for c in good], 2), T.CELLS, "K2"), ["Cộng"])

    def test_cells_must_be_in_their_own_places(self):
        good = [c.replace("⌫", "") for c in T.CELLS]
        self.assertEqual(len(self.wrong(self.book("K", good, 3), T.CELLS, "K2")), 13)
        self.assertEqual(len(self.wrong(self.book("L", good, 2), T.CELLS, "K2")), 13)
        self.assertEqual(self.wrong(self.book("K", good[:2] + [good[3], good[2]] + good[4:], 2), T.CELLS, "K2"), good[2:4])
        r = T.compare(self.book("K", good + ["thừa"], 2), T.CELLS, "K2")
        self.assertEqual((r["right"], T.passed(r)), (13, False))
        with self.assertRaises(ValueError):
            T.compare(self.book("K", good, 2), T.CELLS, "2K")

    @fakes.needs_readers
    def test_text_already_in_the_sample_does_not_count(self):
        typed = [s.replace("phúc", "phuc") if s == DASH else s for s in T.SENTENCES]
        self.assertEqual(self.wrong(self.doc(["CỘNG HÒA XÃ HỘI", DASH, "nội dung cũ", *typed, ""])), [DASH])
        samples = fakes.samples(self.folder / "mau")
        for name in report.CATALOG["samples"].values():
            at = "A40" if name.endswith("xlsx") else None
            r = T.compare(samples / name, at=at)
            self.assertEqual((r["right"], T.passed(r)), (0, False), name)

    def test_order_and_repeats(self):
        r = T.compare(self.doc(["cũ", *T.SENTENCES[1::-1], *T.SENTENCES[2:]]))
        self.assertEqual((r["right"], r["problems"]), (20, ["đủ câu nhưng sai thứ tự"]))
        self.assertEqual(self.wrong(self.doc([*T.SENTENCES, T.SENTENCES[-1]])), [T.SENTENCES[0], T.SENTENCES[-1]])
        self.assertEqual(self.wrong(self.doc(T.SENTENCES[:-1])), [T.SENTENCES[-1]])

    def test_check_finds_lost_and_doubled_letters(self):
        self.assertTrue(T.passed(T.compare(self.doc(T.SENTENCES))))
        broken = list(T.SENTENCES)
        broken[0] = broken[0].replace("Cộng", "Cộộng")
        broken[1] = broken[1].replace("phúc", "phuc")
        self.assertEqual(self.wrong(self.doc(broken)), T.SENTENCES[:2])

    def test_decomposed_letters_are_reported(self):
        r = T.compare(self.doc([unicodedata.normalize("NFD", s) for s in T.SENTENCES]))
        self.assertEqual((r["right"], T.passed(r)), (20, False))
        self.assertIn("tách dấu", r["problems"][0])

    def test_dash_is_told_apart_from_wrong_letters(self):
        self.assertTrue(T.only_dash(DASH, "Độc lập – Tự do – Hạnh phúc"))
        self.assertFalse(T.only_dash(DASH, DASH))
        self.assertFalse(T.only_dash(DASH, "Độc lập – Tự do – Hạnh phuc"))
        self.assertFalse(T.only_dash(DASH, ""))
        r = T.compare(self.doc([s.replace(" - ", " – ") for s in T.SENTENCES]))
        self.assertTrue(T.passed(r))
        self.assertEqual([(b["want"], b["got"]) for b in r["dash"]], [(DASH, "Độc lập – Tự do – Hạnh phúc")])
        self.assertEqual(T.compare(self.doc(T.SENTENCES))["dash"], [])

    @fakes.needs_readers
    def test_slides_and_pdf(self):
        slide = "<p:sld xmlns:p='x' " + DRAWING + ">" + "".join(f"<a:p><a:r><a:t>{s}</a:t></a:r></a:p>" for s in ["Tiêu đề", *T.SENTENCES]) + "</p:sld>"
        other = f"<p:sld xmlns:p='x' {DRAWING}><a:p><a:r><a:t>Trang sau</a:t></a:r></a:p></p:sld>"
        self.assertTrue(T.passed(T.compare(self.pack("a.pptx", {"ppt/slides/slide1.xml": slide, "ppt/slides/slide2.xml": other}))))
        self.assertEqual(len(self.wrong(self.pack("b.pptx", {"ppt/slides/slide1.xml": other, "ppt/slides/slide2.xml": slide}))), 20)
        pdf = self.folder / "a.pdf"
        fakes.pdf(pdf, [["PHIẾU THU", *T.SENTENCES], ["Trang hai"]])
        self.assertTrue(T.passed(T.compare(pdf)))
        fakes.pdf(pdf, [["PHIẾU THU"], ["Trang hai"]])
        self.assertEqual(len(self.wrong(pdf)), 20)

    @fakes.needs_readers
    def test_broken_file_is_a_failure_with_a_reason(self):
        for name, data in (("a.docx", b"PK\x03\x04hong"), ("a.pdf", b"%PDF-1.7\n"), ("a.xlsx", b"")):
            (self.folder / name).write_bytes(data)
            r = T.compare(self.folder / name, at="A1" if name.endswith("xlsx") else None)
            self.assertEqual((r["right"], len(r["wrong"]), T.passed(r)), (0, 20, False), name)
            self.assertIn("không đọc được", r["problems"][0])

    def test_command_line(self):
        def call(*argv):
            with contextlib.redirect_stdout(io.StringIO()) as said:
                code = T.main(list(map(str, argv)))
            return code, said.getvalue()
        good = self.doc(T.SENTENCES)
        self.assertEqual(len(call("keys", "telex")[1].splitlines()), 20)
        self.assertEqual(len(call("keys", "vni", "o")[1].splitlines()), 13)
        for wrong in (["keys", "telex", "khac"], ["keys", "viqr"], ["check"], ["check", "--o"], ["check", "--la", good], ["check", "--at"], []):
            self.assertEqual(call(*wrong)[0], 2, wrong)
        code, said = call("check", "--json", good)
        self.assertEqual((code, json.loads(said)[0]["right"]), (0, 20))
        self.assertEqual(call("check", self.doc(T.SENTENCES[:3], "b.docx"))[0], 1)
        with mock.patch.dict(sys.modules, {"pypdfium2": None}):
            self.assertEqual(call("check", self.folder / "a.pdf")[0], 3)


if __name__ == "__main__":
    unittest.main()
