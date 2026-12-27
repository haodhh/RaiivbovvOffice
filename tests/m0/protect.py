#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Khóa hoặc mở khóa một tệp DOCX, XLSX hoặc PPTX bằng bộ chuyển của bản đang thử.

    python tests/m0/protect.py lock|open <thư mục cài> <tệp> <tệp mới> <mật khẩu>

Mã 0 khi được. lock: tệp mới phải là gói đã mã hóa. open: tệp nguồn phải đang mã hóa, và mật khẩu phải đúng.
"""
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent))
import convert_smoke  # noqa: E402


OLE = b"\xd0\xcf\x11\xe0"                                            # tệp OOXML có mật khẩu nằm trong vỏ OLE, không còn là ZIP


def head(path):
    return Path(path).read_bytes()[:4] if Path(path).is_file() else b""


def protect(what, app, src, dst, password):
    conv = Path(app).resolve() / "converter"
    if what == "open" and head(src) != OLE:
        return "tệp này không có mật khẩu"
    with tempfile.TemporaryDirectory() as tmp:
        params = Path(tmp) / "params.xml"
        params.write_text('<?xml version="1.0" encoding="utf-8"?><TaskQueueDataConvert>'
                          f"<m_sFileFrom>{escape(str(Path(src).resolve()))}</m_sFileFrom><m_sFileTo>{escape(str(Path(dst).resolve()))}</m_sFileTo>"
                          f"<m_nFormatTo>{convert_smoke.FORMATS[Path(dst).suffix[1:].lower()]}</m_nFormatTo><m_sFontDir>{escape(str(conv))}</m_sFontDir>"
                          f"<{'m_sSavePassword' if what == 'lock' else 'm_sPassword'}>{escape(password)}</{'m_sSavePassword' if what == 'lock' else 'm_sPassword'}></TaskQueueDataConvert>", encoding="utf-8")
        r = subprocess.run([str(conv / "x2t.exe"), str(params)], cwd=conv, capture_output=True, timeout=120)
    return None if r.returncode == 0 and head(dst) == (OLE if what == "lock" else b"PK\3\4") else f"x2t trả mã {r.returncode}, đầu tệp {head(dst)!r}"


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 6 or sys.argv[1] not in ("lock", "open"):
        print(__doc__)
        sys.exit(2)
    why = protect(*sys.argv[1:])
    if why:
        print(why)
    sys.exit(1 if why else 0)
