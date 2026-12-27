#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Dữ liệu để thử các mẫu tài liệu trên ứng dụng thật.

    python tests/m0/template_files.py list                      danh sách mẫu phải có ở trang chủ, theo đúng thứ tự
    python tests/m0/template_files.py sheets <thư mục>           mọi bảng tính mẫu với số ghi sẵn đều sai, kèm đáp án: ứng dụng phải tự tính ra đúng
    python tests/m0/template_files.py money <thư mục>            một sổ đọc nhiều số tiền thành chữ
    python tests/m0/template_files.py read <tệp>                 loại và chữ của một tệp đã lưu
"""
import json
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "brand"), str(ROOT / "brand" / "templates"), str(ROOT / "tests" / "compat")]
import templates  # noqa: E402

AMOUNTS = [0, 1, 4, 5, 10, 11, 14, 15, 20, 21, 24, 25, 40, 44, 55, 91, 99, 100, 101, 104, 105, 110, 111, 115, 121, 150, 204, 1000, 1001, 1010, 1015, 1021, 1100, 1105, 10000, 15000, 21000, 24000, 100000, 101000, 105000, 110000, 999999,
           1000000, 1000001, 1001000, 1010000, 1234567, 2500000, 10000000, 12500000, 21000000, 100000000, 105000000, 1000000000, 1000000005, 1005000000, 1250000000, 21021021021, 999999999999, 1000000000000, 3250000000000, 15000000000001, -15000, -1]


def answers(keep):
    return {s: {r: v for r, v in cells.items() if v is not None and v != ""} for s, cells in keep["cells"].items()}


def sheets(folder):
    import vi_sheets
    vi_sheets.STALE, out = True, []
    for key, _, name, make in vi_sheets.SHEETS:
        b = make()
        (Path(folder) / f"{key}.xlsx").write_bytes(b.bytes())
        out.append({"id": key, "name": name, "cells": {s: {r: (v.isoformat() if hasattr(v, "isoformat") else v) for r, v in c.items() if r in b.keep["formulas"].get(s, {})} for s, c in b.keep["cells"].items()}})
    return out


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
        want[f"B{i}"] = office.words(n)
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
    print(json.dumps(json.loads(templates.build()["manifest.json"])["templates"] if what == "list" else {"sheets": sheets, "money": money, "read": read}[what](sys.argv[2]), ensure_ascii=False))
