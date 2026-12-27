# SPDX-License-Identifier: AGPL-3.0-only
"""Bản dịch phải đủ, giữ nguyên chỗ trống và thẻ, và .qm tạo ra phải là thứ Qt đọc được."""
import json
import re
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "brand"))
import qm  # noqa: E402
import translations as T  # noqa: E402

TS = """<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE TS>
<TS version="2.1" language="vi_VN">
<context>
    <name>CMenu</name>
    <message>
        <source>Close</source>
        <translation>%s</translation>
    </message>
    <message>
        <source>Save &amp; close</source>
        <comment>nút</comment>
        <translation type="unfinished"></translation>
    </message>
</context>
</TS>
"""


class Files(unittest.TestCase):
    def test_every_entry_keeps_its_placeholders(self):
        for path in sorted((ROOT / "i18n").glob("*/*.json")):
            pairs = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=list)
            names = [k for k, _ in pairs]
            self.assertEqual(len(names), len(set(names)), f"{path}: có khóa trùng")
            for source, text in pairs:
                if text is None:
                    self.assertEqual(path.name, "corrections.json")
                    continue
                self.assertEqual(text, unicodedata.normalize("NFC", text), f"{path}: {source!r} chưa ở dạng ghép sẵn")
                self.assertNotRegex(text, r"\S  \S", f"{path}: {source!r} thừa dấu cách")
                if path.name in ("editors.json", "corrections.json", "desktop.json"):
                    self.assertIsNone(T.problems(source, text, path.name != "desktop.json"), f"{path}: {source!r}")

    def test_no_mixed_words(self):
        """Một khái niệm một cách gọi trong phần tự dịch."""
        for name in ("editors.json", "corrections.json", "desktop.json", "start.json"):
            for source, text in json.loads((ROOT / "i18n/vi" / name).read_text(encoding="utf-8")).items():
                if text and not source.startswith("Bold="):              # tên quen gọi ở ô Tìm lệnh là chữ người dùng gõ, không phải chữ hiện ra
                    self.assertNotRegex(text, r"(?i)tập tin|siêu liên kết|bình luận|\bserver\b|vui lòng|template", f"{name}: {source!r}")
                    self.assertEqual(text, T.new_tones(text), f"{name}: {source!r}")


class Merge(unittest.TestCase):
    def tree(self, files):
        class Tree:
            root = Path(tempfile.gettempdir()) / "khong-co"
            new = {}
            exists = staticmethod(lambda rel: rel in files)
            read = staticmethod(lambda rel: files[rel])

            def write_text(self, rel, text):
                files[rel] = text

            def glob(self, pattern):
                return [f for f in files if re.fullmatch(pattern.replace(".", r"\.").replace("*", "[^/]*"), f)]
        return Tree()

    def setUp(self):
        self.real, self.dir = T.ROOT, tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        T.ROOT = Path(self.dir.name)
        self.addCleanup(lambda: setattr(T, "ROOT", self.real))
        (T.ROOT / "i18n/vi").mkdir(parents=True)

    def put(self, **files):
        for name, value in files.items():
            (T.ROOT / f"i18n/vi/{name}.json").write_text(json.dumps(value), encoding="utf-8")

    def editors(self, english, vi):
        out = {}
        for e in T.EDITORS:
            out[f"web-apps/apps/{e}/main/locale/en.json"] = json.dumps(english if e == "documenteditor" else {})
            out[f"web-apps/apps/{e}/main/locale/vi.json"] = json.dumps(vi if e == "documenteditor" else {})
        return out

    def test_missing_wrong_and_context(self):
        english = {"A.save": "Save", "A.sum": "Sum", "A.link": "Remove link", "B.sum": "Sum", "A.ask": "Delete {0}?<br>Sure?"}
        files = self.editors(english, {"A.sum": "SUM", "A.link": "Xóa siêu liên kết"})
        self.put(editors={"Save": "Lưu", "Delete {0}?<br>Sure?": "Xóa {0}?<br>Chắc chứ?"}, corrections={"Sum": "Tổng"}, keys={"B.sum": "Cộng"})
        T.fill(self.tree(files), lambda *_: None)
        self.assertEqual(json.loads(files["web-apps/apps/documenteditor/main/locale/vi.json"]), {"A.save": "Lưu", "A.sum": "Tổng", "A.link": "Xóa liên kết", "B.sum": "Cộng", "A.ask": "Xóa {0}?<br>Chắc chứ?"})
        self.put(editors={"Delete {0}?<br>Sure?": "Xóa?"})
        with self.assertRaises(T.Missing) as e:
            T.fill(self.tree(self.editors(english, {})), lambda *_: None)
        self.assertRegex(str(e.exception), r"(?s)A\.save: chưa dịch.*A\.ask: khác chỗ trống")

    def test_entry_that_upstream_dropped(self):
        self.put(editors={"Save": "Lưu", "Gone": "Mất"})
        with self.assertRaisesRegex(T.Missing, "thừa.*Gone"):
            T.fill(self.tree(self.editors({"A.save": "Save"}, {})), lambda *_: None)

    def test_native_start_page_and_installer(self):
        files = {T.LANGS + "en.ts": TS % "Close", T.LANGS + "vi.ts": TS % "Tắt tập tin", T.START + "src/locale.js": "l10n.en = {\n    actHome: 'Home',\n    colFile: 'File',\n};\n",
                 T.START + "locale/vi.js": "l10n.vi = {\n    colFile: 'Tập tin'\n};\n", T.INSTALLER: "en.Launch =Launch\nvi.Launch =Khởi động %1\nvi.Other =x\n"}
        self.put(desktop={"Save & close": "Lưu & đóng"}, start={"actHome": "Trang chủ"}, installer={"Launch": "Mở %1"})
        tree = self.tree(files)
        T.fill_native(tree, lambda *_: None)
        found = qm.read_qm(tree.new[T.LANGS + "vi.qm"])
        self.assertEqual({k[1]: v for k, v in found.items()}, {"Close": ["Tắt tệp"], "Save & close": ["Lưu & đóng"]})
        self.assertIn("actHome: 'Trang chủ'", files[T.START + "locale/vi.js"])
        self.assertIn("colFile: 'Tệp'", files[T.START + "locale/vi.js"])
        self.assertIn("vi.Launch =Mở %1\nvi.Other", files[T.INSTALLER])
        self.put(desktop={}, start={"actHome": "Trang chủ"})
        with self.assertRaisesRegex(T.Missing, "Save & close"):
            T.fill_native(self.tree({**files, T.LANGS + "vi.ts": TS % "Tắt"}), lambda *_: None)

    def test_wording(self):
        for old, new in (("Hiển thị Cài đặt Nâng cao", "Hiện cài đặt nâng cao"), ("Tên file không hợp lệ", "Tên tệp không hợp lệ"), ("Lưu tệp.docx", "Lưu tệp.docx"), ("Thêm bình luận", "Thêm nhận xét"),
                         ("Kết nối với server bị gián đoạn. Vui lòng tải lại trang.", "Kết nối với máy chủ bị gián đoạn. Hãy tải lại trang."), ("Chế độ Hiển thị", "Chế độ hiển thị"),
                         ("Tuỳ chỉnh khoá, quý hoà", "Tùy chỉnh khóa, quý hòa"), ("Toàn bộ hoán vị", "Toàn bộ hoán vị")):
            self.assertEqual(T.tidy(old, "vi"), new)
        self.assertEqual(T.tidy("Soubor file", "cs"), "Soubor file")


class Qm(unittest.TestCase):
    def test_hash_is_the_one_qt_uses(self):
        # Giá trị lấy từ tệp .qm do lrelease tạo
        self.assertEqual(qm.elf_hash(b""), 1)
        self.assertEqual(qm.elf_hash(b"a"), 0x61)
        self.assertEqual(qm.elf_hash(b"Close"), qm.elf_hash(b"Cl", b"ose"))

    def test_round_trip(self):
        data = qm.compile_ts(TS % "Đóng &amp; lưu")
        self.assertEqual(data[:16], qm.MAGIC)
        self.assertEqual(qm.read_qm(data), {("CMenu", "Close", ""): ["Đóng & lưu"]})
        self.assertEqual(qm.compile_ts(TS % "Đóng &amp; lưu", data), data)

    def test_comment_before_the_root(self):
        text = (TS % "Luk").replace("<!DOCTYPE TS>", "<!DOCTYPE TS>\n/*\n * chú thích\n */")
        self.assertEqual(qm.read_qm(qm.compile_ts(text)), {("CMenu", "Close", ""): ["Luk"]})


if __name__ == "__main__":
    unittest.main()
