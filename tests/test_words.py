# SPDX-License-Identifier: AGPL-3.0-only
"""Từ điển chính tả tiếng Việt: giữ mọi từ gốc, thêm cách đặt dấu thứ hai và các từ hay gặp trong văn phòng."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "brand"))
import words as W  # noqa: E402

# Đủ 60 từ có oa, oe, uy mang dấu, như từ điển gốc
SMALL = ("hoá hoà hoả hoạ hoè xoá xoà xoã xoè khoá khoé khoẻ khoả huỷ huý tuỳ tuý tuỷ tuỵ thuỷ thuý thuỳ thuỵ thoả thoà thoá uỷ uý luỹ luỵ loà loè loé toà toá toả toạ toè toé toẻ toẽ "
         "đoá đoạ doá doạ nhoà nhoá nhoè nhoé nhuỵ nguỵ ngoã ngoé truỵ chuỳ choá choé choẹ goá soà suý oà oé oẻ oẹ xuý xuỳ").split()
DIC = "\n".join(["99", "ABC", "của", "quý", "quỷ", "toán", "hoàn", "đơn", "hàng", *dict.fromkeys(SMALL)]) + "\n"


class Words(unittest.TestCase):
    def test_both_spellings_are_known_and_nothing_is_lost(self):
        text, second, total = W.extend(DIC)
        lines = text.rstrip("\n").split("\n")
        self.assertEqual(int(lines[0]), len(lines) - 1)
        self.assertEqual(len(lines) - 1, total)
        self.assertEqual(len(set(lines[1:])), total)
        self.assertLessEqual(set(DIC.split("\n")[1:-1]), set(lines[1:]))
        self.assertLessEqual({"hóa", "hoá", "xóa", "khóa", "khỏe", "hủy", "tùy", "ủy", "lũy", "thủy", "thỏa", "email", "ôtô"}, set(lines[1:]))
        self.assertEqual(second, len(SMALL))
        # Sau q thì u thuộc phụ âm, và khi có phụ âm cuối thì dấu không đổi chỗ
        self.assertFalse({"qúy", "qủy", "hòan", "tóan"} & set(lines[1:]))

    def test_changed_upstream_stops_the_build(self):
        for bad in ("hoá\nxoá\n", "2\nhoá/AB\nxoá\n", "2\nhoá\nxoá\n"):
            with self.assertRaises(W.Unknown):
                W.extend(bad)

    def test_our_list_is_clean(self):
        mine = W.extra()
        self.assertEqual(sorted(w for w in set(mine) if mine.count(w) > 1), [])
        self.assertGreater(len(mine), 200)

    def test_what_would_be_underlined(self):
        text = W.extend(DIC)[0]
        self.assertEqual(W.unknown(text, "HÓA ĐƠN, Hoá đơn: xóa hàng 12, toán của quý"), [])
        self.assertEqual(W.unknown(text, "hoá đonw hànng"), ["đonw", "hànng"])


if __name__ == "__main__":
    unittest.main()
