# SPDX-License-Identifier: AGPL-3.0-only
"""Tải tệp cho bộ cài: thử lại có giới hạn, không bao giờ dùng tệp dở hoặc sai nội dung. Chạy chính mã trong bản vá."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PATCH = Path(__file__).resolve().parents[1] / "patches/DesktopEditors/0001-retry-downloads-for-the-installer.patch"
SHELLS = [s for s in (shutil.which("pwsh"), shutil.which("powershell")) if s]
GOOD = "ButtonNext=&Tiếp theo >\r\n".encode() * 400
BLOB = hashlib.sha1(b"blob %d\0" % len(GOOD) + GOOD).hexdigest()


def functions():
    """Các hàm mà bản vá thêm vào, lấy nguyên từ bản vá."""
    hunk = PATCH.read_text(encoding="utf-8").split("\n@@ ")[1]
    added = "\n".join(line[1:] for line in hunk.split("\n") if line.startswith("+"))
    assert re.search(r"function Invoke-WithRetry", added) and re.search(r"function Save-GitBlob", added)
    return added


class Server(BaseHTTPRequestHandler):
    hits = {}

    def do_GET(self):
        n = Server.hits[self.path] = Server.hits.get(self.path, 0) + 1
        kind = self.path.strip("/")
        if kind == "never" or (kind == "busy" and n <= 2):
            self.send_response(503)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        body = GOOD
        if kind == "wrong" and n == 1:
            body = b"x" * len(GOOD)
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if kind in ("cut", "always-cut") and (n == 1 or kind == "always-cut"):
            self.wfile.write(body[:3000])
            self.close_connection = True
            self.connection.shutdown(2)
            return
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@unittest.skipUnless(SHELLS, "cần PowerShell")
class Downloads(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Server)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def save(self, shell, kind, existing=None):
        Server.hits.clear()
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "Vietnamese.isl"
            if existing is not None:
                target.write_bytes(existing)
            script = Path(d) / "thu.ps1"
            # Không chờ thật: thời gian chờ được cộng lại để kiểm giới hạn
            script.write_text("﻿$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'; $WarningPreference = 'SilentlyContinue'; $global:waited = 0\n" + functions()
                              + "\nfunction Start-Sleep([int]$Seconds) { $global:waited += $Seconds }\n$failed = ''\n"
                              f"try {{ Save-GitBlob 'http://127.0.0.1:{self.server.server_port}/{kind}' '{target}' '{BLOB}' }} catch {{ $failed = \"$($_.Exception.Message)\" }}\n"
                              "@{ failed = $failed; waited = $global:waited } | ConvertTo-Json -Compress\n", encoding="utf-8")
            r = subprocess.run([shell, "-NoProfile", "-NonInteractive", *(["-ExecutionPolicy", "Bypass"] if os.name == "nt" else []), "-File", str(script)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
            self.assertTrue(r.stdout.strip(), r.stderr)
            out = json.loads(r.stdout.strip().splitlines()[-1])
            out.update(hits=Server.hits.get("/" + kind, 0), content=target.read_bytes() if target.is_file() else None, parts=list(Path(d).glob("*.part")))
            return out

    def test_all(self):
        for shell in SHELLS:
            with self.subTest(shell=Path(shell).stem):
                for kind, hits, waited in (("fine", 1, 0), ("busy", 3, 30), ("cut", 2, 10), ("wrong", 2, 10)):
                    r = self.save(shell, kind)
                    self.assertEqual((r["failed"], r["content"] == GOOD, r["hits"], r["waited"], r["parts"]), ("", True, hits, waited, []), kind)
                for kind in ("never", "always-cut"):
                    r = self.save(shell, kind)
                    self.assertTrue(r["failed"], kind)
                    self.assertEqual((r["content"], r["hits"], r["waited"], r["parts"]), (None, 8, 280, []), f"{kind}: hỏng hẳn thì dừng sau 8 lần, không để lại tệp nào")

    def test_failure_keeps_what_was_there(self):
        r = self.save(SHELLS[0], "never", existing=b"cu")
        self.assertEqual((bool(r["failed"]), r["content"]), (True, b"cu"))


if __name__ == "__main__":
    unittest.main()
