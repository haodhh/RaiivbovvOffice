#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Dữ liệu để thử các mẫu tài liệu trên ứng dụng thật.

    python tests/m0/template_files.py list                      danh sách mẫu phải có ở trang chủ, theo đúng thứ tự
    python tests/m0/template_files.py sheets <thư mục>           mọi bảng tính mẫu với số ghi sẵn đều sai, kèm đáp án: ứng dụng phải tự tính ra đúng
    python tests/m0/template_files.py money <thư mục>            một sổ đọc nhiều số tiền thành chữ
    python tests/m0/template_files.py read <tệp>                 loại và chữ của một tệp đã lưu
    python tests/m0/template_files.py scenarios <thư mục>        mọi bảng tính mẫu, kèm chuỗi bước sửa và đáp án sau từng bước (template_scenarios.py)
    python tests/m0/template_files.py saved <tệp> <mẫu>          so tệp đã lưu sau kịch bản với đáp án của bước cuối, đọc bằng openpyxl
    python tests/m0/template_files.py months <thư mục cài> <thư mục>   bảng chấm công các tháng dài ngắn, qua bộ chuyển ra PDF, đọc lại từ PDF
"""
import json
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "brand"), str(ROOT / "brand" / "templates"), str(ROOT / "tests" / "compat"), str(ROOT / "tests" / "m0")]
import templates  # noqa: E402

AMOUNTS = [0, 1, 4, 5, 10, 11, 14, 15, 20, 21, 24, 25, 40, 44, 55, 91, 99, 100, 101, 104, 105, 110, 111, 115, 121, 150, 204, 1000, 1001, 1010, 1015, 1021, 1100, 1105, 10000, 15000, 21000, 24000, 100000, 101000, 105000, 110000, 999999,
           1000000, 1000001, 1001000, 1010000, 1234567, 2500000, 10000000, 12500000, 21000000, 100000000, 105000000, 1000000000, 1000000005, 1005000000, 1250000000, 21021021021, 999999999999, 1000000000000, 3250000000000, 15000000000001, -15000, -1]


def sheets(folder):
    import vi_sheets
    vi_sheets.STALE, out = True, []
    for key, _, name, make in vi_sheets.SHEETS:
        b = make()
        (Path(folder) / f"{key}.xlsx").write_bytes(b.bytes())
        # Mọi ô có gì đó, cả ô nhập lẫn ô tính. Ngày ghi theo số ngày, chuỗi rỗng là ô tính phải để trống
        out.append({"id": key, "name": name, "cells": b.keep["cells"], "formulas": sum(map(len, b.keep["formulas"].values()))})
    return out


def scenarios(folder):
    import template_scenarios
    import vi_sheets
    make, out = {key: (name, make) for key, _, name, make in vi_sheets.SHEETS}, []
    cases = template_scenarios.cases()
    if {c.key for c in cases} != set(make):
        raise SystemExit(f"mẫu chưa có kịch bản, hoặc kịch bản của mẫu không còn: {sorted({c.key for c in cases} ^ set(make))}")
    for c in cases:
        name, build = make[c.key]
        (Path(folder) / f"{c.key}.xlsx").write_bytes(build().bytes())
        out.append({"id": c.key, "name": name, "about": c.about, "free": c.free, "steps": c.steps})
    return out


def saved(path, key):
    """Giá trị ghi sẵn trong tệp là thứ mà trình xem, điện thoại và chương trình khác đọc."""
    from openpyxl import load_workbook

    import template_scenarios
    from near import near, number
    case, wb, out = next(c for c in template_scenarios.cases() if c.key == key), load_workbook(path, data_only=True), []
    for sheet, cells in case.steps[-1]["want"].items():
        for ref, want in cells.items():
            got = wb[sheet][ref].value
            if not (near(want, got) if number(want) else (got if got is not None else "") == want):
                out.append(f"{sheet}!{ref}: có {got!r}, phải là {want!r}")
    return out


def months(app, folder):
    """Cùng cách thử với bản review ngày 27/12/2026: ghi dấu bằng openpyxl, để bộ chuyển tự tính rồi in ra PDF, đọc ba cột tổng từ PDF."""
    import io

    import convert_smoke
    import template_scenarios
    import vi_sheets
    from openpyxl import load_workbook
    vi_sheets.STALE, out = True, []
    data, folder = vi_sheets.cham_cong().bytes(), Path(folder).resolve()
    for n, (month, year, marks, *want) in enumerate(template_scenarios.MONTHS, 1):
        wb = load_workbook(io.BytesIO(data))
        s = wb.worksheets[0]
        s["C2"], s["G2"] = month, year
        for day in range(1, 32):
            s.cell(6, 2 + day).value = marks.get(day)
            s.cell(7, 2 + day).value = None
        source, made = folder / f"cham-cong-{n}-{year}-{month:02}.xlsx", folder / f"cham-cong-{n}-{year}-{month:02}.pdf"
        wb.save(source)
        code, _, said = convert_smoke.convert(Path(app).resolve(), source, made, folder)
        got = None if code else totals(made)
        out.append({"case": f"tháng {month}/{year}, chấm " + ", ".join(f"{m} ngày {d}" for d, m in marks.items()), "want": want, "got": got, "said": said[:200] if code else ""})
    return out


def totals(pdf):
    """Ba số ở cuối dòng của người đầu tiên, theo vị trí trên trang in."""
    import pypdfium2
    page = pypdfium2.PdfDocument(str(pdf))[0]
    text, boxes = page.get_textpage(), []
    for i in range(text.count_chars()):
        c = text.get_text_range(i, 1)
        if c.strip():
            left, bottom, right, top = text.get_charbox(i)
            boxes.append((c, left, right, (top + bottom) / 2))
    line = "".join(c for c, *_ in boxes)
    at = line.find("NguyễnVănAn")
    if at < 0:
        return None
    middle = boxes[at + 3][3]
    row = sorted((b for b in boxes if abs(b[3] - middle) < 4), key=lambda b: b[1])
    parts, last = [], None
    for c, left, right, _ in row:
        if last is None or left - last > 2:
            parts.append("")
        parts[-1] += c
        last = right
    try:
        return [float(x.replace(",", ".")) for x in parts[-3:]]
    except ValueError:
        return parts[-6:]


def money(folder):
    """Mỗi số một trang ẩn riêng, đúng cách các mẫu đang làm."""
    import office
    from corpus.sheets import Book, F
    b, want = Book("Đọc số tiền", stale=True), {}
    s = b.sheet("Số tiền")
    s.widths = {1: 22, 2: 90}
    for i, n in enumerate(AMOUNTS, 1):
        s.put(f"A{i}", n)
        line, shown = office.say_money(b, f"'Số tiền'!A{i}", n, name=f"S{i}")
        s.put(f"B{i}", F(line, shown))
        want |= {f"A{i}": n, f"B{i}": office.words(n)}
    (Path(folder) / "doc-so.xlsx").write_bytes(b.bytes())
    return {"amounts": AMOUNTS, "cells": {"Số tiền": want}}


def read(path):
    with zipfile.ZipFile(path) as z:
        types = z.read("[Content_Types].xml").decode("utf-8")
        texts = []
        for n in sorted(z.namelist()):
            if n in ("word/document.xml", "xl/sharedStrings.xml") or n.startswith("ppt/slides/slide"):
                texts += [t.text or "" for t in ET.fromstring(z.read(n)).iter() if t.tag.endswith("}t")]
    return {"template": "template.main" in types, "text": " ".join(texts)}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    what = sys.argv[1]
    print(json.dumps(json.loads(templates.build()["manifest.json"])["templates"] if what == "list" else {"sheets": sheets, "money": money, "read": read, "scenarios": scenarios, "saved": saved, "months": months}[what](*sys.argv[2:]), ensure_ascii=False))
