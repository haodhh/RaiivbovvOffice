#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Mẫu CSV và TSV dễ hỏng, cùng phép so.

    python tests/compat/csv_files.py make <thư mục>             tạo mẫu, in danh sách
    python tests/compat/csv_files.py check <tệp> <mẫu> <vòng>    so tệp đã sửa với mẫu, in những chỗ khác
    python tests/compat/csv_files.py copy <tệp> <mẫu> <chữ>      so bản UTF-8 lưu riêng: đủ mọi ô của mẫu, thêm chữ vừa gõ ở ô H1

Mỗi ô được so từng ký tự. Ngoài ra tệp phải giữ dấu ngăn cột, bảng mã, dấu đầu tệp (BOM), kiểu xuống dòng, và dòng cuối có hay không có xuống dòng.
"""
import codecs
import csv
import io
import json
import sys
import unicodedata
from pathlib import Path

HEAD = ["Mã hàng", "Tên hàng", "Số lượng", "Đơn giá", "Ngày", "Ghi chú"]
VI = [HEAD, ["0012", "Cà phê sữa", "1,5", "35.000", "05/01/2026", 'Có "đá", ít đường'], ["123456789012345678", "Trà đào", "14,50", "1.234.567,50", "31/12/2026", "Dòng một\nDòng hai"], ["1E10", "Mã giống số mũ", "0", "-5", "5/1/2026", "=1+1"],
      ["03/04", "Mã giống ngày", "007", "12%", "2026-01-05", "+84901234567"], ["2D3", "Mã giống số", "0,10", "1500000", "05/01/2026 14:30", "-"], ["893123456789", "Mã vạch 12 số", "1.000", "0", "08:05", "@tag"], ["00", "Hai số không", ",5", "1,", "1/2", "TRUE"],
      ["", "Ô trống ở đầu và cuối", "", "", "", ""], ["'0012", "Có dấu nháy", "1.23", "1.2345", "32/13/2026", "true"], ["12-05", "Lô 12-05", "(5)", "$5", "12/2026", "#N/A"], ["1234567890123456", "Thẻ 16 số", "1 000", "35.000 ₫", "5.1.2026", "  hai đầu có cách  "]]
EN = [["Code", "Name", "Qty", "Price", "Date", "Note"], ["0012", "Coffee", "1.50", "35,000.25", "2026-01-05", "a,b"], ["00123", "Tea", "14.5", "0.10", "2026-12-31", "=A1+B1"], ["1E5", "Water", "-3", "1,234,567.00", "2026-02-28", "=cmd|' /C calc'!A0"], ["7", "Cake", "100", "19.99", "2024-02-29", "3/4"]]
CS = [["Kód", "Název", "Množství", "Cena", "Datum"], ["0012", "Žluťoučký kůň", "1,5", "1234,50", "05.01.2026"], ["007", "Příliš", "0,25", "99,90", "31.12.2026"], ["12", "Šálek čaje", "3", "45", "1.2.2026"], ["123456789012345678", "Ďábelské tóny", "1 000,5", "12 %", "1.2.2026 8:05"]]
# Khoảng trắng hai đầu là một phần của ô. Máy tính tiền và phần mềm kế toán hay xuất như vậy
SPACES_VI = [["Mã", "Tên", "Số", "Ngày", "Cờ"], [" 0012 ", " Cà phê ", " 14,50 ", " 05/01/2026 ", " TRUE "], ["  7", "Trà ", "35.000 ", "5/1/2026  ", "FALSE "], [" 1E5", "\u00a0Bánh", " 12% ", " 08:05", " =1+1"], [" 123456789012345678 ", " ", "  -5  ", " 31/12/2026 14:30 ", " true "]]
SPACES_EN = [["Code", " Name", " Qty", " Price"], ["0012", " Tea", " 1.50", " 1,234.00"], ["7", " Water ", " 3", " 0.5"], ["8", " TRUE", " 1e5", " 2026-01-05"]]
CROWNS = [["kod", "nazev", "cena"], ["001", "Voda", "25 Kč"], ["002", "Chleb", "39,90 Kč"], ["010", "Pivo", "42 Kč"]]
DE = [["Größe", "Farbe", "Preis"], ["Übergröße", "weiß", "12,50"], ["klein", "grün", "7,90"]]


def apart(text):
    """Windows-1258 ghi dấu thanh thành một chữ riêng đứng sau nguyên âm."""
    out = ""
    for c in unicodedata.normalize("NFC", text):
        letter, tones = "", ""
        for m in unicodedata.normalize("NFD", c):
            if m in "\u0300\u0301\u0303\u0309\u0323":
                tones += m
            else:
                letter = unicodedata.normalize("NFC", letter + m)
        out += letter + tones
    return out


OLD_VI = [[apart(x) for x in row] for row in ([["Mã", "Tên hàng", "Ghi chú"], ["0012", "Cà phê sữa đá", "ít đường"], ["0013", "Trà đào", "nghiêng ngả"], ["0014", "Bánh cuốn", "1,5"]])]
U8, LE, BE = codecs.BOM_UTF8, codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE
# tên: (các dòng, dấu ngăn, bảng mã, dấu đầu tệp, xuống dòng, mô tả)
FILES = {
    "ban-hang.csv": (VI, ";", "utf-8", U8, "\r\n", "xuất từ Excel tiếng Việt: chấm phẩy, có BOM"),
    "ban-hang-lf.csv": (VI, ",", "utf-8", b"", "\n", "dấu phẩy ngăn cột, không BOM"),
    "export-en.csv": (EN, ",", "utf-8", b"", "\n", "phần mềm nước ngoài: 1,234.50 và ngày kiểu 2026-01-05"),
    "sklad.csv": (CS, ";", "cp1250", b"", "\r\n", "tiếng Séc, bảng mã Windows-1250"),
    "unicode.tsv": (VI, "\t", "utf-16-le", LE, "\r\n", "Unicode Text của Excel: tab, UTF-16"),
    "mot-cot.csv": ([["Mã"], ["0001"], ["0002"], ["10"]], ",", "utf-8", b"", "\n", "một cột toàn mã"),
    "khoang-trang.csv": (SPACES_VI, ";", "utf-8", U8, "\r\n", "ô có khoảng trắng hai đầu: ' 14,50 ', ' TRUE ', ' 05/01/2026 '"),
    "spaces-en.csv": (SPACES_EN, ",", "utf-8", b"", "\r\n", "phần mềm nước ngoài ghi thêm dấu cách sau dấu phẩy"),
    "sklad.tsv": (CS, "\t", "cp1250", b"", "\r\n", "tiếng Séc, tab, Windows-1250, không có dấu đầu tệp"),
    "koruny.csv": (CROWNS, ";", "cp1250", b"", "\r\n", "bảng giá Séc, cả tệp chỉ có một chữ có dấu: Kč"),
    "cesky-utf8.csv": (CS, ",", "utf-8", b"", "\n", "tiếng Séc, UTF-8 không BOM, phẩy ngăn cột nên số lẻ nằm trong nháy"),
    "iso-8859-2.csv": (CS, ";", "iso8859-2", b"", "\n", "tiếng Séc của phần mềm Linux, bảng mã ISO-8859-2"),
    "groesse.csv": (DE, ";", "cp1252", b"", "\r\n", "tiếng Đức, Windows-1252"),
    "tieng-viet-cu.csv": (OLD_VI, ";", "cp1258", b"", "\r\n", "tiếng Việt, bảng mã cũ Windows-1258"),
    "unicode-be.csv": (VI, ";", "utf-16-be", BE, "\r\n", "UTF-16, byte cao đứng trước"),
    "khong-xuong-dong-cuoi.csv": (CS, ";", "cp1250", b"", "\n", "dòng cuối không có xuống dòng"),
}
EDIT = 8                                                              # cột H, ngoài dữ liệu


def write(name):
    rows, delimiter, encoding, mark, newline, _ = FILES[name]
    f = io.StringIO()
    csv.writer(f, delimiter=delimiter, lineterminator=newline).writerows(rows)
    text = f.getvalue()
    return mark + (text.removesuffix(newline) if name.startswith("khong-xuong-dong") else text).encode(encoding)


def make(folder):
    for name in FILES:
        (Path(folder) / name).write_bytes(write(name))
    return [{"name": n, "about": x[-1], "edit": "H1"} for n, x in FILES.items()]


def ends(text):
    """Các kiểu xuống dòng giữa hai dòng của bảng (không tính xuống dòng trong ô), và dòng cuối có xuống dòng không."""
    kinds, quoted = set(), False
    for i, c in enumerate(text):
        if c == '"':
            quoted = not quoted
        elif c == "\n" and not quoted:
            kinds.add("\r\n" if i and text[i - 1] == "\r" else "\n")
        elif c == "\r" and not quoted and text[i + 1:i + 2] != "\n":
            kinds.add("\r")
    return sorted(kinds), text.endswith(("\n", "\r"))


def compare(text, rows, delimiter, said):
    out, got = [], list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))
    if got and max(map(len, got)) < 2:
        return [f"dấu ngăn cột không còn là {delimiter!r}: {text.splitlines()[0][:80]!r}"]
    want = [r + [""] * (EDIT - len(r)) for r in rows]
    want[0][EDIT - 1] = said
    got = [r + [""] * (EDIT - len(r)) for r in got if r]
    if len(got) != len(want):
        out.append(f"{len(got)} dòng, tệp gốc có {len(want)}")
    for i, (a, b) in enumerate(zip(want, got), 1):
        for j, (x, y) in enumerate(zip(a, b)):
            if x != y.replace("\r\n", "\n"):
                out.append(f"{chr(65 + j)}{i}: {x!r} thành {y!r}")
    return out


def check(path, name, turn):
    rows, delimiter, encoding, mark, _, _ = FILES[name]
    data, out = Path(path).read_bytes(), []
    found = next((m for m in (U8, LE, BE) if data.startswith(m)), b"")
    if found != mark:
        out.append(f"dấu đầu tệp: {found.hex() or 'không có'}, tệp gốc thì {mark.hex() or 'không có'}")
    try:
        text = data[len(found):].decode(encoding)
    except UnicodeError as e:
        return out + [f"không đọc được bằng {encoding}: {e}"]
    old = write(name)[len(mark):].decode(encoding)
    if ends(text) != ends(old):
        out.append(f"xuống dòng: {ends(text)}, tệp gốc {ends(old)}")
    return out + compare(text, rows, delimiter, f"lan {turn}")


def copy(path, name, said):
    rows, delimiter, *_ = FILES[name]
    data = Path(path).read_bytes()
    try:
        return compare(data.removeprefix(U8).decode("utf-8"), rows, delimiter, said)
    except UnicodeError as e:
        return [f"bản lưu riêng không phải UTF-8: {e}"]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) > 2 and sys.argv[1] == "make":
        print(json.dumps(make(sys.argv[2]), ensure_ascii=False))
    elif len(sys.argv) == 5 and sys.argv[1] in ("check", "copy"):
        print(json.dumps({"check": check, "copy": copy}[sys.argv[1]](*sys.argv[2:]), ensure_ascii=False))
    else:
        sys.exit(__doc__)
