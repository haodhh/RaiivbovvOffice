#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Mẫu CSV và TSV dễ hỏng, cùng phép so.

    python tests/compat/csv_files.py make <thư mục>             tạo mẫu, in danh sách
    python tests/compat/csv_files.py check <tệp> <mẫu> <vòng>    so tệp đã sửa với mẫu, in những chỗ khác

Mỗi ô được so từng ký tự. Ngoài ra tệp phải giữ dấu ngăn cột, bảng mã và dấu đầu tệp (BOM).
"""
import csv
import io
import json
import sys
from pathlib import Path

HEAD = ["Mã hàng", "Tên hàng", "Số lượng", "Đơn giá", "Ngày", "Ghi chú"]
VI = [HEAD, ["0012", "Cà phê sữa", "1,5", "35.000", "05/01/2026", 'Có "đá", ít đường'], ["123456789012345678", "Trà đào", "14,50", "1.234.567,50", "31/12/2026", "Dòng một\nDòng hai"], ["1E10", "Mã giống số mũ", "0", "-5", "5/1/2026", "=1+1"],
      ["03/04", "Mã giống ngày", "007", "12%", "2026-01-05", "+84901234567"], ["2D3", "Mã giống số", "0,10", "1500000", "05/01/2026 14:30", "-"], ["893123456789", "Mã vạch 12 số", "1.000", "0", "08:05", "@tag"], ["00", "Hai số không", ",5", "1,", "1/2", "TRUE"],
      ["", "Ô trống ở đầu và cuối", "", "", "", ""], ["'0012", "Có dấu nháy", "1.23", "1.2345", "32/13/2026", "true"], ["12-05", "Lô 12-05", "(5)", "$5", "12/2026", "#N/A"], ["1234567890123456", "Thẻ 16 số", "1 000", "35.000 ₫", "5.1.2026", "  hai đầu có cách  "]]
EN = [["Code", "Name", "Qty", "Price", "Date", "Note"], ["0012", "Coffee", "1.50", "35,000.25", "2026-01-05", "a,b"], ["00123", "Tea", "14.5", "0.10", "2026-12-31", "=A1+B1"], ["1E5", "Water", "-3", "1,234,567.00", "2026-02-28", "=cmd|' /C calc'!A0"], ["7", "Cake", "100", "19.99", "2024-02-29", "3/4"]]
CS = [["Kód", "Název", "Množství", "Cena", "Datum"], ["0012", "Žluťoučký kůň", "1,5", "1234,50", "05.01.2026"], ["007", "Příliš", "0,25", "99,90", "31.12.2026"], ["12", "Šálek čaje", "3", "45", "1.2.2026"]]
FILES = {
    "ban-hang.csv": (VI, ";", "utf-8-sig", "\r\n", "xuất từ Excel tiếng Việt: chấm phẩy, có BOM"),
    "ban-hang-lf.csv": (VI, ",", "utf-8", "\n", "dấu phẩy ngăn cột, không BOM"),
    "export-en.csv": (EN, ",", "utf-8", "\n", "phần mềm nước ngoài: 1,234.50 và ngày kiểu 2026-01-05"),
    "sklad.csv": (CS, ";", "cp1250", "\r\n", "tiếng Séc, bảng mã Windows-1250"),
    "unicode.tsv": (VI, "\t", "utf-16", "\r\n", "Unicode Text của Excel: tab, UTF-16"),
    "mot-cot.csv": ([["Mã"], ["0001"], ["0002"], ["10"]], ",", "utf-8", "\n", "một cột toàn mã"),
}
EDIT = 8                                                              # cột H, ngoài dữ liệu


def write(rows, delimiter, encoding, newline):
    f = io.StringIO()
    csv.writer(f, delimiter=delimiter, lineterminator=newline).writerows(rows)
    return f.getvalue().encode(encoding)


def make(folder):
    for name, (rows, *how, _) in FILES.items():
        (Path(folder) / name).write_bytes(write(rows, *how))
    return [{"name": n, "about": a, "edit": "H1"} for n, (*_, a) in FILES.items()]


def check(path, name, turn):
    rows, delimiter, encoding, _, _ = FILES[name]
    data, out = Path(path).read_bytes(), []
    marks = {"utf-8-sig": b"\xef\xbb\xbf", "utf-16": b"\xff\xfe"}
    for code, mark in marks.items():
        if data.startswith(mark) != (code == encoding):
            out.append(f"dấu đầu tệp: {'có' if data.startswith(mark) else 'không có'} {code}, tệp gốc thì {'có' if code == encoding else 'không'}")
    try:
        text = data.decode(encoding)
    except UnicodeError as e:
        return out + [f"không đọc được bằng {encoding}: {e}"]
    got = list(csv.reader(io.StringIO(text.lstrip("\ufeff"), newline=""), delimiter=delimiter))
    if got and max(map(len, got)) < 2:
        return out + [f"dấu ngăn cột không còn là {delimiter!r}: {text.splitlines()[0][:80]!r}"]
    want = [r + [""] * (EDIT - len(r)) for r in rows]
    want[0][EDIT - 1] = f"lan {turn}"
    got = [r + [""] * (EDIT - len(r)) for r in got if r]
    if len(got) != len(want):
        out.append(f"{len(got)} dòng, tệp gốc có {len(want)}")
    for i, (a, b) in enumerate(zip(want, got), 1):
        for j, (x, y) in enumerate(zip(a, b)):
            if x != y.replace("\r\n", "\n"):
                out.append(f"{chr(65 + j)}{i}: {x!r} thành {y!r}")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) > 2 and sys.argv[1] == "make":
        print(json.dumps(make(sys.argv[2]), ensure_ascii=False))
    elif len(sys.argv) == 5 and sys.argv[1] == "check":
        print(json.dumps(check(*sys.argv[2:]), ensure_ascii=False))
    else:
        sys.exit(__doc__)
