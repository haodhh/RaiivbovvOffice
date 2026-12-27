# SPDX-License-Identifier: AGPL-3.0-only
"""Bộ thử chuyển đổi không được báo đạt khi thiếu phép thử hoặc khi đầu ra bị hỏng."""
import contextlib
import copy
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fakes  # noqa: E402
import content  # noqa: E402
import convert_smoke as C  # noqa: E402
import report  # noqa: E402


def lines_of(source, name):
    """Chữ mỗi trang của bản PDF đúng."""
    if source["kind"] == "slides":
        return source["slides"]
    if source["kind"] == "sheet":
        return [C.ROWS[1:] + C.ROWS[:1], ["Doanh thu theo món"]]
    body = []
    for b in source["blocks"]:
        body += [b[1]] if b[0] == "p" else [" ".join(r) for r in b[1]]
    half = len(body) // 2
    return [source["header"] + [f"Trang {n}"] + part for n, part in enumerate((body[:half], body[half:]), 1)]


def good(app, src, dst, tmp, timeout=120):
    source, kind = content.read(src), dst.suffix[1:]
    if kind == src.suffix[1:]:
        shutil.copy(src, dst)
    elif kind == "pdf":
        fakes.pdf(dst, lines_of(source, src.name), images=source.get("images", 0))
    else:
        getattr(fakes, kind)(dst, source)
    return 0, 0.1, ""


@fakes.needs_readers
class Convert(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.samples, self.out, self.app = root / "mau", root / "ra", root / "app"
        (self.app / "converter").mkdir(parents=True)
        (self.app / "converter" / "x2t.exe").write_bytes(b"MZ")

    def run_suite(self, convert=good, profile="smoke", only=(), samples=True, source=({"product": {}}, "BLOCKED", "gói giả")):
        if samples:
            fakes.samples(self.samples)
        self.said = []
        # Hồ sơ máy mất vài giây mỗi lần, có bài thử riêng ở test_manifest.py
        with mock.patch.object(C, "convert", convert), mock.patch.object(C.manifest, "collect", lambda *a: source):
            code = C.run(self.app, self.samples, self.out, profile, only, say=self.said.append)
        self.book = json.loads((self.out / "results.json").read_text(encoding="utf-8"))
        self.cases = {c["id"]: c for c in self.book["cases"]}
        self.assertTrue((self.out / "summary.md").is_file())
        return code

    def change(self, target, edit):
        """Bộ chuyển đúng, trừ một loại đích bị làm hỏng."""
        def convert(app, src, dst, tmp, timeout=120):
            source = copy.deepcopy(content.read(src))
            if f"{src.suffix[1:]}.{dst.suffix[1:]}" != target:
                return good(app, src, dst, tmp)
            edit(source, dst)
            return 0, 0.1, ""
        return convert

    def test_all_ten_conversions_pass(self):
        self.assertEqual(self.run_suite(), 0, self.said)
        done = [c for c in self.cases.values() if c["id"] != "convert.source"]
        self.assertEqual(len(done), 10)
        self.assertEqual({c["status"] for c in done}, {"PASS"})
        self.assertEqual(sorted(k for k, c in self.cases.items() if (c.get("actual") or {}) and isinstance(c["actual"], dict) and c["actual"].get("copy")),
                         ["convert.docx.docx", "convert.pptx.pptx", "convert.xlsx.xlsx"])
        self.assertTrue(self.book["verdict"]["ok"])
        self.assertFalse(self.book["verdict"]["accepted"], "smoke không được dùng để nghiệm thu")

    def test_empty_folder_is_not_a_pass(self):
        self.samples.mkdir()
        self.assertEqual(self.run_suite(samples=False), 3)
        self.assertEqual({c["status"] for k, c in self.cases.items() if k != "convert.source"}, {"BLOCKED"})
        self.assertNotIn("Tất cả đạt", " ".join(self.said))

    def test_missing_folder_is_not_a_pass(self):
        self.assertEqual(self.run_suite(samples=False), 3)

    def test_wrong_extension_counts_as_missing(self):
        fakes.samples(self.samples)
        (self.samples / "bang-ke.xlsx").rename(self.samples / "bang-ke.xls")
        self.assertEqual(self.run_suite(samples=False), 3)
        self.assertEqual(self.cases["convert.xlsx.pdf"]["status"], "BLOCKED")
        self.assertEqual(self.cases["convert.docx.pdf"]["status"], "PASS")
        self.assertIn("bang-ke.xls", " ".join(self.said))

    def test_hung_converter_is_stopped_and_fails(self):
        code, seconds, why = C.convert(self.app, Path("a.docx"), self.app / "a.pdf", self.app, timeout=1, program=[sys.executable, "-c", "import time; time.sleep(60)"])
        self.assertIsNone(code)
        self.assertLess(seconds, 10)
        self.assertEqual(self.run_suite(lambda *a: (None, 1.0, why)), 1)
        self.assertEqual(self.cases["convert.docx.pdf"]["status"], "FAIL")
        self.assertIn("đã dừng", self.cases["convert.docx.pdf"]["reason"])

    def test_error_code_and_missing_output_fail(self):
        self.assertEqual(self.run_suite(lambda *a: (80, 0.1, "x")), 1)
        self.assertIn("mã 80", self.cases["convert.docx.odt"]["reason"])
        shutil.rmtree(self.out)
        self.assertEqual(self.run_suite(lambda *a: (0, 0.1, "")), 1)
        self.assertIn("không có tệp kết quả", self.cases["convert.docx.odt"]["reason"])

    def test_no_converter_is_blocked(self):
        (self.app / "converter" / "x2t.exe").unlink()
        self.assertEqual(self.run_suite(), 3)

    def test_crash_of_the_checker_is_never_a_pass(self):
        def crash(*a):
            raise RuntimeError("hỏng")
        self.assertEqual(self.run_suite(crash), 3)
        self.assertIn("RuntimeError", self.book["error"])
        self.assertFalse(self.book["verdict"]["ok"])

    def test_missing_library_is_blocked(self):
        fakes.samples(self.samples)
        with mock.patch.dict(sys.modules, {"pypdfium2": None}):
            self.assertEqual(self.run_suite(samples=False), 3)
        self.assertEqual(self.cases["convert.docx.pdf"]["status"], "BLOCKED")
        self.assertIn("pypdfium2", self.cases["convert.docx.pdf"]["reason"])

    def test_only_runs_the_chosen_part_and_says_so(self):
        self.assertEqual(self.run_suite(profile="selection", only=["pptx"]), 0)
        self.assertEqual(self.cases["convert.docx.pdf"]["status"], "SKIP")
        self.assertFalse(self.book["verdict"]["accepted"])

    def test_qualification_needs_a_known_package(self):
        self.assertEqual(self.run_suite(profile="qualification"), 3)
        self.assertEqual(self.cases["convert.source"]["status"], "BLOCKED")
        shutil.rmtree(self.out)
        self.assertEqual(self.run_suite(profile="qualification", source=({"product": {"commit": "a" * 40}}, "PASS", None)), 0)
        self.assertTrue(self.book["verdict"]["accepted"])

    def broken(self, target, edit, *expected):
        self.assertEqual(self.run_suite(self.change(target, edit)), 1, f"không phát hiện: {expected}")
        failed = [k for k, c in self.cases.items() if c["status"] == "FAIL"]
        self.assertEqual(failed, [f"convert.{target}"])
        reason = self.cases[f"convert.{target}"]["reason"]
        self.assertIn(f"-{target.split('.')[0]}.{target.split('.')[1]}", reason, "phải nêu tên tệp")
        for text in expected:
            self.assertIn(text, reason)

    def test_pdf_cut_after_its_header(self):
        self.broken("docx.pdf", lambda s, d: d.write_bytes(b"%PDF-1.7\n%\xe2\xe3\n" + b"0" * 900), "không đọc được")

    def test_pdf_without_spaces(self):
        self.broken("docx.pdf", lambda s, d: fakes.pdf(d, [[x.replace(" ", "") if "Kính" in x else x for x in p] for p in lines_of(s, "")], images=1), "sai khoảng trắng", "Kính gửi: Ban Giám đốc")

    def test_pdf_without_the_picture(self):
        self.broken("docx.pdf", lambda s, d: fakes.pdf(d, lines_of(s, "")), "số ảnh")

    def test_pdf_with_one_page_missing(self):
        self.broken("pptx.pdf", lambda s, d: fakes.pdf(d, s["slides"][:1]), "số trang")

    def test_pdf_with_a_wrong_amount(self):
        self.broken("xlsx.pdf", lambda s, d: fakes.pdf(d, [[x.replace("2,775,600", "2,775,601") for x in p] for p in lines_of(s, "")]), "2,775,600")

    def test_vietnamese_digit_grouping_is_the_same_amount(self):
        self.assertEqual(self.run_suite(self.change("xlsx.pdf", lambda s, d: fakes.pdf(d, [[x.replace(",", ".") for x in p] for p in lines_of(s, "")]))), 0)

    def test_formula_replaced_by_its_value(self):
        def edit(s, d):
            s["sheets"][0]["cells"]["F3"] = {"value": ["number", 453600.0]}
            fakes.ods(d, s)
        self.broken("xlsx.ods", edit, "Bảng kê!F3 công thức", "ROUND(C3*D3*(1+E3),0)")

    def test_number_stored_as_text(self):
        def edit(s, d):
            s["sheets"][0]["cells"]["C3"] = {"value": ["text", "12"]}
            fakes.ods(d, s)
        self.broken("xlsx.ods", edit, "Bảng kê!C3")

    def test_lost_chart_and_frozen_rows(self):
        def edit(s, d):
            s["sheets"][0].update(charts=0, freeze=None)
            fakes.ods(d, s)
        self.broken("xlsx.ods", edit, "2 khác biệt", "vùng cố định")

    def test_missing_slide(self):
        def edit(s, d):
            s["slides"].pop()
            fakes.odp(d, s)
        self.broken("pptx.odp", edit, "số trang chiếu", "cần 2, thấy 1")

    def test_swapped_paragraphs_on_a_slide(self):
        def edit(s, d):
            s["slides"][0][1:3] = reversed(s["slides"][0][1:3])
            fakes.odp(d, s)
        self.broken("pptx.odp", edit, "trang chiếu 1 đoạn 2")

    def test_changed_table_cell(self):
        def edit(s, d):
            next(b for b in s["blocks"] if b[0] == "t")[1][3][3] = "1.950.001"
            fakes.odt(d, s)
        self.broken("docx.odt", edit, "hàng 4 ô 4", "1.950.000")

    def test_lost_tone_mark_and_lost_footer(self):
        def edit(s, d):
            s["blocks"] = [[b[0], b[1].replace("NGHỊ", "NGHI")] if b[0] == "p" else b for b in s["blocks"]]
            fakes.rtf(d, s)
        self.broken("docx.rtf", edit, "GIẤY ĐỀ NGHỊ THANH TOÁN")
        shutil.rmtree(self.out)

        def edit(s, d):  # noqa: F811
            s["footer"] = []
            fakes.rtf(d, s)
        self.broken("docx.rtf", edit, "chân trang")

    def test_truncated_rtf_and_zip(self):
        def cut(writer):
            def edit(s, d):
                writer(d, s)
                d.write_bytes(d.read_bytes()[:-200])
            return edit
        self.broken("docx.rtf", cut(fakes.rtf), "không đọc được")
        shutil.rmtree(self.out)
        self.broken("docx.odt", cut(fakes.odt), "không đọc được")


class Formulas(unittest.TestCase):
    def test_openformula_is_read_like_excel(self):
        for odf, excel in (("of:=ROUND([.C3]*[.D3]*(1+[.E3]);0)", "ROUND(C3*D3*(1+E3),0)"), ("of:=SUM([.F3:.F7])", "SUM(F3:F7)"),
                           ('of:=IF([.A1]="a;b";1;2)', 'IF(A1="a;b",1,2)'), ("of:=['Bảng kê'.$F$8]", "'Bảng kê'!$F$8"), ("of:=[$Sheet2.A1]", "Sheet2!A1")):
            self.assertEqual(content.of_formula(odf), excel)


class Judge(unittest.TestCase):
    def book(self, profile="smoke", only=(), method=None, drop=(), suite="app", **changes):
        cases = []
        for key, item in report.plan(suite, profile, only, method).items():
            if item["need"] == "skip" or key in drop:
                continue
            total, most = item.get("total"), item.get("most")
            count = {"expected": total, "actual": total} if total else {"expected": most, "actual": most / 4} if most else {}
            cases.append({"id": key, "status": "PASS", **count, **changes.get(key.replace(".", "_"), {})})
        return {"schema": 1, "suite": suite, "profile": profile, "only": list(only), "method": method, "finished": "x", "cases": cases}

    def test_everything_passes(self):
        done, code = report.judge(self.book("qualification"))
        self.assertEqual((code, done["verdict"]["accepted"]), (0, True))
        done, code = report.judge(self.book())
        self.assertEqual((code, done["verdict"]["accepted"]), (0, False))

    def test_missing_case_is_blocked(self):
        for key in ("app.network", "app.type.vni.pdf", "app.cells.telex.xlsx", "app.close"):
            done, code = report.judge(self.book("qualification", drop=[key]))
            self.assertEqual(code, 3, key)
            self.assertEqual(next(c for c in done["cases"] if c["id"] == key)["status"], "BLOCKED")

    def test_absent_wps_is_fine_in_smoke_only(self):
        gone = {f"app_reopen_{m}_{k}": {"status": "SKIP", "reason": "máy không có WPS"} for m in ("telex", "vni") for k in ("docx", "xlsx", "pptx")}
        self.assertEqual(report.judge(self.book(**gone))[1], 0)
        self.assertEqual(report.judge(self.book("qualification", **gone))[1], 3)
        broken = {"app_reopen_telex_docx": {"status": "FAIL", "reason": "WPS đòi sửa tệp"}}
        self.assertEqual(report.judge(self.book(**broken))[1], 1)

    def test_count_must_match_the_catalog(self):
        for change in ({"actual": 19}, {"expected": 0, "actual": 0}, {"expected": None, "actual": None}):
            self.assertEqual(report.judge(self.book(app_type_telex_docx=change))[1], 3)

    def test_seconds_lost_have_an_upper_limit(self):
        most = {k: i["most"] for k, i in report.plan("recover", "smoke").items() if "most" in i}
        self.assertEqual((most["recover.docx"], most["recover.steady.pdf"]), (report.CATALOG["recover_seconds"], report.CATALOG["recover_steady"]["lost"]))
        self.assertEqual(report.judge(self.book(suite="recover"))[1], 0)
        for change in ({"actual": 0}, {"actual": most["recover.steady.pdf"]}):
            self.assertEqual(report.judge(self.book(suite="recover", recover_steady_pdf=change))[1], 0, change)
        for change in ({"actual": most["recover.steady.pdf"] + 0.1}, {"actual": None}, {"actual": -1}, {"expected": 60}):
            self.assertEqual(report.judge(self.book(suite="recover", recover_steady_pdf=change))[1], 3, change)

    def test_changed_dash_is_shown_but_tracked_elsewhere(self):
        done, code = report.judge(self.book(app_dash_telex_pptx={"status": "FAIL", "reason": "- thành –"}))
        self.assertEqual((code, done["verdict"]["known"]), (0, ["app.dash.telex.pptx"]))
        self.assertIn("B12", report.summary(done))

    def test_empty_unfinished_duplicate_and_unknown(self):
        self.assertEqual(report.judge(dict(self.book(), cases=[]))[1], 3)
        self.assertEqual(report.judge(dict(self.book(), finished=None))[1], 3)
        book = self.book()
        for cases in (book["cases"] + book["cases"][:1], book["cases"] + [{"id": "app.lạ", "status": "PASS"}], [{"id": "app.start", "status": "OK"}], [{"id": "app.start", "status": "SKIP"}]):
            with self.assertRaises(report.Broken):
                report.judge(dict(book, cases=cases))

    def test_selection_and_real_keys(self):
        done, code = report.judge(self.book("selection", ["xlsx"]))
        self.assertEqual((code, done["verdict"]["accepted"]), (0, False))
        done, code = report.judge(self.book("real-keys", method="vni"))
        self.assertEqual((code, done["verdict"]["accepted"]), (0, True))
        self.assertEqual({c["status"] for c in done["cases"] if ".telex." in c["id"] or c["id"] == "app.network"}, {"SKIP"})
        for wrong in (("app", "smoke", ["xlsx"]), ("app", "selection", []), ("app", "real-keys", [], None), ("app", "selection", ["doc"]), ("convert", "real-keys", [], "vni")):
            with self.assertRaises(report.Broken):
                report.plan(*wrong)

    def test_interrupted_run_still_has_a_book(self):
        with tempfile.TemporaryDirectory() as d:
            book = report.Report(d, "app", "smoke")
            book.add("app.start", "PASS")
            with contextlib.redirect_stdout(io.StringIO()) as said:
                self.assertEqual(report.main(["judge", d]), 3)
            self.assertIn("dừng giữa chừng", said.getvalue())
            with self.assertRaises(report.Broken):
                book.add("app.start", "PASS")


if __name__ == "__main__":
    unittest.main()
