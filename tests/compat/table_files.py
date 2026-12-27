#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Bảng hàng tồn để thử sắp xếp, lọc, sửa khi đang lọc, loại trùng, kéo điền, nhóm dòng, bảo vệ.

    python tests/compat/table_files.py make <tệp.xlsx>              tạo sổ, in dữ liệu ra JSON
    python tests/compat/table_files.py check <tệp.xlsx> <đáp án.json>  đọc tệp đã lưu bằng openpyxl, in những chỗ khác

Mỗi dòng có mã riêng, và tên, nhóm, giá, màu nền đều suy ra được từ mã. Vì vậy dòng nào bị ghép nhầm sau khi sắp xếp thì lộ ngay.
"""
import datetime
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "m0"), str(HERE.parents[1] / "tools" / "brand")]
from papers.sheets import DAY, WHOLE, Book, F  # noqa: E402

GROUPS, STORES, ROWS = ["Gia vị", "Đồ uống", "Dụng cụ", "Đồ ăn", "Khác"], ["Kho A", "Kho B", "Quầy"], 60
HEAD = ["Mã", "Tên hàng", "Nhóm", "SL", "Đơn giá", "Thành tiền", "Ngày nhập", "Nơi để", "Ghi chú"]
RED, TINT = "FDE2E2", "FFF2CC"


def goods():
    """Danh sách hàng: [mã, tên, nhóm, số lượng, đơn giá, ngày, nơi để, có tô nền]. Có số lượng trùng nhau để thử thứ tự của các dòng bằng nhau."""
    r, out = random.Random(20261227), []
    for i in range(1, ROWS + 1):
        name = ["Muối", "Nước mắm", "Trà đá", "Cà phê", "Thìa", "Đũa", "Phở khô", "Bánh đa", "Đường", "Dầu ăn", "Áo mưa", "Ấm trà", "Ớt bột", "Ổ cắm", "Ngò"][i * 7 % 15]
        out.append([f"{r.choice([0, 1])}{i:03}", name, GROUPS[i * 3 % 5], r.randint(0, 12) * 5, r.randint(2, 90) * 500, datetime.date(2026, 1, 1) + datetime.timedelta(days=r.randint(0, 360)), STORES[i % 3], i % 7 == 0])
    return out


def book(rows):
    b = Book("Hàng tồn")
    s = b.sheet("Kho")
    s.row(1, HEAD, b=1, fill="0B5A4C", color="FFFFFF")
    for r, (code, name, group, count, price, day, store, tint) in enumerate(rows, 2):
        fill = {"fill": TINT} if tint else {}
        s.row(r, [code, name, group, count, price, F(f"D{r}*E{r}", count * price), day, store], each=[dict(fmt="@"), None, None, None, dict(fmt=WHOLE), dict(fmt=WHOLE), dict(fmt=DAY), None], **fill)
    last = ROWS + 1
    total, foot = sum(c * p for _, _, _, c, p, *_ in rows), last + 2
    s.row(foot, ["Cộng", None, F(f"COUNTA(A2:A{last})", ROWS), F(f"SUM(D2:D{last})", sum(x[3] for x in rows)), F(f"SUBTOTAL(109,D2:D{last})", sum(x[3] for x in rows)), F(f"SUM(F2:F{last})", total),
                 F(f'SUMIF(C2:C{last},"Đồ uống",F2:F{last})', sum(x[3] * x[4] for x in rows if x[2] == "Đồ uống"))], b=1)
    s.rule(f"D2:D{last}", '<cfRule type="cellIs"@ operator="lessThan"><formula>10</formula></cfRule>', "cellIs", dict(color="C00000", fill=RED))
    s.allow(f"C2:C{last}", "list", '"' + ",".join(GROUPS) + '"', title="Nhóm", text="Chọn một nhóm trong danh sách", error="Không có nhóm này")
    s.freeze = "A2"
    b.name("_xlnm.Print_Titles", "Kho!$1:$1", only="Kho")
    b.name("_xlnm.Print_Area", f"Kho!$A$1:$I${foot}", only="Kho")
    k = b.sheet("Khóa")
    k.row(1, ["Ô được sửa", "Ô bị khóa"], b=1)
    k.put("A2", 5, open=1)
    k.put("B2", F("A2*2", 10))
    k.protect = ""
    e = b.sheet("Kéo điền")
    e.row(1, ["Số", "Ngày", "Công thức", "Tháng", "Mã"], b=1)
    e.row(2, [1, datetime.date(2026, 1, 30), F("A2*10", 10), "Tháng 1", "HD001"], each=[None, dict(fmt=DAY)])
    e.row(3, [3, datetime.date(2026, 1, 31), F("A3*10", 30), "Tháng 2", "HD002"], each=[None, dict(fmt=DAY)])
    return b.bytes()


def check(path, answer):
    from openpyxl import load_workbook
    want = json.loads(Path(answer).read_text(encoding="utf-8"))
    values, texts, out = load_workbook(path, data_only=True), load_workbook(path), []
    s, f = values["Kho"], texts["Kho"]
    for r, row in enumerate(want["rows"], 2):
        code, count, tint = row
        have = [s.cell(r, c).value for c in range(1, 9)]
        full = want["goods"][code]
        right = [code, full["name"], full["group"], count, full["price"], None if count is None else count * full["price"], full["day"], full["store"]]
        have[6] = have[6].strftime("%Y-%m-%d") if hasattr(have[6], "strftime") else have[6]
        if count is None:
            have[5] = None if have[5] == 0 else have[5]
        if have != right:
            out.append(f"dòng {r}: có {have}, phải là {right}")
        if f.cell(r, 6).value != f"=D{r}*E{r}":
            out.append(f"dòng {r}: công thức {f.cell(r, 6).value}")
        color = f.cell(r, 1).fill.fgColor.rgb if f.cell(r, 1).fill.fill_type == "solid" else None
        if (color == f"FF{TINT}") != tint:
            out.append(f"dòng {r}, mã {code}: màu nền {color}, phải {'có' if tint else 'không có'}")
        if bool(f.row_dimensions[r].hidden) != (r in want["hidden"]):
            out.append(f"dòng {r}: {'đang ẩn' if f.row_dimensions[r].hidden else 'đang hiện'}, phải ngược lại")
        if (f.row_dimensions[r].outlineLevel or 0) != want["levels"].get(str(r), 0):
            out.append(f"dòng {r}: mức nhóm {f.row_dimensions[r].outlineLevel}, phải là {want['levels'].get(str(r), 0)}")
    foot = want["foot"]
    for c, v in want["totals"].items():
        if s[f"{c}{foot}"].value != v:
            out.append(f"{c}{foot}: có {s[f'{c}{foot}'].value}, phải là {v}")
    rules = {str(k.sqref) for k in f.conditional_formatting}
    lists = {str(v.sqref) for v in f.data_validations.dataValidation}
    for what, have, right in (("định dạng theo điều kiện", rules, {want["cf"]}), ("danh sách chọn", lists, {want["dv"]}), ("cố định dòng", f.freeze_panes, "A2"), ("vùng in", str(f.print_area).replace("'", ""), f"Kho!$A$1:$I${want['area']}"),
                              ("dòng lặp khi in", f.print_title_rows, "$1:$1"), ("khóa trang", texts["Khóa"].protection.sheet, True), ("ô mở khóa", texts["Khóa"]["A2"].protection.locked, False), ("ô khóa", texts["Khóa"]["B2"].protection.locked, True)):
        if have != right:
            out.append(f"{what}: {have}, phải là {right}")
    for ref, v in want["others"].items():
        sheet, cell = ref.split("!")
        got = values[sheet][cell].value
        got = got.strftime("%Y-%m-%d") if hasattr(got, "strftime") else got
        if got != v:
            out.append(f"{ref}: có {got!r}, phải là {v!r}")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1] == "make":
        rows = goods()
        Path(sys.argv[2]).write_bytes(book(rows))
        print(json.dumps([dict(code=c, name=n, group=g, count=q, price=p, day=d.isoformat(), store=s, tint=t) for c, n, g, q, p, d, s, t in rows], ensure_ascii=False))
    else:
        print(json.dumps(check(*sys.argv[2:4]), ensure_ascii=False))
