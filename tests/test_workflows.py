# SPDX-License-Identifier: AGPL-3.0-only
"""Danh sách việc cần WPS phải đủ luồng, đúng cột, và không tự nhận đã đạt khi chưa có người và bằng chứng."""
import csv
import re
import unittest
from pathlib import Path

ROWS = list(csv.DictReader(open(Path(__file__).parent / "compat" / "workflows.csv", encoding="utf-8", newline="")))
VALUES = {"edition": {"free", "premium", "ai", "verify"}, "required_for": {"windows", "shop", "full"}, "observed": {"PASS", "FAIL", "UNTESTED", "UNSUPPORTED", "N/A"},
          "basis": {"observed", "confirmed", "brief", "assumed", "unknown"}, "locale": {"vi-VN", "cs-CZ", "en-US"}, "platform": {"win11", "win10", "android", "ios", "macos", "linux"}}
# Mười hai luồng tối thiểu của bộ giao việc
FLOWS = ("VT", "HD", "SHOP", "KT", "TC", "QUAY", "HOADON", "KHO", "SC", "AI", "CT", "TB")


class Workflows(unittest.TestCase):
    def test_columns_and_values(self):
        self.assertEqual(len({r["id"] for r in ROWS}), len(ROWS))
        for r in ROWS:
            self.assertNotIn(None, r, r["id"])
            for column, allowed in VALUES.items():
                self.assertIn(r[column], allowed, f"{r['id']} {column}")
            for column in ("role", "wps_version", "input_id", "action", "job", "output", "expected", "leave_when"):
                self.assertTrue(r[column].strip(), f"{r['id']} thiếu {column}")
            self.assertRegex(r["task"], r"^[A-Z]\d{2}(;[A-Z]\d{2})*$", r["id"])

    def test_every_flow_is_there(self):
        for flow in FLOWS:
            self.assertTrue([r for r in ROWS if r["id"].startswith(flow + "-")], flow)

    def test_a_pass_needs_a_person_and_evidence(self):
        for r in ROWS:
            if r["observed"] == "PASS":
                self.assertTrue(r["verified_by"] and r["evidence"], r["id"])
            if r["observed"] == "N/A":
                self.assertTrue(r["verified_by"], f"{r['id']} cần người xác nhận là không dùng")
            if r["basis"] in ("observed", "confirmed"):
                self.assertTrue(r["evidence"], r["id"])

    def test_nothing_private(self):
        text = (Path(__file__).parent / "compat" / "workflows.csv").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"[A-Z]:\\|@\w+\.\w+|\b0\d{9}\b", text))


if __name__ == "__main__":
    unittest.main()
