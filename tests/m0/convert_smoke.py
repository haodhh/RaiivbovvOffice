#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Thử bộ chuyển định dạng của một bản dựng Windows, không cần mở giao diện.

    python tests/m0/convert_smoke.py <thư mục cài> <thư mục tệp mẫu> <thư mục kết quả>
        [--profile smoke|qualification] [--only docx,xlsx] [--package <zip|exe>] [--timeout 120]

Ba tệp mẫu được đổi thành mười tệp. Mỗi tệp được đọc lại bằng bộ đọc riêng (content.py) và so với tệp gốc: từng
đoạn, từng ô, công thức, số trang chiếu, chữ và ảnh trong PDF. Đổi cùng đuôi mà mọi phần bên trong giống hệt thì
ghi là bản sao nguyên trạng, vì nó không chứng minh được gì về việc ghi lại tài liệu.
Kết quả: results.json, summary.md, manifest.json. Mã thoát như report.py.
"""
import argparse
import json
import re
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent))
import content  # noqa: E402
import manifest  # noqa: E402
import report  # noqa: E402

# Mã định dạng trong Common/OfficeFileFormats.h
FORMATS = {"docx": 65, "doc": 66, "odt": 67, "rtf": 68, "pptx": 129, "odp": 131, "xlsx": 257, "ods": 259, "csv": 260, "pdf": 513}
SAME = {"docx": "docx", "xlsx": "xlsx", "pptx": "pptx"}

# Những dòng phải hiện nguyên vẹn khi in bang-ke.xlsx, và số trang của mỗi tệp mẫu khi đổi sang PDF
ROWS = ["BẢNG KÊ BÁN HÀNG THÁNG 12", "Ngày Tên hàng Số lượng Đơn giá Thuế Thành tiền", "18/12/2026 Cà phê sữa đá 12 35,000 ₫ 8% 453,600 ₫",
        "19/12/2026 Phở bò 8 65,000 ₫ 8% 561,600 ₫", "20/12/2026 Bánh cuốn 15 40,000 ₫ 8% 648,000 ₫", "21/12/2026 Nước ép ổi 6 45,000 ₫ 8% 291,600 ₫",
        "22/12/2026 Trà đào 20 38,000 ₫ 8% 820,800 ₫", "Tổng cộng 61 2,775,600 ₫", "Mặt hàng cao nhất Trà đào"]
PAGES = {"docx": 2, "xlsx": 2, "pptx": 2}


def convert(app, src, dst, tmp, timeout=120, program=None):
    """Gọi x2t. Trả về (mã thoát, số giây, dòng lỗi). Quá giờ thì mã là None. program: chương trình thay x2t, để thử."""
    conv = app / "converter"
    params = tmp / (dst.name + ".xml")
    params.write_text(
        '<?xml version="1.0" encoding="utf-8"?><TaskQueueDataConvert>'
        f"<m_sFileFrom>{escape(str(src))}</m_sFileFrom><m_sFileTo>{escape(str(dst))}</m_sFileTo>"
        f"<m_nFormatTo>{FORMATS[dst.suffix[1:]]}</m_nFormatTo>"
        f"<m_sThemeDir>{escape(str(app / 'editors/sdkjs/slide/themes'))}</m_sThemeDir>"
        "<m_bDontSaveAdditional>true</m_bDontSaveAdditional>"
        f"<m_sFontDir>{escape(str(conv))}</m_sFontDir><m_sAllFontsPath>{escape(str(conv / 'AllFonts.js'))}</m_sAllFontsPath>"
        "<m_nCsvTxtEncoding>46</m_nCsvTxtEncoding><m_nCsvDelimiter>4</m_nCsvDelimiter>"
        "</TaskQueueDataConvert>", encoding="utf-8")
    t = time.perf_counter()
    try:
        r = subprocess.run([*(program or [str(conv / "x2t.exe")]), str(params)], cwd=conv, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, time.perf_counter() - t, f"quá {timeout} giây, đã dừng"
    return r.returncode, time.perf_counter() - t, r.stderr.decode("utf-8", "replace").strip()[:300]


def copied(src, dst):
    """'bytes' khi hai tệp giống hệt, 'parts' khi chỉ nén lại đúng các phần cũ, None khi nội dung được ghi mới."""
    if src.read_bytes() == dst.read_bytes():
        return "bytes"
    try:
        with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst) as b:
            if set(a.namelist()) == set(b.namelist()) and all(a.read(n) == b.read(n) for n in a.namelist()):
                return "parts"
    except zipfile.BadZipFile:
        pass
    return None


def group(text):
    """35.000 và 35,000 là một số, viết theo vùng khác nhau."""
    return re.sub(r"(?<=\d)[.,](?=\d{3}\b)", ",", content.flat(text))


def inspect(src, dst):
    """So tệp đổi được với tệp gốc. Trả về (danh sách khác biệt, ghi chú)."""
    source, output, notes = content.read(src), content.read(dst), {}
    if output["kind"] == "pages":
        kind = src.suffix[1:].lower()
        notes["pages"] = len(output["pages"])
        shown = None
        if source["kind"] == "sheet":
            lines = {group(line) for p in output["pages"] for line in p["lines"]}
            shown = {}
            found = [(f"dòng in {i}", r, None) for i, r in enumerate(ROWS, 1) if group(r) not in lines]
        else:
            found = []
        found += content.differences(source, output, shown)
        if len(output["pages"]) != PAGES[kind]:
            found.append(("số trang PDF", PAGES[kind], len(output["pages"])))
        return found, notes
    if output["kind"] == "sheet":
        empty = [f"{s['name']}!{ref}" for s in output["sheets"] for ref, c in s["cells"].items() if c.get("formula") and c["value"] is None]
        if empty:
            notes["formulas_without_value"] = len(empty)
    return content.differences(source, output), notes


def run(app, samples, out, profile="smoke", only=(), package=None, timeout=120, command=None, say=print):
    app, samples, out = (Path(p).resolve() for p in (app, samples, out))
    book = report.Report(out, "convert", profile, only)
    try:
        data, status, why = manifest.collect(app, samples, package, command)
        (out / "manifest.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        if status != "PASS" and profile != "qualification":
            status = "SKIP"
        book.add("convert.source", status, reason=why, actual=data["product"].get("commit"))
        for key, item in book.plan.items():
            if item["need"] == "skip" or "target" not in item:
                continue
            src = samples / report.CATALOG["samples"][item["kind"]]
            dst = out / f"{src.stem}-{item['kind']}.{item['target']}"
            dst.unlink(missing_ok=True)
            status, reason, actual = attempt(app, src, dst, out, timeout)
            book.add(key, status, expected="nội dung như tệp gốc", actual=actual, reason=reason, artifacts=[dst.name] if dst.is_file() else None)
            say(f"{report.STATUS[status]:<5} {src.name} -> {item['target']:4} {reason or ''}{summary_of(actual)}")
        strange = sorted(p.name for p in samples.iterdir() if p.name not in report.CATALOG["samples"].values()) if samples.is_dir() else []
        if strange:
            say(f"      tệp không có trong danh mục, không thử: {', '.join(strange[:5])}")
        error = None
    except Exception as e:                                            # lỗi của trình thử: vẫn phải có sổ, và không được là đạt
        error = f"{type(e).__name__}: {e}"
    done, code = book.finish(error)
    say(report.headline(done["verdict"], profile))
    return code


def summary_of(actual):
    if not actual:
        return ""
    bits = [f"{actual['seconds']:.1f} giây"]
    if actual.get("copy"):
        bits.append("bản sao nguyên trạng, không chứng minh việc ghi lại")
    if actual.get("pages"):
        bits.append(f"{actual['pages']} trang")
    if actual.get("formulas_without_value"):
        bits.append(f"{actual['formulas_without_value']} ô công thức không có giá trị lưu")
    return " (" + ", ".join(bits) + ")"


def attempt(app, src, dst, tmp, timeout):
    if not src.is_file():
        return "BLOCKED", f"thiếu tệp mẫu {src.name}", None
    if not (app / "converter" / "x2t.exe").is_file():
        return "BLOCKED", "không có converter/x2t.exe trong thư mục cài", None
    try:
        code, seconds, stderr = convert(app, src, dst, tmp, timeout)
    except OSError as e:
        return "BLOCKED", f"không chạy được x2t: {e}", None
    actual = {"exit": code, "seconds": round(seconds, 2)}
    if code != 0:
        return "FAIL", stderr if code is None else f"x2t trả mã {code} {stderr}".strip(), actual
    if not dst.is_file():
        return "FAIL", "x2t báo xong nhưng không có tệp kết quả", actual
    actual["size"] = dst.stat().st_size
    if SAME.get(src.suffix[1:]) == dst.suffix[1:]:
        actual["copy"] = copied(src, dst)
    try:
        found, notes = inspect(src, dst)
    except ImportError as e:
        return "BLOCKED", f"máy thiếu thư viện {e.name}: pip install -r tests/requirements.txt", actual
    except content.Unreadable as e:
        return "FAIL", f"{dst.name} không đọc được: {e}", actual
    actual.update(notes)
    if found:
        where, want, got = found[0]
        actual["differences"] = [f"{w}: cần {content.show(x)}, thấy {content.show(y)}" for w, x, y in found[:5]]
        return "FAIL", f"{dst.name}, {len(found)} khác biệt, đầu tiên ở {where}: cần {content.show(want)}, thấy {content.show(got)}", actual
    return "PASS", None, actual


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("app")
    ap.add_argument("samples")
    ap.add_argument("out")
    ap.add_argument("--profile", choices=("smoke", "qualification"), default="smoke")
    ap.add_argument("--only", default="", help="chỉ đổi các loại tệp gốc này, ví dụ docx,xlsx")
    ap.add_argument("--package", help="ZIP hoặc bộ cài mà bản đang thử đi ra")
    ap.add_argument("--timeout", type=float, default=120, help="giây cho mỗi lần đổi")
    a = ap.parse_args(argv)
    only = [k for k in a.only.split(",") if k]
    if only and a.profile == "qualification":
        ap.error("--only không đi cùng nghiệm thu")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        return run(a.app, a.samples, a.out, "selection" if only else a.profile, only, a.package, a.timeout,
                   [Path(__file__).name, *(argv if argv is not None else sys.argv[1:])])
    except report.Broken as e:
        print(f"sổ hỏng: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
