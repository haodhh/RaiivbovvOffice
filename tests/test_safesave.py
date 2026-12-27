# SPDX-License-Identifier: AGPL-3.0-only
"""Lưu an toàn: sau mọi kiểu hỏng, chỗ của tài liệu chỉ có thể là trọn bản cũ hoặc trọn bản mới, và người gọi biết đúng là bản nào.

Cần trình biên dịch C++ của Visual Studio để dựng tests/native/safesave_test.cpp; máy CI luôn phải có. Phần cần ổ đĩa thử
(đầy, FAT32, exFAT) và liên kết tượng trưng cần quyền quản trị, trên máy thường thì bỏ qua và nói rõ.
"""
import ctypes
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CI = bool(os.environ.get("CI"))
WINDOWS = os.name == "nt"
ADMIN = WINDOWS and bool(ctypes.windll.shell32.IsUserAnAdmin())
READ_ONLY, SHARING, FULL, DENIED = 6009, 32, 112, 5


def compiler():
    where = Path(os.environ.get("ProgramFiles(x86)", "C:/none")) / "Microsoft Visual Studio/Installer/vswhere.exe"
    if not where.is_file():
        return None
    root = subprocess.run([where, "-latest", "-products", "*", "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath"], capture_output=True, text=True).stdout.strip()
    bat = Path(root) / "VC/Auxiliary/Build/vcvars64.bat" if root else None
    return bat if bat and bat.is_file() else None


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def powershell(script):
    return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script], capture_output=True, text=True, timeout=180)


@unittest.skipUnless(WINDOWS, "chỉ có trên Windows")
class SafeSave(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = Path(tempfile.mkdtemp(prefix="rbv-safesave-"))
        cls.addClassCleanup(shutil.rmtree, cls.build, ignore_errors=True)
        cls.exe = cls.build / "safesave_test.exe"
        if os.environ.get("SAFESAVE_EXE"):
            cls.exe = Path(os.environ["SAFESAVE_EXE"])
            return
        bat = compiler()
        if not bat:
            if CI:
                raise AssertionError("máy CI phải có trình biên dịch C++")
            raise unittest.SkipTest("máy này không có trình biên dịch C++")
        script = cls.build / "dung.cmd"
        script.write_text(f'@call "{bat}" >nul\r\n@cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /utf-8 /Fe"{cls.exe}" /Fo"{cls.build}\\\\" "{HERE / "native" / "safesave_test.cpp"}"\r\n', encoding="mbcs")
        r = subprocess.run(["cmd", "/c", str(script)], capture_output=True, text=True, errors="replace")
        if r.returncode or not cls.exe.is_file():
            raise AssertionError("không biên dịch được:\n" + r.stdout[-4000:] + r.stderr[-2000:])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.docs, self.temp = self.dir / "Hồ sơ năm 2026", self.dir / "tạm"
        self.docs.mkdir()
        self.temp.mkdir()
        self.doc = self.make(self.docs / "Hợp đồng số 1.docx", 300_000, b"cu")
        self.new = self.make(self.temp / "OL1.tmp", 420_000, b"moi")

    def make(self, path, size, seed):
        block = hashlib.sha256(seed).digest() * 2048
        with open(path, "wb") as f:
            while size > 0:
                size -= f.write(block[:size])
        return path

    def put(self, target=None, lock=True, new=None):
        r = subprocess.run([self.exe, "put", str(new or self.new), str(target or self.doc), *(["khóa"] if lock else [])], capture_output=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout.decode("utf-8"))

    def clean(self, folder=None, names=None):
        """Không để lại tệp phụ nào."""
        left = sorted(p.name for p in (folder or self.docs).iterdir() if p.name not in ("System Volume Information", "$RECYCLE.BIN"))
        self.assertEqual(left, names or [self.doc.name])

    def forbid_writing(self, target):
        """Một chương trình khác khóa 64 byte giữa tệp theo kiểu vẫn cho đọc nhưng không cho ghi. Trả về hàm nhả ra."""
        code = ("import ctypes, msvcrt, os, sys\nfrom ctypes import wintypes\nclass O(ctypes.Structure): _fields_ = [('a', ctypes.c_void_p), ('b', ctypes.c_void_p), ('low', wintypes.DWORD), ('high', wintypes.DWORD), ('e', wintypes.HANDLE)]\n"
                "k = ctypes.WinDLL('kernel32', use_last_error=True); k.CreateFileW.restype = wintypes.HANDLE; k.LockFileEx.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(O)]\n"
                "h = k.CreateFileW(sys.argv[1], 0x80000000, 3, None, 3, 0, None)\no = O(None, None, os.path.getsize(sys.argv[1]) // 2, 0, None)\n"
                "print('x' if k.LockFileEx(h, 1, 0, 64, 0, ctypes.byref(o)) else ctypes.get_last_error(), flush=True); sys.stdin.readline()")
        p = subprocess.Popen([sys.executable, "-c", code, str(target)], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.addCleanup(p.kill)
        self.assertEqual(p.stdout.readline().strip(), b"x")
        return lambda: p.communicate(b"\n", timeout=30)

    def hold(self, how, target=None):
        """Một chương trình khác giữ tài liệu. how là phần chia sẻ của .NET: Read, ReadWrite... Trả về hàm nhả ra."""
        name = str(target or self.doc).replace("'", "''")
        lock = "$f.Lock([long]($f.Length / 2), 64);" if how == "lock" else ""
        share = "ReadWrite, Delete" if how == "lock" else how
        p = subprocess.Popen(["powershell", "-NoProfile", "-Command", f"$f = [IO.File]::Open('{name}', 'Open', 'Read', '{share}'); {lock} 'x'; [void][Console]::In.ReadLine(); $f.Dispose()"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.addCleanup(p.kill)
        self.assertEqual(p.stdout.readline().strip(), b"x")

        def free():
            if p.poll() is None:
                p.communicate(b"\n", timeout=30)
        self.addCleanup(free)
        return free

    def test_new_version_takes_the_place(self):
        want = digest(self.new)
        for lock in (True, False):
            r = self.put(lock=lock)
            self.assertEqual((r["state"], r["error"], digest(self.doc)), ("Saved", 0, want))
            self.assertEqual((r["held_before"], r["held_after"]), (lock, lock), "phải giữ lại tài liệu sau khi lưu")
        self.clean()

    def test_new_document(self):
        for name in ("Tài liệu mới.docx", "a.txt"):
            r = self.put(self.docs / name, lock=False)
            self.assertEqual((r["state"], digest(self.docs / name)), ("Saved", digest(self.new)))
        self.clean(names=["Hợp đồng số 1.docx", "Tài liệu mới.docx", "a.txt"])
        r = self.put(self.docs / "không có" / "x.docx", lock=False)
        self.assertEqual(r["state"], "Untouched")
        self.assertNotEqual(r["error"], 0)

    def test_identity_of_the_document_stays(self):
        born = time.time() - 900_000
        powershell(f"$f = Get-Item -LiteralPath '{self.doc}'; $f.CreationTime = [DateTimeOffset]::FromUnixTimeSeconds({int(born)}).LocalDateTime; $f.Attributes = 'Hidden, Archive'; Set-Content -LiteralPath '{self.doc}' -Stream ghi-chu -Value 'giữ'")
        subprocess.run(["icacls", str(self.doc), "/grant", "*S-1-5-32-546:(R)"], capture_output=True, check=True)      # nhóm Khách
        look = f"$f = Get-Item -Force -LiteralPath '{self.doc}'; [DateTimeOffset]::new($f.CreationTime).ToUnixTimeSeconds(); $f.Attributes; (Get-Content -LiteralPath '{self.doc}' -Stream ghi-chu | Measure-Object).Count; ((Get-Acl -LiteralPath '{self.doc}').Access | Where-Object {{ -not $_.IsInherited }} | Measure-Object).Count"
        before = powershell(look).stdout.split("\n")[:4]
        self.assertEqual(before[0].strip(), str(int(born)))
        self.assertEqual(self.put()["state"], "Saved")
        self.assertEqual(digest(self.doc), digest(self.new))
        self.assertEqual(powershell(look).stdout.split("\n")[:4], before)

    def test_a_working_folder_is_never_one_that_was_there(self):
        """Bản nháp còn sót sau một lần tắt ngang mà trùng tên thì tài liệu mở ra bằng nội dung của tài liệu khác."""
        root = self.dir / "khôi phục"
        root.mkdir()
        old = [f"DE_{n:X}" for n in range(5000, 5300)]
        for name in old:
            (root / name).mkdir()
            (root / name / "Editor.bin").write_text(name)
        (root / "DE_14B4").write_text("một tệp mang đúng tên kế tiếp")      # 5300
        runs = [subprocess.Popen([self.exe, "folders", str(root), "100", *start], stdout=subprocess.PIPE) for start in (["5000"], ["5000"], ["5299"], [])]
        made = [Path(line).name for p in runs for line in p.communicate(timeout=60)[0].decode("utf-8").splitlines()]
        self.assertEqual((len(made), len(set(made)), set(made) & {*old, "DE_14B4"}), (400, 400, set()))
        self.assertEqual([n for n in made if any((root / n).iterdir())], [])
        self.assertEqual([n for n in old if (root / n / "Editor.bin").read_text() != n], [])
        lost = subprocess.run([self.exe, "folders", str(root / "không có"), "1"], capture_output=True, timeout=30)
        self.assertEqual((lost.returncode, lost.stdout.strip()), (0, b""))

    def test_read_only_document_is_left_alone(self):
        old = digest(self.doc)
        os.chmod(self.doc, 0o444)
        self.addCleanup(os.chmod, self.doc, 0o666)
        r = self.put(lock=False)
        self.assertEqual((r["state"], r["error"], digest(self.doc)), ("Untouched", READ_ONLY, old))
        self.clean()

    def test_document_held_by_another_program(self):
        old = digest(self.doc)
        free = self.hold("Read")                                          # không cho ai ghi hay đổi tên
        r = self.put(lock=False)
        self.assertEqual((r["state"], r["error"], digest(self.doc)), ("Untouched", SHARING, old))
        self.clean()
        free()
        self.assertEqual((self.put()["state"], digest(self.doc)), ("Saved", digest(self.new)))

    def test_held_for_a_moment(self):
        free = self.hold("Read")
        import threading
        t = threading.Timer(0.6, free)
        t.start()
        r = self.put(lock=False)
        t.join()
        self.assertEqual((r["state"], digest(self.doc)), ("Saved", digest(self.new)))

    def test_name_held_but_writing_allowed(self):
        self.hold("ReadWrite")                                            # như trình xem trước: không cho đổi tên, cho ghi
        r = self.put()
        self.assertEqual((r["state"], digest(self.doc)), ("Saved", digest(self.new)))
        self.clean()
        self.assertEqual([p.name for p in self.temp.iterdir()], ["OL1.tmp"])

    def test_a_part_that_nobody_can_reach(self):
        """Đây là ca đã làm mất hẳn tệp ở bản 0.0.1.5. Không giữ lại được bản cũ thì không được đụng vào tệp."""
        old = digest(self.doc)
        free = self.hold("lock")
        name = self.hold("ReadWrite")                                     # để không tráo tên được, buộc phải ghi tại chỗ
        r = self.put()
        self.assertEqual(r["state"], "Untouched")
        self.assertNotEqual(r["error"], 0)
        free()
        name()
        self.assertEqual(digest(self.doc), old)
        self.clean()

    def test_writing_fails_halfway(self):
        """Đã ghi một phần bản mới rồi mới gặp chỗ không ghi được: bản cũ phải trở lại nguyên vẹn."""
        old = digest(self.doc)
        free = self.forbid_writing(self.doc)
        r = self.put()
        self.assertEqual(r["state"], "Restored")
        self.assertNotEqual(r["error"], 0)
        self.assertEqual(digest(self.doc), old)
        free()
        self.clean()
        self.assertEqual([p.name for p in self.temp.iterdir()], ["OL1.tmp"])
        self.assertEqual((self.put()["state"], digest(self.doc)), ("Saved", digest(self.new)))

    def test_folder_that_refuses_new_files(self):
        user = subprocess.run(["whoami"], capture_output=True, text=True).stdout.strip()
        subprocess.run(["icacls", str(self.docs), "/deny", f"{user}:(WD,DC)"], capture_output=True, check=True)
        self.addCleanup(subprocess.run, ["icacls", str(self.docs), "/remove:d", user], capture_output=True)
        r = self.put()
        self.assertEqual((r["state"], digest(self.doc)), ("Saved", digest(self.new)))
        self.assertEqual(self.put(self.docs / "khac.docx", lock=False)["state"], "Untouched")
        self.clean()

    def test_two_names_stay_one_file(self):
        other = self.docs / "tên thứ hai.docx"
        os.link(self.doc, other)
        self.assertEqual(self.put()["state"], "Saved")
        self.assertEqual({digest(self.doc), digest(other)}, {digest(self.new)})
        self.assertTrue(os.path.samefile(self.doc, other))

    def test_symbolic_link(self):
        real, link = self.dir / "that.docx", self.docs / "lien ket.docx"
        shutil.copy(self.doc, real)
        try:
            os.symlink(real, link)
        except OSError:
            if CI:
                raise
            self.skipTest("máy này không cho tạo liên kết tượng trưng")
        self.assertEqual(self.put(link)["state"], "Saved")
        self.assertTrue(link.is_symlink())
        self.assertEqual(digest(real), digest(self.new))

    def test_long_path(self):
        deep = "\\\\?\\" + str(self.docs) + "".join("\\" + c * 90 for c in "abc")
        os.makedirs(deep)
        target = deep + "\\Công văn.docx"
        for _ in (1, 2):
            self.assertEqual(self.put(target, lock=False)["state"], "Saved")
            self.assertEqual(digest(target), digest(self.new))

    def test_killed_at_any_moment(self):
        """Tắt ngang như mất điện: tệp phải đọc được, là bản cũ hoặc bản mới. Lần lưu sau dọn phần sót lại."""
        big_old, big_new = self.make(self.docs / "lớn.docx", 60_000_000, b"cu"), self.make(self.temp / "OL2.tmp", 64_000_000, b"moi")
        keep = self.temp / "ban-cu"
        shutil.copy(big_old, keep)
        old, new, seen = digest(big_old), digest(big_new), set()
        start = time.perf_counter()
        self.put(big_old, new=big_new)
        took = time.perf_counter() - start
        for i in range(12):
            shutil.copy(keep, big_old)
            p = subprocess.Popen([self.exe, "put", str(big_new), str(big_old), "khóa"], stdout=subprocess.DEVNULL)
            time.sleep(took * (i + 1) / 13)
            p.kill()
            p.wait()
            now = digest(big_old)
            self.assertIn(now, (old, new), f"tắt sau {took * (i + 1) / 13:.3f} giây")
            seen.add(now)
        self.assertIn(old, seen)
        self.assertEqual(self.put(big_old, new=big_new)["state"], "Saved")
        self.clean(names=sorted([self.doc.name, big_old.name]))

    def watch(self, *files):
        """Trả về (ứng dụng nhớ được gì, hàm hỏi xem tài liệu đã bị sửa chưa)."""
        p = subprocess.Popen([self.exe, "watch", *map(str, files)], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.addCleanup(p.wait, 10)
        self.addCleanup(p.stdin.close)

        def changed(renew=False):
            p.stdin.write(b"r\n" if renew else b"\n")
            p.stdin.flush()
            return p.stdout.readline().strip() == b"1"
        return p.stdout.readline().strip().decode(), changed

    def test_change_made_elsewhere(self):
        copy = self.temp / "ban chep"
        shutil.copy(self.doc, copy)
        state, changed = self.watch(self.doc, copy)
        self.assertEqual(state, "summed")
        self.assertFalse(changed())
        os.utime(self.doc, (time.time() + 7, time.time() + 7))            # máy chủ tệp đặt lại giờ, nội dung vẫn vậy
        self.assertFalse(changed())
        data = bytearray(self.doc.read_bytes())
        data[len(data) // 2 + 3] ^= 1                                     # cùng cỡ, khác một bit
        self.doc.write_bytes(data)
        os.utime(self.doc, (time.time() + 9, time.time() + 9))
        self.assertTrue(changed())
        data[len(data) // 2 + 3] ^= 1
        self.doc.write_bytes(data)
        self.assertFalse(changed(), "đã trở lại như cũ")
        with open(self.doc, "ab") as f:
            f.write(b"x")
        self.assertTrue(changed())
        self.doc.unlink()
        self.assertFalse(changed(), "tệp mất hẳn thì ứng dụng hỏi chỗ lưu khác, không phải chuyện này")

    def test_a_failed_save_is_no_change_made_elsewhere(self):
        """Lượt lưu hỏng trả bản cũ về chỗ, nên giờ của tệp mới hơn. Ứng dụng nhớ lại giờ đó thì lần sau dù tệp đang bị khóa cũng không báo nhầm."""
        copy = self.temp / "ban chep"
        shutil.copy(self.doc, copy)
        _, changed = self.watch(self.doc, copy)
        free = self.forbid_writing(self.doc)
        self.assertEqual(self.put()["state"], "Restored")
        free()
        self.assertFalse(changed(), "nội dung vẫn vậy")
        self.assertFalse(changed(renew=True))
        free = self.hold("lock")
        self.assertFalse(changed())
        free()
        data = bytearray(self.doc.read_bytes())
        data[len(data) // 2 + 3] ^= 1
        self.doc.write_bytes(data)
        os.utime(self.doc, (time.time() + 9, time.time() + 9))
        free = self.hold("lock")                                          # người khác vừa sửa vừa còn khóa: không đọc được thì phải báo, đừng tráo mất bản của họ
        self.assertTrue(changed())
        free()
        self.assertTrue(changed())

    def test_change_without_a_copy_to_compare(self):
        state, changed = self.watch(self.doc)
        self.assertEqual(state, "known")
        self.assertFalse(changed())
        os.utime(self.doc, (time.time() + 7, time.time() + 7))
        self.assertTrue(changed())
        self.assertEqual(self.watch(self.docs / "không có.docx")[0], "unknown")

    def test_own_save_is_not_a_change(self):
        self.assertEqual(self.put()["state"], "Saved")
        state, changed = self.watch(self.doc, self.new)
        self.assertEqual(state, "summed")
        self.assertFalse(changed())

    def test_incomplete_output_is_recognised(self):
        def complete(data, name="x"):
            (self.temp / name).write_bytes(data)
            return subprocess.run([self.exe, "complete", str(self.temp / name)], capture_output=True).stdout.strip() == b"1"
        z = self.temp / "a.zip"
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("[Content_Types].xml", "x" * 5000)
            f.writestr("word/document.xml", "y" * 90000)
        data = z.read_bytes()
        self.assertTrue(complete(data))
        self.assertTrue(complete(data[:-2] + b"\x03\x00abc"), "có lời ghi chú ở cuối")
        for cut in (10, len(data) // 2, len(data) - 1):
            self.assertFalse(complete(data[:cut]), cut)
        pdf = b"%PDF-1.7\n" + b"0" * 9000 + b"\nstartxref\n5\n%%EOF\r\n"
        self.assertTrue(complete(pdf))
        self.assertFalse(complete(pdf[:-8]))
        self.assertTrue(complete(b""))
        self.assertTrue(complete("Chữ thường".encode()))
        self.assertTrue(complete(b"\xd0\xcf\x11\xe0" + bytes(508) * 1 + bytes(512 * 3)))
        self.assertFalse(complete(b"\xd0\xcf\x11\xe0" + bytes(1000)))

    # Ổ đĩa thử -------------------------------------------------------------------------------------------------------
    def volume(self, megabytes, system):
        """Một ổ đĩa ảo nhỏ, tự gỡ khi xong."""
        if not ADMIN:
            if CI:
                self.fail("máy CI phải có quyền quản trị")
            self.skipTest("cần quyền quản trị để tạo ổ đĩa thử")
        image, mount = self.dir / f"{system}.vhd", self.dir / f"o-{system}"
        mount.mkdir()

        def disk(*lines, done):
            script = self.dir / "diskpart.txt"
            script.write_text("\n".join(lines) + "\n", encoding="ascii")
            r = subprocess.run(["diskpart", "/s", str(script)], capture_output=True, text=True, errors="replace")
            # diskpart có lần làm xong việc rồi mới tự hỏng lúc thoát
            self.assertTrue(r.returncode == 0 or done in r.stdout, f"{r.returncode}: {r.stdout}")
        disk(f'create vdisk file="{image}" maximum={megabytes} type=fixed', f'select vdisk file="{image}"', "attach vdisk", "create partition primary", f"format fs={system} quick", f'assign mount="{mount}"', done="successfully assigned")
        self.addCleanup(disk, f'select vdisk file="{image}"', "detach vdisk", done="successfully detached")
        return mount

    def fill(self, folder, leave):
        """Làm đầy ổ, chừa lại đúng ngần ấy byte."""
        free = shutil.disk_usage(folder).free
        with open(folder / "day.bin", "wb") as f:
            f.write(bytes(max(0, free - leave)))
        return shutil.disk_usage(folder).free

    def test_full_disk(self):
        v = self.volume(40, "ntfs")
        doc = self.make(v / "Bảng kê.xlsx", 6_000_000, b"cu")
        smaller, larger = self.make(self.temp / "nho", 5_900_000, b"moi"), self.make(self.temp / "to", 9_000_000, b"moi")
        old = digest(doc)
        self.assertLess(self.fill(v, 1_000_000), 2_000_000)
        r = self.put(doc, new=larger)
        self.assertEqual((r["state"], r["error"], digest(doc)), ("Untouched", FULL, old), "bản mới không vừa ổ")
        r = self.put(doc, new=smaller)
        self.assertEqual((r["state"], digest(doc)), ("Saved", digest(smaller)), "không đủ chỗ cho hai bản nhưng vừa chỗ của bản cũ")
        r = self.put(v / "khác.xlsx", lock=False, new=larger)
        self.assertEqual(r["state"], "Untouched")
        self.clean(v, ["Bảng kê.xlsx", "day.bin"])

    def test_usb_file_systems(self):
        for system in ("fat32", "exfat"):
            with self.subTest(system):
                v = self.volume(64, system)
                doc = self.make(v / "Báo cáo.pptx", 900_000, b"cu")
                for lock in (True, False):
                    r = self.put(doc, lock=lock)
                    self.assertEqual((r["state"], digest(doc)), ("Saved", digest(self.new)))
                self.clean(v, ["Báo cáo.pptx"])

    def test_network_folder(self):
        share = Path(f"\\\\localhost\\{self.docs.drive[0]}$") / self.docs.relative_to(self.docs.anchor)
        if not ADMIN or not share.exists():
            self.skipTest("máy này không có thư mục mạng để thử")
        r = self.put(share / self.doc.name)
        self.assertEqual((r["state"], digest(self.doc)), ("Saved", digest(self.new)))
        self.clean()


if __name__ == "__main__":
    unittest.main()
