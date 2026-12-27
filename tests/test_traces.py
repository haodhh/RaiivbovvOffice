# SPDX-License-Identifier: AGPL-3.0-only
"""Công cụ tìm chữ rõ phải thấy mọi mẫu đối chứng, và không thấy gì ở chỗ đã khóa."""
import os
import struct
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "m0"))
import traces  # noqa: E402

WORD, OTHER = "Quậnmậtỷlệ", "Khôngtồntạiởđâu"


def table(blocks):
    """Một bảng LevelDB nhỏ. Khối là (đầu, đuôi): Snappy ghi đuôi một lần rồi chép lại sau đầu, nên đầu+đuôi không nằm liền nhau trong tệp."""
    def number(n):
        out = b""
        while n > 127:
            out += bytes([n & 127 | 128]); n >>= 7
        return out + bytes([n])

    def pack(head, tail):
        first = tail + b" .. " + head
        return number(len(first) + len(tail)) + bytes([60 << 2, len(first) - 1]) + first + bytes([len(tail) - 1 << 2 | 2]) + struct.pack("<H", len(first))
    body, entries = b"", b""
    for i, (head, tail) in enumerate(blocks):
        packed = pack(head, tail)
        place = number(len(body)) + number(len(packed))
        entries += number(0) + number(1) + number(len(place)) + bytes([65 + i]) + place
        body += packed + b"\1" + b"\0" * 4
    index = entries + struct.pack("<I", 0) + struct.pack("<I", 1)
    foot = number(0) + number(0) + number(len(body)) + number(len(index))
    return body + index + b"\0" + b"\0" * 4 + foot.ljust(40, b"\0") + b"\x57\xfb\x80\x8b\x24\x75\x47\xdb"


class Traces(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def scan(self, **more):
        return traces.scan({"chữ thử": WORD, "chữ khác": OTHER}, [{"name": "chỗ thử", "folder": str(self.dir), **more}])

    def test_every_control_is_found(self):
        made = traces.control(self.dir, WORD)
        seen = self.scan()
        self.assertEqual(sorted({f["file"] for f in seen["found"]}), made)
        self.assertEqual({f["word"] for f in seen["found"]}, {"chữ thử"})
        self.assertEqual((seen["looked"], seen["unread"]), (len(made), []))
        self.assertNotIn(WORD, str(seen), "không được in nội dung tìm thấy")
        how = {f["file"]: f["how"] for f in seen["found"]}
        self.assertEqual(how["goi-trong-goi.zip"], "ZIP/a/b.docx > ZIP/word/document.xml > utf-8")
        self.assertIn("base64", how["changes-tung-phim.json"])

    def test_leveldb(self):
        raw = WORD.encode("utf-16-le")
        (self.dir / "000005.ldb").write_bytes(table([(b"khong co gi", b" o day"), (raw[:10], raw[10:])]))
        self.assertNotIn(raw, (self.dir / "000005.ldb").read_bytes())
        self.assertEqual([f["how"] for f in self.scan()["found"]], ["LevelDB > utf-16-le"])

    def test_sealed_or_other_content_is_not_found(self):
        for name, body in {"khoa.bin": os.urandom(300000), "chu.txt": "Quận mật tỷ lệ, viết rời".encode(), "mot-nua.txt": WORD[:5].encode(),
                           "changes0.json": traces.changes("Chuyệnkhác"), "rong": b""}.items():
            (self.dir / name).write_bytes(body)
        seen = self.scan()
        self.assertEqual((seen["found"], seen["looked"]), ([], 5))

    def test_old_and_skipped_files_are_left_out(self):
        for name in ("cũ.txt", "mới.txt", "bỏ/x.txt"):
            (self.dir / name).parent.mkdir(exist_ok=True)
            (self.dir / name).write_bytes(WORD.encode())
        os.utime(self.dir / "cũ.txt", (1, 1))
        seen = self.scan(since=time.time() - 60, skip=[str(self.dir / "bỏ")])
        self.assertEqual([f["file"] for f in seen["found"]], ["mới.txt"])

    def test_common_or_short_words_are_refused(self):
        for word in ("ngắn", "có dấu cách"):
            with self.assertRaises(ValueError):
                traces.Finder({"x": word})


if __name__ == "__main__":
    unittest.main()
