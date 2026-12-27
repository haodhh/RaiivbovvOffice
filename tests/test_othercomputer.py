# SPDX-License-Identifier: AGPL-3.0-only
"""Đường dẫn nào dẫn tới máy khác: phép nhận biết trong lõi, lấy nguyên từ các bản vá rồi biên dịch riêng.

Windows gửi tên đăng nhập và mã băm mật khẩu tới mọi máy mà nó mở tệp ở đó, nên bỏ sót một cách viết là còn một lỗ hổng.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_safesave import CI, WINDOWS, compiler  # noqa: E402

NAME = "DesktopEditor/common/OtherComputer.h"
HOME, SHARE = "C:\\Users\\A\\x.docx", "\\\\kho\\chung\\x.docx"
CASES = [
    # đường dẫn, tệp của mình, có phải máy khác
    ("C:\\a\\b.png", HOME, 0), ("b.png", HOME, 0), ("..\\b.png", HOME, 0), ("/a/b.png", HOME, 0), ("\\a\\b.png", HOME, 0), ("", HOME, 0),
    ("\\\\?\\C:\\rat dai\\b.png", HOME, 0), ("\\\\.\\C:\\b.png", HOME, 0), ("\\??\\C:\\b.png", HOME, 0),
    ("\\\\may\\a\\b.png", HOME, 1), ("//may/a/b.png", HOME, 1), ("/\\may\\a", HOME, 1), ("\\/may/a", HOME, 1), ("\\\\\\may\\a", HOME, 1), ("\\\\127.0.0.1\\a\\b.png", HOME, 1),
    ("\\\\may@80\\a\\b.png", HOME, 1), ("\\\\may@SSL@443\\DavWWWRoot\\b.png", HOME, 1),
    ("\\\\?\\UNC\\may\\a\\b.png", HOME, 1), ("\\\\.\\UNC\\may\\a", HOME, 1), ("\\??\\UNC\\may\\a", HOME, 1), ("\\\\?\\unc\\may\\a", HOME, 1), ("//?/UNC/may/a", HOME, 1),
    ("\\\\.\\pipe\\x", HOME, 1), ("\\\\?\\GLOBALROOT\\Device\\Mup\\may\\a", HOME, 1),
    ("\\\\kho\\chung\\anh\\b.png", SHARE, 0), ("//KHO/chung/b.png", SHARE, 0), ("\\\\?\\UNC\\kho\\chung\\b.png", SHARE, 0), ("\\\\khac\\chung\\b.png", SHARE, 1), ("C:\\a.png", SHARE, 0),
]


@unittest.skipUnless(WINDOWS, "chỉ có trên Windows")
class OtherComputer(unittest.TestCase):
    def header(self, folder):
        """Tệp sau khi áp mọi bản vá lõi có đụng tới nó."""
        for p in sorted((HERE.parent / "core-patches").glob("*.patch")):
            data = p.read_bytes().replace(b"\r\n", b"\n")
            if f"b/{NAME}\n".encode() in data:
                r = subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "--whitespace=nowarn", f"--include={NAME}", "-"], input=data, cwd=folder, capture_output=True)
                self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        return folder / NAME

    def test_every_way_to_write_it(self):
        bat = compiler()
        if not bat:
            if CI:
                self.fail("máy CI phải có trình biên dịch C++")
            self.skipTest("máy này không có trình biên dịch C++")
        folder = Path(tempfile.mkdtemp(prefix="rbv-other-"))
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        header = self.header(folder)
        (header.parent / "Path.h").write_text("#include <string>\n", encoding="ascii")
        exe = folder / "t.exe"
        script = folder / "dung.cmd"
        script.write_text(f'@call "{bat}" >nul\r\n@cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /utf-8 /I"{header.parent}" /Fe"{exe}" /Fo"{folder}\\\\" "{HERE / "native" / "othercomputer_test.cpp"}"\r\n', encoding="mbcs")
        r = subprocess.run(["cmd", "/c", str(script)], capture_output=True, text=True, errors="replace")
        self.assertTrue(exe.is_file(), r.stdout[-3000:] + r.stderr[-1000:])
        r = subprocess.run([exe], input="".join(f"{a}|{b}\n" for a, b, _ in CASES).encode("ascii"), capture_output=True, timeout=30)
        got = r.stdout.decode().split()
        self.assertEqual([(c, int(g)) for c, g in zip(CASES, got) if c[2] != int(g)], [])
        self.assertEqual(len(got), len(CASES))


if __name__ == "__main__":
    unittest.main()
