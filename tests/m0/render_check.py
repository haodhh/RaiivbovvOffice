#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""So hình trang 1 do Windows vẽ với hình do PDFium vẽ từ cùng tệp PDF.

    python tests/m0/render_check.py <tệp.pdf> <hình trang 1 do Windows vẽ.png>

In một dòng JSON {status, reason, note}. Hai bộ vẽ không chung mã nguồn, nên hình giống nhau nghĩa là trang hiện
đúng ở máy người nhận chứ không chỉ mở được. Hình được thu nhỏ trước khi so vì cách khử răng cưa khác nhau.
"""
import json
import sys


def compare(pdf, png):
    import numpy
    import pypdfium2
    from PIL import Image
    seen = Image.open(png).convert("RGBA")
    white = Image.new("RGBA", seen.size, "white")
    seen = Image.alpha_composite(white, seen).convert("L")
    doc = pypdfium2.PdfDocument(str(pdf))
    try:
        page, pages = doc[0], len(doc)
        w, _ = page.get_size()
        drawn = page.render(scale=seen.width / w).to_pil().convert("L")
    finally:
        doc.close()
    if abs(drawn.height - seen.height) > 3:
        return "FAIL", f"cỡ trang khác nhau: Windows {seen.size}, PDFium {drawn.size}", None
    small = (seen.width // 6, seen.height // 6)
    a, b = (numpy.asarray(i.resize(small, Image.Resampling.BOX), dtype=float) for i in (seen, drawn))
    ink = [float((255 - x).mean() / 255 * 100) for x in (a, b)]
    if min(ink) < 0.3:
        return "FAIL", f"trang gần như trống: Windows {ink[0]:.2f}%, PDFium {ink[1]:.2f}% mực", None
    worst = float(numpy.abs(a - b).max() / 255 * 100)
    apart = float((numpy.abs(a - b) > 64).mean() * 100)
    if apart > 0.5:
        return "FAIL", f"hình khác nhau ở {apart:.2f}% diện tích trang", None
    return "PASS", None, f"{pages} trang, hình trang 1 khớp với PDFium (lệch quá 1/4 thang xám ở {apart:.2f}% diện tích, lớn nhất {worst:.0f}%)"


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(argv) != 2:
        print(__doc__)
        return 2
    try:
        status, why, note = compare(*argv)
    except ImportError as e:
        status, why, note = "BLOCKED", f"máy thiếu thư viện {e.name}: pip install -r tests/requirements.txt", None
    except Exception as e:
        status, why, note = "FAIL", f"không vẽ được: {type(e).__name__}: {e}", None
    print(json.dumps({"status": status, "reason": why, "note": note}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
