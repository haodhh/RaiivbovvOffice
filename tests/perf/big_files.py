#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Mười hai tệp để đo tốc độ: mỗi loại một tệp nhỏ, một tệp thường, một tệp lớn. Dữ liệu bịa, giống nhau từng byte ở mọi máy.

    python tests/perf/big_files.py <thư mục>

Tệp lớn: DOCX 8.000 đoạn, XLSX 100.000 hàng có công thức, PPTX 100 trang có ảnh và biểu đồ, PDF 500 trang.
"""
import datetime
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "compat"), str(Path(__file__).resolve().parents[2] / "tools" / "brand")]
from papers.ooxml import logo, photo  # noqa: E402
from corpus.pdfs import Pdf, heading  # noqa: E402
from papers.sheets import DAY, WHOLE, Book, F  # noqa: E402
from papers.slides import Deck  # noqa: E402
from papers.word import Doc  # noqa: E402

TEXT = ("Hai bên cam kết thực hiện đúng các điều khoản đã thỏa thuận; mọi thay đổi phải được lập thành văn bản và có chữ ký của người đại diện hợp pháp.",
        "Bên mua thanh toán trong vòng 15 ngày kể từ ngày nhận đủ hàng và hóa đơn hợp lệ.", "Số liệu do phòng Kế toán tổng hợp từ sổ chi tiết, đối chiếu với thủ quỹ vào cuối mỗi tuần.",
        "Hàng hóa được giao tại kho của bên mua, chi phí vận chuyển do bên bán chịu.", "Trường hợp chậm giao quá 07 ngày, bên bán chịu phạt 0,05% giá trị phần chậm giao cho mỗi ngày.")


def docx(paragraphs):
    d = Doc(f"Tài liệu {paragraphs} đoạn")
    d.headings()
    for i in range(paragraphs):
        if i % 40 == 0:
            d.h(1, f"Phần {i // 40 + 1}. Nội dung công việc")
        else:
            d.p(f"{i}. {TEXT[i % len(TEXT)]}", align="both")
        if i % 400 == 200:
            d.table([["STT", "Nội dung", "Số tiền"]] + [[str(r), f"Khoản mục {r}", f"{r * 125}.000"] for r in range(1, 9)], [15, 90, 50])
    return d.bytes()


def xlsx(rows):
    b = Book(f"Bảng {rows} hàng")
    s = b.sheet("Dữ liệu")
    s.big = True
    s.row(1, ["Mã", "Ngày", "Tên hàng", "Số lượng", "Đơn giá", "Thành tiền"], b=1)
    for i in range(1, rows + 1):
        q, p = i * 7 % 23 + 1, 1000 + i * 37 % 9000
        s.row(i + 1, [f"{i:08}", datetime.date(2026, 1, 1) + datetime.timedelta(i % 365), f"Hàng hóa số {i % 500}", q, p, F(f"D{i + 1}*E{i + 1}", q * p)], each=[dict(fmt="@"), dict(fmt=DAY), None, None, dict(fmt=WHOLE), dict(fmt=WHOLE)])
    s.big = False
    t = b.sheet("Tổng hợp")
    t.row(1, ["Tổng", F(f"SUM('Dữ liệu'!F2:F{rows + 1})", sum((i * 7 % 23 + 1) * (1000 + i * 37 % 9000) for i in range(1, rows + 1)))])
    s.widths.update({1: 12, 2: 12, 3: 22, 6: 16})
    return b.bytes()


def pptx(slides):
    d = Deck(f"Bài trình chiếu {slides} trang")
    for i in range(1, slides + 1):
        s = d.slide(title=f"Trang {i}. Kết quả công việc", body=[TEXT[(i + k) % len(TEXT)] for k in range(3)])
        if i % 5 == 0:
            s.picture(photo(i % 40), "png", 270, 110, 45, 60, "Ảnh minh họa")
        if i % 10 == 3:
            s.picture(logo(), "png", 270, 20, 40, 20, "Biểu trưng")
    return d.bytes()


def pdf(pages):
    d = Pdf(f"Tài liệu {pages} trang")
    for i in range(1, pages + 1):
        p = d.page()
        heading(p, f"PHẦN {i}")
        for k in range(28):
            p.text(60, 120 + 24 * k, f"{k + 1}. {TEXT[(i + k) % len(TEXT)][:88]}")
    return d.bytes()


FILES = {"docx": (docx, (30, 600, 8000)), "xlsx": (xlsx, (40, 5000, 100000)), "pptx": (pptx, (5, 30, 100)), "pdf": (pdf, (2, 60, 500))}

if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for kind, (make, sizes) in FILES.items():
        for name, size in zip(("nho", "vua", "lon"), sizes):
            path = out / f"{name}-{size}.{kind}"
            path.write_bytes(make(size))
            print(f"{path.name}: {path.stat().st_size / 1e6:.1f} MB")
