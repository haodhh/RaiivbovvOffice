#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Thử bộ chuyển định dạng của một bản dựng Windows, không cần mở giao diện.

    python tests/m0/convert_smoke.py <thư mục cài> <thư mục tệp mẫu> <thư mục kết quả>

Mỗi tệp mẫu được chuyển sang vài định dạng, rồi kiểm tra chữ tiếng Việt còn nguyên.
"""
import re
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

# Mã định dạng trong Common/OfficeFileFormats.h
FORMATS = {"docx": 65, "doc": 66, "odt": 67, "rtf": 68, "pptx": 129, "odp": 131, "xlsx": 257, "ods": 259, "csv": 260, "pdf": 513}
PLAN = {".docx": ("docx", "odt", "rtf", "pdf"), ".xlsx": ("xlsx", "ods", "pdf"), ".pptx": ("pptx", "odp", "pdf")}
EXPECT = {".docx": "GIẤY ĐỀ NGHỊ THANH TOÁN", ".xlsx": "Cà phê sữa đá", ".pptx": "Doanh thu tăng trưởng ổn định"}


def convert(app, src, dst, tmp):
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
    r = subprocess.run([str(conv / "x2t.exe"), str(params)], cwd=conv, capture_output=True, timeout=120)
    return r.returncode, time.perf_counter() - t


def text_of(path):
    data = path.read_bytes()
    if data[:2] == b"PK":
        with zipfile.ZipFile(path) as z:
            return "\n".join(re.sub(r"<[^>]+>", "", z.read(n).decode("utf-8", "ignore")) for n in z.namelist() if n.endswith(".xml"))
    if data[:5] == b"{\\rtf":
        return re.sub(r"\\u(-?\d+)[?*]?", lambda m: chr(int(m[1]) % 65536), data.decode("latin-1"))
    return None


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    app, samples, out = (Path(a).resolve() for a in sys.argv[1:4])
    out.mkdir(parents=True, exist_ok=True)
    bad = 0
    for src in sorted(samples.iterdir()):
        for fmt in PLAN.get(src.suffix, ()):
            dst = out / f"{src.stem}-{src.suffix[1:]}.{fmt}"
            dst.unlink(missing_ok=True)
            code, sec = convert(app, src, dst, out)
            note = ""
            ok = code == 0 and dst.is_file() and dst.stat().st_size > 500
            if ok:
                text = text_of(dst)
                if fmt == "pdf":
                    ok = dst.read_bytes()[:5] == b"%PDF-"
                    note = f"{dst.stat().st_size // 1024} KB"
                elif text is not None:
                    flat = re.sub(r"\s+", " ", text)
                    want = EXPECT[src.suffix]
                    ok = want in flat or want.replace(" ", "") in flat.replace(" ", "")
                    note = "chữ còn nguyên" if ok else "mất chữ"
            bad += not ok
            print(f"{'ĐẠT' if ok else 'SAI'}  {src.name} -> {fmt:4} mã {code}, {sec:.1f} giây {note}")
    print("tất cả đạt" if not bad else f"{bad} lỗi")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
