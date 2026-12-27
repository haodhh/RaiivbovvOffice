# SPDX-License-Identifier: AGPL-3.0-only
"""Tệp CSV và TSV giữ dạng của nó khi lưu: dấu ngăn cột, bảng mã, dấu ở đầu tệp, kiểu xuống dòng.

Cần trình biên dịch C++ của Visual Studio, như test_safesave.py; máy CI luôn phải có.
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_safesave import CI, WINDOWS, compiler  # noqa: E402

BOM = b"\xef\xbb\xbf"


@unittest.skipUnless(WINDOWS, "chỉ có trên Windows")
class TextFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = Path(tempfile.mkdtemp(prefix="rbv-text-"))
        cls.addClassCleanup(shutil.rmtree, cls.build, ignore_errors=True)
        cls.exe = cls.build / "textfile_test.exe"
        bat = compiler()
        if not bat:
            if CI:
                raise AssertionError("máy CI phải có trình biên dịch C++")
            raise unittest.SkipTest("máy này không có trình biên dịch C++")
        script = cls.build / "dung.cmd"
        script.write_text(f'@call "{bat}" >nul\r\n@cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /utf-8 /Fe"{cls.exe}" /Fo"{cls.build}\\\\" "{HERE / "native" / "textfile_test.cpp"}"\r\n', encoding="mbcs")
        r = subprocess.run(["cmd", "/c", str(script)], capture_output=True, text=True, errors="replace")
        if r.returncode or not cls.exe.is_file():
            raise AssertionError("không biên dịch được:\n" + r.stdout[-4000:] + r.stderr[-2000:])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "Xuất ra"
        self.dir.mkdir()

    def ask(self, what, options, *more):
        (self.dir / "o.json").write_text(options if isinstance(options, str) else json.dumps(options, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        return subprocess.run([self.exe, what, str(self.dir / "o.json"), *more], capture_output=True, timeout=30).stdout.decode("utf-8").strip()

    def keep(self, made, before):
        new, old = self.dir / "OL1.tmp", self.dir / "Bảng giá.csv"
        new.write_bytes(made)
        old.write_bytes(before)
        r = subprocess.run([self.exe, "keep", str(new), str(old)], capture_output=True, timeout=30).stdout.strip()
        self.assertEqual(old.read_bytes(), before, "không được đụng tới tài liệu")
        self.assertEqual(sorted(p.name for p in self.dir.iterdir() if p.name != "o.json"), ["Bảng giá.csv", "OL1.tmp"])
        return r == b"1", new.read_bytes()

    def test_options_of_the_opened_file_come_back(self):
        say = lambda e, d: f"<m_nCsvTxtEncoding>{e}</m_nCsvTxtEncoding><m_nCsvDelimiter>{d}</m_nCsvDelimiter>"  # noqa: E731
        opened = {"translate": {"encoding": "Bảng mã", "delimiter": "x"}, "textFile": {"encoding": 20, "delimiter": 2, "delimiterCode": 0}, "decimalSeparator": "."}
        self.assertEqual(self.ask("options", opened), say(20, 2))
        self.assertEqual(self.ask("options", opened, "tab"), say(20, 1), "đổi sang TSV thì phải là tab")
        # Bảng tính lưu thành CSV: dấu phẩy thuộc về số thì cột ngăn bằng chấm phẩy, như Excel
        self.assertEqual(self.ask("options", {"decimalSeparator": ","}), say(46, 2))
        self.assertEqual(self.ask("options", {"decimalSeparator": "."}), say(46, 4))
        self.assertEqual(self.ask("options", ""), say(46, 4))
        self.assertEqual(self.ask("options", {"textFile": {"encoding": 46, "delimiter": 0, "delimiterCode": 124}}), "<m_nCsvTxtEncoding>46</m_nCsvTxtEncoding><m_nCsvDelimiterChar>&#124;</m_nCsvDelimiterChar>")

    def test_a_file_with_a_mark_keeps_its_encoding(self):
        """TSV có dấu đầu tệp thì mở thẳng, không hỏi, nên phần soạn thảo không gửi bảng mã. Trước đây tệp UTF-16 lưu xong thành UTF-8."""
        say, old = lambda e, d: f"<m_nCsvTxtEncoding>{e}</m_nCsvTxtEncoding><m_nCsvDelimiter>{d}</m_nCsvDelimiter>", self.dir / "Bảng giá.tsv"  # noqa: E731
        for data, encoding in (("Mã\t1".encode("utf-16"), 48), (b"\xfe\xff" + "Mã\t1".encode("utf-16-be"), 49), (BOM + b"a\t1", 46), (b"a\t1", 46), (b"\xff", 46), (b"\xff\xfe", 48), (b"", 46)):
            old.write_bytes(data)
            self.assertEqual(self.ask("options", {"decimalSeparator": ","}, "tab", str(old)), say(encoding, 1), data)
        old.write_bytes("Mã\t1".encode("utf-16"))
        # Người dùng đã chọn bảng mã, hay lưu thành tệp chưa có, thì theo lựa chọn đó
        self.assertEqual(self.ask("options", {"textFile": {"encoding": 16, "delimiter": 2, "delimiterCode": 0}}, "comma", str(old)), say(16, 2))
        self.assertEqual(self.ask("options", {"textFile": {"encoding": 0, "delimiter": 2, "delimiterCode": 0}}, "comma", str(old)), say(0, 2), "số 0 là ISO-8859-6, không phải là chưa chọn")
        self.assertEqual(self.ask("options", {"textFile": {"encoding": -1, "delimiter": 2, "delimiterCode": 0}}, "comma", str(old)), say(48, 2))
        self.assertEqual(self.ask("options", {"decimalSeparator": ","}, "tab", str(self.dir / "chưa có.tsv")), say(46, 1))

    def test_the_editor_learns_that_it_is_text(self):
        for options in ({}, {"locale": 1066, "a": {"b": "}"}}):
            self.assertEqual(json.loads(self.ask("json", options)), {**options, "isTextFile": True})
        self.assertEqual(json.loads(self.ask("json", "")), {"isTextFile": True})

    def test_form_of_the_old_file(self):
        body = 'Mã;Tên\n0012;"Dòng một\nDòng hai"\n7;x\n'.encode("utf-8")
        windows = body.replace(b"\n", b"\r\n").replace("một\r\n".encode(), "một\n".encode())
        self.assertEqual(self.keep(BOM + body, BOM + b"a;b\r\n1;2\r\n"), (True, BOM + windows))
        self.assertEqual(self.keep(BOM + body, b"a;b\r\n1;2\r\n"), (True, windows), "tệp cũ không có BOM")
        self.assertEqual(self.keep(BOM + body, b"a;b\n1;2\n"), (True, body))
        self.assertEqual(self.keep(BOM + body, b"a;b\n1;2"), (True, body[:-1]), "dòng cuối không có xuống dòng")
        self.assertEqual(self.keep(body, b'"x\ny";b\r\n1;2\r\n'), (True, windows), "xuống dòng trong ô không nói gì về kiểu của tệp")
        self.assertEqual(self.keep(body, body), (True, body))

    def test_two_bytes_a_letter(self):
        for code, mark in (("utf-16-le", b"\xff\xfe"), ("utf-16-be", b"\xfe\xff")):
            made = mark + 'Mã\tTên\n0012\t"a\nb"\n'.encode(code)
            old = mark + "a\tb\r\n1\t2\r\n".encode(code)
            self.assertEqual(self.keep(made, old), (True, mark + 'Mã\tTên\r\n0012\t"a\nb"\r\n'.encode(code)), code)

    def test_nothing_to_learn_changes_nothing(self):
        body = BOM + b"a;b\n"
        self.assertEqual(self.keep(body, b""), (False, body))
        self.assertEqual(self.keep(body, b"\xff\xfea\0\n\0"), (False, body), "bảng mã khác")


if __name__ == "__main__":
    unittest.main()
