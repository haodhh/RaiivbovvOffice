# SPDX-License-Identifier: AGPL-3.0-only
"""Chạy các bài thử viết bằng JavaScript cùng lệnh unittest, để một lệnh là đủ."""
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
NODE = os.environ.get("NODE") or shutil.which("node")


def major():
    try:
        return int(re.match(r"v(\d+)", subprocess.run([NODE, "--version"], capture_output=True, text=True).stdout)[1])
    except (OSError, TypeError):
        return 0


class Node(unittest.TestCase):
    def test_javascript(self):
        if major() < 22:
            if os.environ.get("CI"):
                self.fail("máy CI phải có Node 22 trở lên")
            self.skipTest("cần Node 22 trở lên")
        files = sorted(map(str, HERE.glob("*.test.mjs")))
        self.assertTrue(files)
        r = subprocess.run([NODE, "--test", *files], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env={**os.environ, "PYTHON": sys.executable, "PYTHONUTF8": "1"}, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout[-6000:] + r.stderr[-2000:])
        self.assertRegex(r.stdout, r"(?m)^\D*pass [1-9]\d*$", "không có bài nào chạy")


if __name__ == "__main__":
    unittest.main()
