# SPDX-License-Identifier: AGPL-3.0-only
"""Bộ tạo mẫu không được báo xong khi thiếu một mẫu: trình duyệt trả về 0 mà không in ra PDF, in ra một trang trắng, hay mẫu cũ còn nằm đó."""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / "m0"), str(HERE / "compat")]
import make_samples as M  # noqa: E402


def paper(*pages):
    from corpus.pdfs import Pdf
    d = Pdf("Phiếu thu")
    for lines in pages:
        p = d.page()
        for i, t in enumerate(lines):
            p.text(60, 80 + 24 * i, t)
    return d.bytes()


GOOD = paper(["PHIẾU THU TIỀN MẶT", "Họ và tên người nộp: Nguyễn Thị Ngọc Huyền"], ["Trang hai: các điều khoản kèm theo phiếu thu."])


class Samples(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def make(self, data, turn=1):
        """Trình duyệt giả: ghi data ở lần gọi thứ turn, các lần khác trả về 0 mà không ghi gì."""
        calls = []

        def run(cmd, **_):
            calls.append(cmd)
            if data is not None and len(calls) >= turn:
                Path(next(c for c in cmd if c.startswith("--print-to-pdf="))[15:]).write_bytes(data)
            return SimpleNamespace(returncode=0, stdout=b"", stderr=b"loi gi do")
        said = io.StringIO()
        with mock.patch.object(M.subprocess, "run", run), mock.patch.object(M.time, "sleep", lambda _: None), mock.patch.object(sys, "argv", ["make_samples.py", str(self.dir)]), contextlib.redirect_stdout(said):
            code = M.main()
        return code, said.getvalue(), len(calls)

    def test_four_good_files(self):
        code, said, _ = self.make(GOOD)
        self.assertEqual(code, 0, said)
        self.assertEqual({p.name for p in self.dir.iterdir()}, set(M.EXPECT))

    def test_a_browser_that_says_ok_and_writes_nothing(self):
        code, said, calls = self.make(None)
        self.assertEqual((code, calls), (1, 3))
        self.assertIn("không tạo được phieu-thu.pdf", said)

    def test_a_second_try_is_enough(self):
        self.assertEqual(self.make(GOOD, turn=2)[0], 0)

    def test_an_old_file_does_not_stand_in(self):
        (self.dir / "phieu-thu.pdf").write_bytes(GOOD)
        code, said, _ = self.make(None)
        self.assertEqual(code, 1, said)
        self.assertFalse((self.dir / "phieu-thu.pdf").exists())

    def test_wrong_pages_or_text(self):
        for data, why in ((paper(["PHIẾU THU TIỀN MẶT"]), "1 trang, phải là 2"), (paper([], []), "trang 1 thiếu"), (paper(["Trang hai: các điều khoản kèm theo phiếu thu."], ["PHIẾU THU TIỀN MẶT"]), "trang 1 thiếu"), (b"%PDF-1.7 nua", "không đọc được"), (GOOD[:400], "không đọc được")):
            code, said, _ = self.make(data)
            self.assertEqual(code, 1, why)
            self.assertIn(why, said)


if __name__ == "__main__":
    unittest.main()
