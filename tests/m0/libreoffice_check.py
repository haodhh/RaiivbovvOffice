#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Nhờ LibreOffice mở những tệp mà RaiivbovvOffice ghi ra, rồi so chữ, ô, công thức và trang chiếu nó đọc được.

    python tests/m0/libreoffice_check.py <kết quả convert_smoke> <kết quả run_app> <thư mục kết quả> [--soffice soffice]

LibreOffice không chung mã nguồn với nền của RaiivbovvOffice. Mỗi tệp được nó mở và lưu lại thành DOCX, XLSX hoặc PPTX,
rồi content.py đọc bản lưu đó và so với chính tệp ban đầu. PDF có trình đọc riêng ở nơi khác.
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import content  # noqa: E402
import reopen_check  # noqa: E402
import report  # noqa: E402

BACK = {"text": "docx", "sheet": "xlsx", "slides": "pptx"}


def open_with(soffice, src, out, timeout=180):
    """LibreOffice mở src và lưu thành OOXML. Trả về (đường dẫn, lý do hỏng)."""
    kind = content.read(src)["kind"]
    with tempfile.TemporaryDirectory() as profile:
        # Mỗi lần một hồ sơ riêng, để lần trước hỏng không ảnh hưởng lần sau
        cmd = [soffice, "--headless", "--norestore", f"-env:UserInstallation={Path(profile).as_uri()}", "--convert-to", BACK[kind], "--outdir", str(out), str(src)]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return None, f"LibreOffice không trả lời trong {timeout} giây"
    dst = Path(out) / f"{Path(src).stem}.{BACK[kind]}"
    if r.returncode or not dst.is_file():
        return None, f"LibreOffice trả mã {r.returncode}: {(r.stderr or r.stdout).strip()[:200]}"
    return dst, None


def compare(src, seen):
    a, b = content.read(src), content.read(seen)
    if a["kind"] == "text":
        return reopen_check.lists("đoạn", reopen_check.paragraphs(a), reopen_check.paragraphs(b))
    if a["kind"] == "slides":
        return content.slides_diff(a, b)
    # LibreOffice tự thêm hoặc bớt định dạng, nên chỉ so tên trang tính, giá trị và công thức
    found = content.sheet_diff({"sheets": [dict(s, merged=[], freeze=None, charts=0) for s in a["sheets"]]}, {"sheets": [dict(s, merged=[], freeze=None, charts=0) for s in b["sheets"]]})
    return [d for d in found if not d[0].endswith(" công thức") or not content.same_formula(d[1], (d[2] or "").replace("$", ""))]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("converted", type=Path)
    ap.add_argument("typed", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--soffice", default="soffice")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    book, error = report.Report(a.out, "readers", "smoke"), None
    names = report.CATALOG["samples"]
    try:
        for key, item in book.plan.items():
            name = names[item["kind"]]
            src = a.converted / f"{Path(name).stem}-{item['kind']}.{item['target']}" if "target" in item else a.typed / item["method"] / name
            if not src.is_file():
                book.add(key, "BLOCKED", reason=f"không có {src.name} để mở")
                continue
            folder = a.out / key.replace(".", "-")
            folder.mkdir(parents=True, exist_ok=True)
            try:
                seen, why = open_with(a.soffice, src, folder)
                found = [] if why else compare(src, seen)
            except content.Unreadable as e:
                seen, why, found = None, f"không đọc được: {e}", []
            if found:
                where, want, got = found[0]
                why = f"đọc khác ở {len(found)} chỗ, đầu tiên {where}: cần {content.show(want)}, thấy {content.show(got)}"
            book.add(key, "FAIL" if why else "PASS", reason=why)
            print(f"{'SAI' if why else 'ĐẠT':<5} {item['title']}{': ' + why if why else ''}")
    except Exception as e:
        error = f"{type(e).__name__}: {e}"
    done, code = book.finish(error)
    print(report.headline(done["verdict"], "smoke"))
    return code


if __name__ == "__main__":
    sys.exit(main())
