# SPDX-License-Identifier: AGPL-3.0-only
"""Phép so số dùng chung: lệch một đồng ở số tiền nghìn tỷ là sai, lỗi công thức và ô trống không phải là số."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "m0"))
from near import near  # noqa: E402


class Near(unittest.TestCase):
    def test_a_single_dong_counts(self):
        for got in (10 ** 12 + 1, 10 ** 12 - 1, 10 ** 12 + 500000, 1e12 + 0.4, 999999999999.99):
            self.assertFalse(near(10 ** 12, got), got)
        self.assertTrue(near(10 ** 12, 1e12))
        self.assertFalse(near(10 ** 15, 10 ** 15 + 1))

    def test_what_is_no_number(self):
        for got in (None, "", "#N/A", "#VALUE!", "mất trang", True, False, float("nan"), float("inf"), "1000000000000"):
            self.assertFalse(near(10 ** 12, got), got)
        self.assertFalse(near(0, None))
        self.assertFalse(near(1, True))
        for want in (None, "1", float("nan"), True):
            with self.assertRaises(ValueError):
                near(want, 1)

    def test_what_is_right(self):
        for want, got in ((0, 0), (-15000, -15000.0), (0.3, 0.1 + 0.2), (1234.56, 1234.56), (46402.604166667, 46402 + 14.5 / 24), (1e12 + 0.3, 1e12 + 0.1 + 0.2)):
            self.assertTrue(near(want, got), (want, got))
        for want, got in ((1234.56, 1234.57), (0.08, 0.0801), (98765432.1, 98765432.11), (1e12 + 0.3, 1e12 + 0.31), (46402, 46403)):
            self.assertFalse(near(want, got), (want, got))


if __name__ == "__main__":
    unittest.main()
