# SPDX-License-Identifier: AGPL-3.0-only
"""block_app.ps1 phải chặn được thật và trả lại như cũ. Phần chặn thật cần quyền quản trị nên chỉ chạy trên máy của GitHub."""
import ctypes
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

M0 = Path(__file__).resolve().parent / "m0"
WINDOWS = os.name == "nt"
READY = WINDOWS and bool(os.environ.get("CI")) and bool(ctypes.windll.shell32.IsUserAnAdmin())
PAGE = "http://www.msftconnecttest.com/connecttest.txt"


class Names(unittest.TestCase):
    def test_no_variable_reuses_a_parameter_name(self):
        """PowerShell không phân biệt hoa thường: gán $off là gán cho tham số [switch]$Off."""
        for script in sorted(M0.glob("*.ps1")):
            text = script.read_text(encoding="utf-8-sig")
            head = re.search(r"(?ms)^param\((.*?)\)\s*$", text)
            for name in re.findall(r"\[switch\]\$(\w+)", head[1] if head else ""):
                self.assertNotRegex(text[head.end():], rf"(?i)\${name}\s*=[^=]", f"{script.name}: biến trùng tên tham số -{name}")


@unittest.skipUnless(READY, "cần Windows, quyền quản trị và máy thử của GitHub")
class Block(unittest.TestCase):
    def test_blocks_only_this_folder_and_undoes_it(self):
        with tempfile.TemporaryDirectory() as folder:
            inside, outside = Path(folder) / "ứng dụng" / "thu-mang.exe", Path(os.environ["SystemRoot"]) / "System32" / "curl.exe"
            inside.parent.mkdir()
            shutil.copy2(outside, inside)

            def reaches(program):
                return subprocess.run([str(program), "-s", "-m", "8", "-o", "NUL", PAGE]).returncode == 0

            def script(what):
                r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(M0 / "block_app.ps1"), "-App", str(inside.parent), what], capture_output=True, text=True, timeout=120)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(reaches(inside), "máy thử không có mạng, không kết luận được")
            try:
                script("-On")
                self.assertFalse(reaches(inside), "chặn rồi mà vẫn ra được")
                self.assertTrue(reaches(outside), "chặn nhầm chương trình ngoài thư mục")
            finally:
                script("-Off")
            self.assertTrue(reaches(inside), "bỏ chặn rồi mà vẫn không ra được")


if __name__ == "__main__":
    unittest.main()
