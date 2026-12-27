#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Sổ ngẫu nhiên để thử bộ máy tính lại: mỗi công thức là tổng của vài vùng, đủ kiểu dấu $ và đủ hướng kéo, tham chiếu qua lại giữa hai trang.

    python tests/compat/recalc_random.py make <tệp.xlsx> <hạt giống>    tạo sổ, in dữ liệu và cấu trúc của từng công thức ra JSON
    python tests/compat/recalc_random.py check <tệp.xlsx> <đáp án.json>  so giá trị trong tệp đã lưu với đáp án

Công thức chỉ dùng SUM nên trình thử tính lại được bằng phép cộng, không cần tin chương trình bảng tính nào.
"""
import json
import random
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "m0"))
from near import near, number  # noqa: E402

ROWS, DATA, COLS = 24, 5, 26
SHEETS = ("Một", "Hai")
OOXML = "http://schemas.openxmlformats.org/"


def col(n):
    out = ""
    while n:
        n, r = divmod(n - 1, 26)
        out = chr(65 + r) + out
    return out


def moved(end, down, right):
    row, column, fixed_row, fixed_column = end
    return row if fixed_row else row + down, column if fixed_column else column + right, fixed_row, fixed_column


def text(end):
    return f"{'$' if end[3] else ''}{col(end[1])}{'$' if end[2] else ''}{end[0]}"


class Maker:
    def __init__(self, seed):
        self.r = random.Random(seed)
        self.data = {f"Một!{col(c)}{r}": self.r.randint(-50, 99) for r in range(1, ROWS + 1) for c in range(1, DATA + 1)}
        self.cells, self.sheets = {}, {s: {} for s in SHEETS}
        c = DATA + 2
        while c <= COLS:
            wide, top = min(self.r.choice([1, 1, 1, 2, 3]), COLS - c + 1), 1
            while top < ROWS - 2:
                tall = min(self.r.choice([2, 5, 9, 14, 23]), ROWS - top + 1)
                self.block("Một", top, c, tall, wide, c)
                top += tall + self.r.choice([0, 0, 1])
            c += wide
        for c in range(1, 13):
            self.block("Hai", 1, c, ROWS - self.r.randint(0, 6), 1, COLS + 1, "Một")

    def reference(self, limit, rows, cols):
        """Hai đầu của một vùng ở ô góc. Kéo tới ô nào trong khối thì vùng cũng còn trong bảng và chỉ trỏ về các cột bên trái cột limit."""
        for _ in range(300):
            c1, c2 = self.r.randint(1, limit - 1), self.r.randint(1, limit - 1)
            r1, r2 = self.r.randint(1, ROWS), self.r.randint(1, ROWS)
            c2, r2 = c1 if self.r.random() < .6 else c2, r1 if self.r.random() < .35 else r2
            ends = [(r1, c1, self.r.random() < .45, self.r.random() < .4), (r2, c2, self.r.random() < .45, self.r.random() < .4)]
            if self.r.random() < .15:
                ends[1] = ends[0]
            corners = [moved(e, down, right) for e in ends for down in (0, rows - 1) for right in (0, cols - 1)]
            if all(1 <= x[0] <= ROWS and 1 <= x[1] < limit for x in corners):
                return ends
        return [(1, 1, True, True)] * 2

    def block(self, sheet, top, left, rows, cols, limit, other=None):
        """Một khối công thức kéo từ ô góc trên trái. Có khối được ghi thành công thức chung (shared) như Excel vẫn ghi."""
        terms = [(self.r.choice([1, 1, 2, -1]), other or sheet, *self.reference(limit, rows, cols)) for _ in range(self.r.choice([1, 1, 2]))]
        shared = self.r.random() < .4
        for i in range(rows):
            for j in range(cols):
                parts, sums = [], []
                for times, where, a, b in terms:
                    x, y = moved(a, i, j), moved(b, i, j)
                    span = text(x) if a == b else f"{text(x)}:{text(y)}"
                    parts.append(f"{'' if times == 1 else f'{times}*'}SUM({'' if where == sheet else where + '!'}{span})")
                    sums.append([times, where, min(x[0], y[0]), min(x[1], y[1]), max(x[0], y[0]), max(x[1], y[1])])
                formula = "+".join(parts).replace("+-", "-")
                self.cells[f"{sheet}!{col(left + j)}{top + i}"] = {"f": sums, "t": formula}
                self.sheets[sheet][top + i, left + j] = formula, (f"{col(left)}{top}:{col(left + cols - 1)}{top + rows - 1}" if shared else ""), i == j == 0

    def xml(self, sheet, groups):
        rows = {}
        for (r, c), (formula, area, first) in self.sheets[sheet].items():
            if area:
                key = groups.setdefault((sheet, area), len(groups))
                f = f'<f t="shared" ref="{area}" si="{key}">{formula}</f>' if first else f'<f t="shared" si="{key}"/>'
            else:
                f = f"<f>{formula}</f>"
            rows.setdefault(r, {})[c] = f'<c r="{col(c)}{r}">{f}</c>'
        for key, v in self.data.items() if sheet == "Một" else ():
            ref = key.split("!")[1]
            rows.setdefault(int(ref[1:]), {})[ord(ref[0]) - 64] = f'<c r="{ref}"><v>{v}</v></c>'
        lines = "".join(f'<row r="{r}">{"".join(x for _, x in sorted(cells.items()))}</row>' for r, cells in sorted(rows.items()))
        return f'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="{OOXML}spreadsheetml/2006/main"><sheetData>{lines}</sheetData></worksheet>'

    def write(self, path):
        groups, rel, main = {}, f"{OOXML}officeDocument/2006/relationships", "application/vnd.openxmlformats-officedocument.spreadsheetml."
        parts = "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="{main}worksheet+xml"/>' for i in (1, 2))
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", f'<Types xmlns="{OOXML}package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                       f'<Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="{main}sheet.main+xml"/>{parts}</Types>')
            z.writestr("_rels/.rels", f'<Relationships xmlns="{OOXML}package/2006/relationships"><Relationship Id="r1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
            sheets = "".join(f'<sheet name="{s}" sheetId="{i}" r:id="r{i}"/>' for i, s in enumerate(SHEETS, 1))
            z.writestr("xl/workbook.xml", f'<workbook xmlns="{OOXML}spreadsheetml/2006/main" xmlns:r="{rel}"><sheets>{sheets}</sheets></workbook>')
            z.writestr("xl/_rels/workbook.xml.rels", f'<Relationships xmlns="{OOXML}package/2006/relationships">' + "".join(f'<Relationship Id="r{i}" Type="{rel}/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in (1, 2)) + "</Relationships>")
            for i, s in enumerate(SHEETS, 1):
                z.writestr(f"xl/worksheets/sheet{i}.xml", self.xml(s, groups))


def check(path, answer):
    from openpyxl import load_workbook
    wb, out = load_workbook(path, data_only=True), []
    for sheet, cells in json.loads(Path(answer).read_text(encoding="utf-8")).items():
        for ref, want in cells.items():
            got = wb[sheet][ref].value
            if not (near(want, got) if number(want) else got == want):
                out.append(f"{sheet}!{ref}: có {got!r}, phải là {want!r}")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1] == "make":
        book = Maker(int(sys.argv[3]))
        book.write(sys.argv[2])
        print(json.dumps({"data": book.data, "cells": book.cells}, ensure_ascii=False))
    else:
        print(json.dumps(check(*sys.argv[2:4]), ensure_ascii=False))
