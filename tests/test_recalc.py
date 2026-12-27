# SPDX-License-Identifier: AGPL-3.0-only
"""Phép so của bài thử tính lại phải tự bắt được tệp giữ số cũ, công thức bị đổi, chế độ tính bị mất. Không bắt được thì bài thử đạt cũng không có nghĩa."""
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / "compat"), str(HERE / "m0")]
import recalc_files as R  # noqa: E402
import recalc_random as N  # noqa: E402


class Recalc(unittest.TestCase):
    def setUp(self):
        self.d = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def book(self, name, data, **how):
        p = self.d / name
        p.write_bytes(R.workbook(data, **how))
        return p

    def after(self, steps):
        data = R.first()
        for _, (_, apply) in R.STEPS[:steps]:
            apply(data)
        return data

    def test_right_values_are_accepted_after_every_step(self):
        source = self.book("goc.xlsx", R.first())
        for n in (0, 1, 3, 5, 8):
            # Mẫu dựng lại sau từng bước có vùng tự tràn cỡ khác, nên chỉ so giá trị
            wrong = [x for x in R.check(self.book("sau.xlsx", self.after(n)), "nhieu-trang.xlsx", n, source) if not x.startswith("công thức")]
            self.assertEqual(wrong, [], n)

    def test_values_from_before_the_edit_are_found(self):
        source = self.book("goc.xlsx", R.first())
        found = R.check(source, "nhieu-trang.xlsx", 3, source)
        self.assertTrue(any("Bán!H13" in x for x in found) and any("Tổng hợp!H1" in x for x in found), found)

    def test_a_changed_formula_and_a_lost_setting_are_found(self):
        source = self.book("goc.xlsx", R.first())
        broken = io.BytesIO()
        with zipfile.ZipFile(source) as a, zipfile.ZipFile(broken, "w") as b:
            for n in a.namelist():
                b.writestr(n, a.read(n).replace(b"SUM($G$2:G5)", b"SUM($G$2:G4)"))
        (self.d / "doi.xlsx").write_bytes(broken.getvalue())
        self.assertEqual([x for x in R.check(self.d / "doi.xlsx", "nhieu-trang.xlsx", 0, source)], ["công thức Bán!H5: =SUM($G$2:G5) thành =SUM($G$2:G4)"])
        self.assertIn("chế độ tính", R.check(source, "thu-cong.xlsx", 0, source)[-1])

    def test_the_numbers_of_the_plan(self):
        before, after = R.states("bang-ke.xlsx")
        self.assertEqual([before["Bảng kê"][k] for k in ("F3", "C8", "F8", "C9")], [453600, 61, 2775600, "Trà đào"])
        self.assertEqual([after["Bảng kê"][k] for k in ("F3", "C8", "F8", "C9")], [491400, 62, 2813400, "Trà đào"])

    def test_random_books_are_the_same_every_time_and_checked(self):
        a, b = N.Maker(7), N.Maker(7)
        self.assertEqual((a.data, a.cells), (b.data, b.cells))
        self.assertNotEqual(a.cells, N.Maker(8).cells)
        a.write(self.d / "x.xlsx")
        (self.d / "x.json").write_text(json.dumps({"Một": {"A1": a.data["Một!A1"], "B2": a.data["Một!B2"] + 1}}), encoding="utf-8")
        self.assertEqual(N.check(self.d / "x.xlsx", self.d / "x.json"), [f"Một!B2: có {a.data['Một!B2']}, phải là {a.data['Một!B2'] + 1}"])


if __name__ == "__main__":
    unittest.main()
