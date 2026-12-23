# SPDX-License-Identifier: AGPL-3.0-only
import sys
import tempfile
import unicodedata
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "m0"))
import typing_kit as T  # noqa: E402

LETTERS = "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"


class Kit(unittest.TestCase):
    def test_twenty_sentences_cover_every_letter(self):
        self.assertEqual(len(T.SENTENCES), 20)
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

    def test_dash_is_told_apart_from_wrong_letters(self):
        want = "Độc lập - Tự do - Hạnh phúc"
        self.assertTrue(T.only_dash(want, "Độc lập – Tự do – Hạnh phúc"))
        self.assertFalse(T.only_dash(want, want))
        self.assertFalse(T.only_dash(want, "Độc lập – Tự do – Hạnh phuc"))
        self.assertFalse(T.only_dash(want, ""))

    def _zip(self, name, part, body):
        p = Path(self.tmp.name) / name
        with zipfile.ZipFile(p, "w") as z:
            z.writestr(part, body)
        return p

    def test_check_finds_lost_and_doubled_letters(self):
        w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
        with tempfile.TemporaryDirectory() as d:
            self.tmp = type("D", (), {"name": d})
            def doc(sentences):
                return f"<w:document {w}><w:body>" + "".join(f"<w:p><w:r><w:t>{s[:5]}</w:t></w:r><w:r><w:t>{s[5:]}</w:t></w:r></w:p>" for s in sentences) + "</w:body></w:document>"
            self.assertEqual(T.check(self._zip("ok.docx", "word/document.xml", doc(T.SENTENCES))), [])
            broken = list(T.SENTENCES)
            broken[0] = broken[0].replace("Cộng", "Cộộng")
            broken[1] = broken[1].replace("phúc", "phuc")
            self.assertEqual([b[0] for b in T.check(self._zip("bad.docx", "word/document.xml", doc(broken)))], T.SENTENCES[:2])
            decomposed = [unicodedata.normalize("NFD", s) for s in T.SENTENCES]
            self.assertEqual(T.check(self._zip("nfd.docx", "word/document.xml", doc(decomposed))), [])


if __name__ == "__main__":
    unittest.main()
