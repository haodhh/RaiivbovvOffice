# SPDX-License-Identifier: AGPL-3.0-only
"""Bản nháp sau khi ứng dụng bị tắt ngang: giữ đủ số ngày người dùng chọn, đếm từ lúc họ được thấy nó, và không dọn nhầm bản nào.

Cần trình biên dịch C++ của Visual Studio, như test_safesave.py; máy CI luôn phải có.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_safesave import CI, WINDOWS, compiler  # noqa: E402

DAY = 86400


@unittest.skipUnless(WINDOWS, "chỉ có trên Windows")
class Drafts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = Path(tempfile.mkdtemp(prefix="rbv-drafts-"))
        cls.addClassCleanup(shutil.rmtree, cls.build, ignore_errors=True)
        cls.exe = cls.build / "drafts_test.exe"
        bat = compiler()
        if not bat:
            if CI:
                raise AssertionError("máy CI phải có trình biên dịch C++")
            raise unittest.SkipTest("máy này không có trình biên dịch C++")
        script = cls.build / "dung.cmd"
        script.write_text(f'@call "{bat}" >nul\r\n@cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /utf-8 /Fe"{cls.exe}" /Fo"{cls.build}\\\\" "{HERE / "native" / "drafts_test.cpp"}" shell32.lib\r\n', encoding="mbcs")
        r = subprocess.run(["cmd", "/c", str(script)], capture_output=True, text=True, errors="replace")
        if r.returncode or not cls.exe.is_file():
            raise AssertionError("không biên dịch được:\n" + r.stdout[-4000:] + r.stderr[-2000:])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "Bản nháp"
        self.now = int(time.time())

    def draft(self, name="DE_1A2B", written=0):
        """Một bản nháp như ứng dụng để lại, lần ghi cuối cách đây chừng ấy ngày."""
        folder = self.root / name
        (folder / "changes").mkdir(parents=True)
        (folder / "media").mkdir()
        for f, extra in (("Editor.bin", 5), ("asc_name.info", 5), ("media/image1.png", 400), ("changes/changes0.json", 0)):
            (folder / f).write_bytes(b"x")
            at = self.now - (written + extra) * DAY
            os.utime(folder / f, (at, at))
        return folder

    def ask(self, *args):
        r = subprocess.run([self.exe, *map(str, args)], capture_output=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.decode("utf-8", "replace").strip()

    def over(self, folder, days, after=0):
        return self.ask("over", folder, days, int((self.now + after * DAY) * 1000)) == "1"

    def list_it(self, folder, after=0):
        self.assertEqual(self.ask("listed", folder, int((self.now + after * DAY) * 1000)), "1")

    def test_the_last_change_counts_also_deep_inside(self):
        folder = self.draft(written=3)
        self.assertEqual(int(self.ask("written", folder)) // 1000, self.now - 3 * DAY)
        self.list_it(folder)
        self.assertEqual(int(self.ask("written", folder)) // 1000, self.now - 3 * DAY, "dấu ghi nhận không phải là một lần sửa")
        self.assertEqual(self.ask("written", self.root / "không có"), "0")

    def test_a_draft_nobody_saw_stays_however_old(self):
        folder = self.draft(written=400)
        self.assertFalse(self.over(folder, 7))
        self.list_it(folder)                                          # về sau kỳ nghỉ dài: từ hôm nay mới bắt đầu đếm
        self.assertFalse(self.over(folder, 7))
        self.assertFalse(self.over(folder, 7, after=7))
        self.assertTrue(self.over(folder, 7, after=7.01))

    def test_listing_again_does_not_start_the_count_again(self):
        folder = self.draft(written=1)
        for day in (0, 3, 6):
            self.list_it(folder, after=day)
        self.assertTrue(self.over(folder, 7, after=7.01))

    def test_new_work_starts_the_count_again(self):
        folder = self.draft(written=1)
        self.list_it(folder)
        late = self.now + 6 * DAY
        os.utime(folder / "changes" / "changes0.json", (late, late))  # mở lại bản nháp, gõ tiếp, rồi lại bị tắt ngang
        self.assertFalse(self.over(folder, 7, after=9))               # chưa hiện lại lần nào từ lúc đó
        self.list_it(folder, after=9)
        self.assertFalse(self.over(folder, 7, after=15.9))
        self.assertTrue(self.over(folder, 7, after=16.01))

    def test_never_means_never_and_wrong_clocks_do_no_harm(self):
        folder = self.draft(written=2)
        self.list_it(folder)
        self.assertFalse(self.over(folder, 0, after=4000))
        self.assertFalse(self.over(folder, -1, after=4000))
        self.assertFalse(self.over(folder, 7, after=-3000), "đồng hồ lùi")
        self.list_it(folder, after=0)
        empty = self.root / "DE_0000"
        empty.mkdir()
        self.assertFalse(self.over(empty, 7, after=4000), "thư mục rỗng không phải việc của phần này")

    def test_days_from_the_settings(self):
        for text, days in (("", 30), ("7", 7), ("30", 30), ("90", 90), ("0", 0), ("abc", 30), ("-5", 30), ("99999", 30), ("7 ", 30)):
            self.assertEqual(self.ask("days", text), str(days), text)

    def test_the_date_is_local_time(self):
        self.assertEqual(self.ask("date", self.now * 1000), time.strftime("%d.%m.%Y %H:%M", time.localtime(self.now)))

    @unittest.skipUnless(CI, "đưa thư mục vào Thùng rác của máy, chỉ thử trên máy CI")
    def test_a_removed_draft_is_gone_from_the_folder(self):
        folder, other = self.draft(), self.draft("DE_3C4D")
        self.assertEqual(self.ask("recycle", folder), "1")
        self.assertFalse(folder.exists())
        self.assertTrue((other / "changes" / "changes0.json").is_file(), "bản nháp khác không được đụng tới")
        self.assertEqual(self.ask("recycle", folder), "0")


if __name__ == "__main__":
    unittest.main()
