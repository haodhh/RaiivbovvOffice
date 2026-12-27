# SPDX-License-Identifier: AGPL-3.0-only
"""Lượt chạy bộ mẫu không được báo đạt khi thiếu mẫu, thiếu lần sửa, tệp lưu ra bị mất, hay chỉ chạy một phần. Và phần so hình phải khoanh đúng chỗ."""
import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / "compat"), str(HERE / "m0")]
import ledger as L  # noqa: E402
import render as R  # noqa: E402

STEP = {"type": "x"}


class Runs(unittest.TestCase):
    """Ba mẫu giả: một tệp chỉ mở, một tệp sửa một lần, một tệp sửa hai lần, thêm một chỗ dành cho tệp thật."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.samples, self.out = Path(tmp.name) / "mau", Path(tmp.name) / "ra"
        self.samples.mkdir()
        (self.out / "tep").mkdir(parents=True)
        self.listed, self.results = [], []
        for key, kind, step in (("PDF-01", "pdf", None), ("DOCX-01", "docx", STEP), ("XLSX-01", "xlsx", {**STEP, "then": STEP})):
            file, answer = f"{key.lower()}.{kind}", json.dumps({"keep": {}, "edit": step})
            (self.samples / file).write_bytes(key.encode())
            (self.samples / f"{key}.json").write_text(answer, encoding="utf-8", newline="\n")
            self.listed.append({"id": key, "file": file, "kind": kind, "critical": True, "origin": "generated", "sha256": hashlib.sha256(key.encode()).hexdigest(), "answer_sha256": hashlib.sha256(answer.encode()).hexdigest()})
            saved = f"{key} đã sửa".encode()
            (self.out / "tep" / file).write_bytes(saved)
            times = L.edits({"edit": step})
            self.results.append({"id": key, "file": file, "rounds": [{"n": n + 1, "open": 1.0, **({"diffs": []} if n < times else {})} for n in range(max(1, times))], "saved": hashlib.sha256(saved).hexdigest() if times else None})
        self.listed.append({"id": "DOCX-30", "kind": "docx", "critical": True, "origin": "real", "sha256": None})

    def judge(self, scope="public", only=(), rounds=2):
        rows = L.audit(L.plan(self.samples, scope, only, self.listed), self.results, self.out, rounds)
        levels = {level for level, _ in rows}
        return 1 if 1 in levels else 3 if 3 in levels else 0, "\n".join(t for _, t in rows)

    def test_a_full_run(self):
        code, said = self.judge()
        self.assertEqual(code, 0, said)
        self.assertIn("3 mẫu chính (1 DOCX, 1 XLSX, 0 PPTX, 1 PDF) và 0 mẫu phụ: chỉ mở 1/1, sửa một lần 1/1, sửa hai lần 1/1", said)
        self.assertIn("1 chỗ dành cho tệp thật chưa có: DOCX-30", said)

    def test_the_inner_acceptance_needs_the_real_files(self):
        self.assertEqual(self.judge("full")[0], 3)

    def test_only_a_part_is_never_the_whole(self):
        self.results = self.results[1:2]
        code, said = self.judge(only=["DOCX-01"])
        self.assertEqual(code, 3)
        self.assertIn("để chẩn đoán", said)

    def test_no_samples_at_all(self):
        for p in self.samples.iterdir():
            p.unlink()
        self.results = []
        code, said = self.judge()
        self.assertEqual(code, 3)
        self.assertIn("không có mẫu nào để chạy", said)
        self.assertIn("mẫu thiếu: PDF-01", said)

    def test_a_missing_or_changed_sample(self):
        (self.samples / "pdf-01.pdf").unlink()
        self.assertEqual(self.judge()[0], 1, "kết quả của một mẫu không còn là kết quả lạ")
        self.results = self.results[1:]
        self.assertEqual(self.judge()[0], 3)
        (self.samples / "docx-01.docx").write_bytes(b"khac")
        code, said = self.judge()
        self.assertEqual(code, 1)
        self.assertIn("docx-01.docx khác bản ghi", said)
        (self.samples / "DOCX-01.json").write_text("{}", encoding="utf-8")
        self.assertIn("DOCX-01.json", self.judge()[1])

    def test_strange_and_double_results(self):
        self.results.append({**self.results[0], "id": "DOCX-99"})
        self.assertIn("DOCX-99: kết quả không có trong kế hoạch", self.judge()[1])
        self.results[-1] = self.results[0]
        code, said = self.judge()
        self.assertEqual(code, 1)
        self.assertIn("PDF-01: có 2 kết quả", said)
        self.listed.append(self.listed[0])
        self.assertIn("có hai lần trong danh mục", self.judge()[1])

    def test_a_round_that_never_happened(self):
        self.results[2]["rounds"].pop()
        code, said = self.judge()
        self.assertEqual(code, 1)
        self.assertIn("XLSX-01: sửa và đọc lại được 1 lần, đáp án có 2", said)
        self.assertIn("sửa hai lần 0/1", said)
        self.assertEqual(self.judge(rounds=1)[0], 0, "chỉ định chạy một vòng thì một lần sửa là đủ")
        self.results[2]["rounds"][0].pop("diffs")
        self.assertEqual(self.judge(rounds=1)[0], 1)

    def test_an_output_that_is_gone_or_was_changed(self):
        (self.out / "tep" / "docx-01.docx").write_bytes(b"ai do sua")
        self.assertIn("khác với lúc vừa lưu", self.judge()[1])
        (self.out / "tep" / "docx-01.docx").unlink()
        code, said = self.judge()
        self.assertEqual(code, 1)
        self.assertIn("DOCX-01: tệp lưu ra không còn", said)

    def test_a_sample_nobody_ran(self):
        self.results.pop()
        code, said = self.judge()
        self.assertEqual(code, 3)
        self.assertIn("XLSX-01: chưa chạy", said)

    def test_the_real_list(self):
        listed = json.loads((HERE / "compat" / "manifest.json").read_text(encoding="utf-8"))["files"]
        main = [e for e in listed if "set" not in e]
        self.assertEqual((len(main), sum(e["origin"] == "real" for e in main), len(listed) - len(main)), (120, 20, 6))

    # ---------- so hình: tệp đã sửa mà mất thì phải nói, không được lặng lẽ bỏ qua ----------
    def render(self, *more):
        (self.out / "ket-qua.json").write_text(json.dumps(self.results), encoding="utf-8")
        said = io.StringIO()
        plan = L.plan
        with mock.patch.object(R.ledger, "plan", lambda s: plan(s, listed=self.listed)), mock.patch.object(R, "with_app", lambda _: None), mock.patch.object(R.json, "loads", side_effect=lambda t: {"files": self.listed} if '"files"' in t[:200] and '"version"' in t[:40] else json.JSONDecoder().decode(t)), \
                mock.patch.object(R, "compare", lambda *a, **k: ([], [])), mock.patch.object(R, "edit"), contextlib.redirect_stdout(said):
            code = R.main([str(self.samples), str(self.out), str(self.out / "hinh"), "--with", "app=x", *more])
        return code, said.getvalue()

    def test_render_names_what_it_did_not_compare(self):
        (self.out / "tep" / "docx-01.docx").unlink()
        self.results[2]["rounds"][1] = {"n": 2, "error": "không lưu được"}
        code, said = self.render()
        self.assertEqual(code, 1, said)
        self.assertIn("DOCX-01 docx-01.docx\n        tệp lưu ra không còn", said)
        self.assertIn("vòng thử hỏng nên không có bản để so", said)
        self.assertIn("1 mẫu chỉ mở, không sửa, nên không có bản nào để so: PDF-01", said)

    def test_render_of_a_part(self):
        self.results = []
        self.assertEqual(self.render("--only", "PDF")[0], 3, "không so được tệp nào")


class Marks(unittest.TestCase):
    def test_every_page_gets_its_own_marks(self):
        found = [(2, "mất 3 chữ", [[72, 72, 144, 144]]), (2, "5 chữ lệch dọc", [[0, 0, 36, 36]]), (5, "1 hình lệch chỗ", [[10, 10, 20, 20]]), (0, "cần 7 trang, thấy 6", [])]
        self.assertEqual(R.boxes_on(found, 2, 144), [[144, 144, 288, 288], [0, 0, 72, 72]])
        self.assertEqual(R.boxes_on(found, 5, 72), [[10, 10, 20, 20]])
        self.assertEqual(R.boxes_on(found, 1, 72), [])

    def test_pages_to_look_at(self):
        found = [(p, "x", []) for p in (9, 3, 4, 5, 6, 7, 8)]
        self.assertEqual(R.pictured(found, [10, 10]), [3, 4, 5, 6, 7, 8])
        self.assertEqual(R.pictured(found, [24, 22]), [3, 4, 5, 6, 22, 24], "khác số trang thì xem cả hai trang cuối")
        self.assertEqual(R.pictured([(0, "cần 2 trang, thấy 1", [])], [2, 1]), [1, 2])

    def test_two_pages_that_differ_are_drawn_with_marks_in_place(self):
        """Cùng một bộ vẽ, hai bản PDF khác nhau ở trang 2 và trang 3, bản sau thiếu một trang."""
        from corpus.pdfs import Pdf
        from PIL import Image

        def paper(path, *pages):
            d = Pdf("So trang")
            for lines in pages:
                p = d.page()
                for i, t in enumerate(lines):
                    p.text(60, 80 + 30 * i, t)
            path.write_bytes(d.bytes())
        with tempfile.TemporaryDirectory() as tmp:
            want, got = Path(tmp) / "a.pdf", Path(tmp) / "b.pdf"
            paper(want, ["Trang đầu"], ["Tổng cộng 1.950.000", "Người lập"], ["Ký tên", "Đóng dấu"], ["Phụ lục"])
            paper(got, ["Trang đầu"], ["Tổng cộng 1.950.001", "Người lập"], ["Ký tên"])
            found = R.compare_words(want, got, 1.5, 3)
            self.assertEqual(found[0][:2], (0, "cần 4 trang, thấy 3"))
            pages = [R.pages_of(want), R.pages_of(got)]
            shown = R.pictured(found, pages)
            self.assertTrue({2, 3, 4} <= set(shown), (found, shown))
            for p in shown:
                a, b = (R.draw_page(f, p, 72) for f in (want, got))
                self.assertEqual(a.size, b.size)
                for l, t, r, d in R.boxes_on(found, p, 72):
                    self.assertTrue(0 <= l < r <= a.width and 0 <= t < d <= a.height, (p, found))
                    self.assertLess(min(a.crop((int(l), int(t), int(r) + 1, int(d) + 1)).convert("L").getdata()), 128, "khung phải trùm lên chữ")
            self.assertTrue(any(R.boxes_on(found, 2, 72)))
            self.assertIn((220, 30, 30), set(R.draw_page(got, 4, 72).getdata()), "trang không có là tờ gạch chéo")
            self.assertIsInstance(R.draw_page(want, 1, 72), Image.Image)


if __name__ == "__main__":
    unittest.main()
