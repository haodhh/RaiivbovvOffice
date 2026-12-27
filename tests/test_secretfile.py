# SPDX-License-Identifier: AGPL-3.0-only
"""Tệp làm việc của tài liệu có mật khẩu: không còn chữ nào đọc được trên đĩa, sai mật khẩu thì không mở được, và không bao giờ mất chữ đã gõ.

Cần trình biên dịch C++ của Visual Studio, như test_safesave.py; máy CI luôn phải có.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_safesave import CI, WINDOWS, compiler  # noqa: E402

RIGHT, WRONG = "Mật khẩu số 1", "Mật khẩu số 2"
BODY = ("DOCY;v5;" + "Hợp đồng mật giữa hai bên. " * 4000).encode("utf-8")
FIRST = '"65;AgAAADEA","73;CgAAAHQAZQB4AHQA",'


@unittest.skipUnless(WINDOWS, "chỉ có trên Windows")
class SecretFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = Path(tempfile.mkdtemp(prefix="rbv-secret-"))
        cls.addClassCleanup(shutil.rmtree, cls.build, ignore_errors=True)
        cls.exe = cls.build / "secretfile_test.exe"
        bat = compiler()
        if not bat:
            if CI:
                raise AssertionError("máy CI phải có trình biên dịch C++")
            raise unittest.SkipTest("máy này không có trình biên dịch C++")
        script = cls.build / "dung.cmd"
        script.write_text(f'@call "{bat}" >nul\r\n@cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /utf-8 /Fe"{cls.exe}" /Fo"{cls.build}\\\\" "{HERE / "native" / "secretfile_test.cpp"}"\r\n', encoding="mbcs")
        r = subprocess.run(["cmd", "/c", str(script)], capture_output=True, text=True, errors="replace")
        if r.returncode or not cls.exe.is_file():
            raise AssertionError("không biên dịch được:\n" + r.stdout[-4000:] + r.stderr[-2000:])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "DE_1 thư mục"
        (self.dir / "changes").mkdir(parents=True)
        self.body, self.changes = self.dir / "Editor.bin", self.dir / "changes" / "changes0.json"
        self.body.write_bytes(BODY)
        self.running = None

    def start(self, password=RIGHT):
        self.running = p = subprocess.Popen([self.exe, "start", str(self.dir), password], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.wait, 10)
        self.addCleanup(p.stdin.close)
        self.assertEqual(p.stdout.readline().strip(), b"1")

    def tell(self, order):
        self.running.stdin.write(order.encode("utf-8") + b"\n")
        self.running.stdin.flush()
        return self.running.stdout.readline().decode("utf-8").rstrip("\r\n")

    def crash(self):
        self.running.kill()
        self.running.wait()

    def open(self, *passwords):
        return subprocess.run([self.exe, "open", str(self.dir), *passwords], capture_output=True).stdout.strip() == b"1"

    def readable(self):
        """Mọi tệp còn đọc được một đoạn nội dung."""
        words = [w for t in ("Hợp đồng mật", "65;AgAAADEA", "CgAAAHQ", "thêm sau") for w in (t.encode("utf-8"), t.encode("utf-16-le"))]
        return [str(p.relative_to(self.dir)) for p in self.dir.rglob("*") if p.is_file() and any(w in p.read_bytes() for w in words)]

    def test_nothing_readable_is_left(self):
        (self.dir / "params_to.xml").write_text("<m_sSavePassword>Hợp đồng mật</m_sSavePassword>", encoding="utf-8")
        self.start()
        self.assertEqual(self.tell("add " + FIRST), "1")
        self.assertEqual(self.tell('add "thêm sau",'), "1")
        self.crash()
        self.assertEqual(self.readable(), [])
        self.assertFalse(self.body.exists() or self.changes.exists())
        self.assertFalse(self.open(WRONG))
        self.assertFalse(self.body.exists() or self.changes.exists(), "sai mật khẩu thì không được để lại gì")
        self.assertTrue(self.open(WRONG, RIGHT))
        self.assertEqual((self.body.read_bytes(), self.changes.read_text(encoding="utf-8")), (BODY, FIRST + '"thêm sau",'))
        subprocess.run([self.exe, "close", str(self.dir)], check=True)
        self.assertEqual(self.readable(), [])
        self.assertTrue(self.open(RIGHT), "bản niêm phong vẫn còn sau khi bộ chuyển dùng xong")

    def test_changes_are_cut_back_like_undo(self):
        self.changes.write_text(FIRST, encoding="utf-8")
        self.start()
        self.assertEqual(self.tell("read"), FIRST)
        self.tell('add "1;hai",')
        keep = '"65;AgAAADEA",'
        self.assertEqual(self.tell(f"cut {len(keep)}"), "1")
        self.tell('add "2;ba",')
        self.assertEqual(self.tell("read"), '"65;AgAAADEA","2;ba",')
        self.crash()
        self.assertTrue(self.open(RIGHT))
        self.assertEqual(self.changes.read_text(encoding="utf-8"), '"65;AgAAADEA","2;ba",')

    def test_a_record_cut_off_by_a_crash(self):
        self.start()
        self.tell("add " + FIRST)
        self.tell('add "thêm sau",')
        self.crash()
        sealed = self.dir / "sealed.changes"
        data = sealed.read_bytes()
        for lost in (1, 9, 20):
            sealed.write_bytes(data[:-lost])
            self.assertTrue(self.open(RIGHT), lost)
            self.assertEqual(self.changes.read_text(encoding="utf-8"), FIRST)
        broken = bytearray(data)
        broken[40] ^= 1
        sealed.write_bytes(broken)
        self.assertFalse(self.open(RIGHT), "tệp bị sửa thì không được coi là nguyên vẹn")

    def test_password_given_changed_and_removed(self):
        self.start()
        self.tell("add " + FIRST)
        self.assertEqual(self.tell(f"password {WRONG}"), "1")
        self.tell('add "thêm sau",')
        self.assertEqual(self.readable(), [])
        self.assertFalse(self.open(RIGHT))
        self.assertTrue(self.open(WRONG))
        subprocess.run([self.exe, "close", str(self.dir)], check=True)
        self.assertEqual(self.tell("password "), "1")
        self.assertEqual((self.body.read_bytes(), self.changes.read_text(encoding="utf-8")), (BODY, FIRST + '"thêm sau",'))
        self.assertEqual([p.name for p in self.dir.glob("sealed.*")], [])

    def test_sealed_files_can_not_change_places(self):
        self.start()
        self.tell("add " + FIRST)
        self.crash()
        shutil.copy(self.dir / "sealed.changes", self.dir / "sealed.body")
        self.assertFalse(self.open(RIGHT))


if __name__ == "__main__":
    unittest.main()
