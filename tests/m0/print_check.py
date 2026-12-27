#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Bản in ra PDF có đủ trang và không trống không.

    python tests/m0/print_check.py <bản in.pdf> [số trang ít nhất]

In một dòng JSON {status, reason, note}. Máy in ghi trang thành nét vẽ nên không đọc được chữ, chỉ đo mực trên giấy.
"""
import json
import sys


def check(pdf, least=1):
    import numpy
    import pypdfium2
    doc = pypdfium2.PdfDocument(str(pdf))
    try:
        ink = [float((255 - numpy.asarray(p.render(scale=0.5).to_pil().convert("L"), dtype=float)).mean() / 255 * 100) for p in doc]
    finally:
        doc.close()
    if len(ink) < least:
        return "FAIL", f"chỉ có {len(ink)} trang, cần ít nhất {least}", None
    if ink[0] < 0.2:
        return "FAIL", f"trang 1 gần như trống, {ink[0]:.2f}% mực", None
    return "PASS", None, f"{len(ink)} trang, mực trang 1 {ink[0]:.1f}%"


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(argv) not in (1, 2):
        print(__doc__)
        return 2
    try:
        status, why, note = check(argv[0], int(argv[1]) if argv[1:] else 1)
    except ImportError as e:
        status, why, note = "BLOCKED", f"máy thiếu thư viện {e.name}: pip install -r tests/requirements.txt", None
    except Exception as e:
        status, why, note = "FAIL", f"không đọc được bản in: {type(e).__name__}: {e}", None
    print(json.dumps({"status": status, "reason": why, "note": note}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
