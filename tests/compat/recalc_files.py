#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Bảng tính để thử tính lại: người dùng sửa một ô thì mọi ô phụ thuộc phải ra số đúng, trên màn hình lẫn trong tệp.

    python tests/compat/recalc_files.py make <thư mục>          tạo mẫu, in các bước sửa và đáp án sau từng bước
    python tests/compat/recalc_files.py check <tệp> <mẫu> <bước>  đọc tệp đã lưu bằng openpyxl, in những ô khác đáp án sau bước đó (0: chưa sửa)

Đáp án sau mỗi bước do hàm answer() bên dưới tính từ dữ liệu, không lấy từ chương trình bảng tính nào.
"""
import datetime
import json
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "m0")]
from corpus.ooxml import HEAD  # noqa: E402
from corpus.sheets import DAY, WHOLE, Book, E, F, plain, serial  # noqa: E402

D = datetime.date
NA = E("#N/A")


def money(x):
    return int(Decimal(repr(x)).quantize(Decimal(1), ROUND_HALF_UP))


# ---------- bang-ke.xlsx, đúng tệp và đúng số nêu trong tiêu chí nghiệm thu ----------
GOODS = [("Cà phê sữa đá", 35000), ("Phở bò", 65000), ("Bánh cuốn", 40000), ("Nước ép ổi", 45000), ("Trà đào", 38000)]


def list_answer(data):
    line = [money(q * p * 1.08) for q, (_, p) in zip(data["sl"], GOODS)]
    return {"Bảng kê": {**{f"F{i + 3}": v for i, v in enumerate(line)}, "C8": sum(data["sl"]), "F8": sum(line), "C9": GOODS[line.index(max(line))][0]}}


# ---------- sổ nhiều trang ----------
PRICES = [("0012", "Cà phê sữa", 35000, "Đồ uống"), ("0013", "Trà đào", 42000, "Đồ uống"), ("0107", "Bánh mì", 20000, "Đồ ăn"), ("0108", "Phở bò", 65000, "Đồ ăn"),
          ("0201", "Khăn giấy", 15000, "Khác"), ("0202", "Nước suối", 10000, "Đồ uống")]
SALES = [(D(2026, 1, 5), "0012", 12), (D(2026, 1, 9), "0013", 8), (D(2026, 1, 20), "0107", 25), (D(2026, 2, 2), "0108", 5), (D(2026, 2, 11), "0012", 7), (D(2026, 2, 14), "0202", 40),
         (D(2026, 2, 28), "0108", 14), (D(2026, 3, 1), "0013", 3), (D(2026, 3, 8), "0107", 9), (D(2026, 3, 15), "0012", 10), (D(2026, 3, 30), "0202", 24), (D(2026, 4, 1), "0013", 6)]
RETAIL = [("Bút", 10, 5000), ("Vở", 4, 12000), ("Thước", 6, 8000)]
LAST, RATES = len(SALES) + 1, [0.5, 1, 1.5]


def first():
    return {"gia": [p for _, _, p, _ in PRICES], "thue": 0.08, "nguong": 10, "ban": [list(x) for x in SALES], "quy": [120, 200, 310], "le": [list(x) for x in RETAIL]}


def add(values):
    values = list(values)
    bad = next((v for v in values if isinstance(v, E)), None)
    return bad if bad is not None else sum(values)


def answer(data):
    codes = [c for c, *_ in PRICES]
    price = dict(zip(codes, data["gia"]))
    sheet, lines, running = {}, [], 0
    for i, (_, code, qty) in enumerate(data["ban"], 2):
        p = price.get(code, NA)
        amount = NA if p == NA else qty * p
        tax = NA if p == NA else money(amount * data["thue"])
        total = NA if p == NA else amount + tax
        running = NA if NA in (running, total) else running + total
        lines.append(total)
        sheet.update({f"D{i}": p, f"E{i}": amount, f"F{i}": tax, f"G{i}": total, f"H{i}": running})
    sold = [sum(q for _, c, q in data["ban"] if c == code) for code in codes]
    # SUMIFS chỉ cộng những dòng khớp mã, nên lỗi ở dòng có mã lạ không lan vào đây
    money_in = [add(t for (_, c, _), t in zip(data["ban"], lines) if c == code) for code in codes]
    whole, everything = sum(money_in), add(lines)
    sums = {}
    for i, (_, name, _, _) in enumerate(PRICES, 2):
        v = money_in[i - 2]
        sums.update({f"A{i}": name, f"B{i}": sold[i - 2], f"C{i}": v, f"D{i}": v / whole, f"E{i}": 1 + sum(x > v for x in money_in)})
    sums.update({"B8": sum(sold), "C8": whole, "D8": 1})
    for r, code in enumerate(codes[:3], 12):
        sums.update({f"{c}{r}": price[code] * k * (1 + data["thue"]) for c, k in zip("BCD", RATES)})
    january = [NA if t == NA else t if d.month == 1 else 0 for (d, _, _), t in zip(data["ban"], lines)]
    top = max(range(len(codes)), key=lambda i: money_in[i])
    seen = list(dict.fromkeys(c for _, c, _ in data["ban"]))
    sums.update({
        "H1": everything, "H2": sheet[f"H{LAST}"] if NA not in lines else NA, "H3": PRICES[top][1], "H4": add(january), "H5": sum(q >= data["nguong"] for *_, q in data["ban"]),
        "H6": NA if everything == NA else "Đạt" if everything > 5000000 else "Chưa đạt", "H7": "không có mã", "H8": data["ban"][data["nguong"] // 10][2], "H9": data["ban"][0][2], "H10": sum(data["quy"]),
        "H11": sum(q * p for _, q, p in data["le"]), "H12": sum(q for _, c, q in data["ban"] if dict((c, g) for c, _, _, g in PRICES).get(c) == "Đồ uống"), "H13": price["0108"] * 2,
        "H14": "Còn lỗi" if NA in lines else "Sạch", **{f"J{i + 1}": seen[i] if i < len(seen) else None for i in range(9)},
        **{f"K{i + 1}": sum(q for _, c, q in data["ban"] if c == seen[i]) if i < len(seen) else None for i in range(9)}})
    # FILTER hai cột, số dòng đổi theo ngưỡng và số lượng
    enough = [(c, q) for _, c, q in data["ban"] if q >= data["nguong"]]
    sums.update({f"{c}{i + 1}": enough[i][j] if i < len(enough) else None for i in range(LAST) for j, c in enumerate("MN")})
    retail = {f"D{i}": q * p for i, (_, q, p) in enumerate(data["le"], 2)}
    retail["D5"] = sum(q * p for _, q, p in data["le"])
    return {"Bán": sheet, "Tổng hợp": sums, "Bán lẻ": retail}


def workbook(data, manual=False, stale=False):
    """Sổ có dữ liệu đã cho. stale: các công thức mang số cũ, như sổ để chế độ tính thủ công mà người lập chưa bấm F9."""
    good = answer(data)
    old = {n: {r: ("số cũ" if isinstance(v, str) and not isinstance(v, E) else None if v is None else -1) for r, v in c.items()} for n, c in good.items()} if stale else good
    b = Book("Sổ nhiều trang", manual=manual)
    top, total = b.sheet("Tổng hợp"), b.sheet("Bán")
    p = b.sheet("Giá")
    head = dict(b=1, fill="0B5A4C", color="FFFFFF")
    p.row(1, ["Mã", "Tên hàng", "Đơn giá", "Nhóm", None, "Thuế suất", data["thue"]], **head)
    p.put("G1", data["thue"], fmt="0%")
    p.put("F2", "Ngưỡng")
    p.put("G2", data["nguong"])
    for r, ((code, name, _, group), price) in enumerate(zip(PRICES, data["gia"]), 2):
        p.row(r, [code, name, price, group], each=[dict(fmt="@"), None, dict(fmt=WHOLE)])
    total.row(1, ["Ngày", "Mã", "Số lượng", "Đơn giá", "Thành tiền", "Thuế", "Cộng", "Lũy kế"], **head)
    f = lambda name, ref, text, **how: F(text, old[name][ref], **how)  # noqa: E731
    for r, (day, code, qty) in enumerate(data["ban"], 2):
        g = lambda ref, text: f("Bán", ref, text)  # noqa: E731
        total.row(r, [day, code, qty, g(f"D{r}", f"VLOOKUP(B{r},Giá!$A$2:$D$7,3,FALSE)"), g(f"E{r}", f"C{r}*D{r}"), g(f"F{r}", f"ROUND(E{r}*ThuếSuất,0)"), g(f"G{r}", f"E{r}+F{r}"), g(f"H{r}", f"SUM($G$2:G{r})")],
                  each=[dict(fmt=DAY), dict(fmt="@"), None] + [dict(fmt=WHOLE)] * 5)
    top.row(1, ["Tên hàng", "Đã bán", "Doanh thu", "Tỷ trọng", "Hạng"], **head)
    s = lambda ref, text, **how: f("Tổng hợp", ref, text, **how)  # noqa: E731
    span = lambda c: f"Bán!${c}$2:${c}${LAST}"  # noqa: E731
    for r in range(2, 8):
        top.row(r, [s(f"A{r}", f"Giá!B{r}"), s(f"B{r}", f"SUMIFS({span('C')},{span('B')},Giá!A{r})"), s(f"C{r}", f"SUMIFS({span('G')},{span('B')},Giá!A{r})"), s(f"D{r}", f"C{r}/C$8"), s(f"E{r}", f"RANK(C{r},$C$2:$C$7)")],
                each=[None, None, dict(fmt=WHOLE), dict(fmt="0.00%")])
    top.row(8, ["Cộng", s("B8", "SUM(B2:B7)"), s("C8", "SUM(C2:C7)"), s("D8", "SUM(D2:D7)")], b=1)
    top.row(11, ["Mã", *RATES], **head)
    for r in range(12, 15):
        top.put(f"A{r}", PRICES[r - 12][0], fmt="@")
        for c in "BCD":
            top.put(f"{c}{r}", s(f"{c}{r}", f"VLOOKUP($A{r},BảngGiá,3,FALSE)*{c}$11*(1+ThuếSuất)"), fmt="#,##0.00")
    lines = [("Tổng bán", "TổngBán"), ("Lũy kế cao nhất", f"MAX(Bán!H2:H{LAST})"), ("Bán chạy nhất", "INDEX(A2:A7,MATCH(MAX(C2:C7),C2:C7,0))"), ("Tháng 1", f"SUMPRODUCT((MONTH(Bán!A2:A{LAST})=1)*Bán!G2:G{LAST})"),
             ("Dòng đủ ngưỡng", f'COUNTIF(Bán!C2:C{LAST},">="&Ngưỡng)'), ("Mục tiêu", 'IF(H1>5000000,"Đạt","Chưa đạt")'), ("Mã lạ", 'IFERROR(VLOOKUP("X9",BảngGiá,3,FALSE),"không có mã")'), ("Dịch theo ngưỡng", "OFFSET(Bán!C2,Ngưỡng/10,0)"),
             ("Gián tiếp", 'INDIRECT("Bán!C"&2)'), ("Ba quý", "SUM('Quý 1:Quý 3'!B2)"), ("Bán lẻ", "SUM(BanLe[Tiền])"), ("Đồ uống", f'SUMPRODUCT(SUMIF({span("B")},Giá!A2:A7,{span("C")})*(Giá!D2:D7="Đồ uống"))'),
             ("Hai tô phở", 'INDEX(Giá!C2:C7,MATCH("0108",Giá!A2:A7,0))*2'), ("Kiểm", f'IF(SUMPRODUCT(--ISNA({span("D")}))>0,"Còn lỗi","Sạch")')]
    for r, (label, text) in enumerate(lines, 1):
        top.put(f"G{r}", label)
        top.put(f"H{r}", s(f"H{r}", text))
    # Vùng tự tràn: thêm một mã mới thì dài ra, bỏ đi thì ngắn lại
    seen = [v for r, v in good["Tổng hợp"].items() if r[0] == "J" and v is not None]
    for c, text in (("J", f"_xlfn.UNIQUE(Bán!B2:B{LAST})"), ("K", f"SUMIF(Bán!B2:B{LAST},_xlfn.UNIQUE(Bán!B2:B{LAST}),Bán!C2:C{LAST})")):
        for i in range(len(seen)):
            top.put(f"{c}{i + 1}", s(f"{c}{i + 1}", "" if i else text, **({} if i else dict(area=f"{c}1:{c}{len(seen)}", dynamic=True))))
    rows = [r for r in range(1, LAST + 1) if good["Tổng hợp"][f"M{r}"] is not None]
    for r in rows:
        for c in "MN":
            text = "" if (c, r) != ("M", 1) else f'_xlfn._xlws.FILTER(Bán!B2:C{LAST},Bán!C2:C{LAST}>=Ngưỡng,"không có")'
            top.put(f"{c}{r}", s(f"{c}{r}", text, **(dict(area=f"M1:N{rows[-1]}", dynamic=True) if text else {})))
    for i, v in enumerate(data["quy"], 1):
        q = b.sheet(f"Quý {i}")
        q.row(1, ["Khoản", "Số"])
        q.row(2, ["Thu", v])
    t = b.sheet("Bán lẻ")
    names = ["Tên", "SL", "Giá", "Tiền"]
    t.row(1, names)
    for r, (name, qty, price) in enumerate(data["le"], 2):
        t.row(r, [name, qty, price, f("Bán lẻ", f"D{r}", "BanLe[[#This Row],[SL]]*BanLe[[#This Row],[Giá]]")])
    t.row(5, ["Cộng", None, None, f("Bán lẻ", "D5", "SUBTOTAL(109,BanLe[Tiền])")])
    columns = "".join(f'<tableColumn id="{i}" name="{n}"' + (' totalsRowLabel="Cộng"/>' if i == 1 else ' totalsRowFunction="sum"><calculatedColumnFormula>BanLe[[#This Row],[SL]]*BanLe[[#This Row],[Giá]]</calculatedColumnFormula></tableColumn>' if i == 4 else "/>")
                      for i, n in enumerate(names, 1))
    t.tables.append(f'{HEAD}<table xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" id="@" name="BanLe" displayName="BanLe" ref="A1:D5" totalsRowCount="1"><autoFilter ref="A1:D4"/><tableColumns count="4">{columns}</tableColumns><tableStyleInfo name="TableStyleMedium2" showFirstColumn="0" showLastColumn="0" showRowStripes="1" showColumnStripes="0"/></table>')
    b.name("ThuếSuất", "Giá!$G$1")
    b.name("Ngưỡng", "Giá!$G$2")
    b.name("BảngGiá", "Giá!$A$2:$D$7")
    b.name("TổngBán", f"SUM(Bán!$G$2:$G${LAST})")
    return b.bytes()


def change(where, *path, to):
    def apply(data):
        spot = data
        for k in path[:-1]:
            spot = spot[k]
        spot[path[-1]] = to
    return where, apply


# (trang, ô, gõ gì), đổi gì trong dữ liệu
STEPS = [
    (("Giá", "C3", "45000"), change("giá Trà đào", "gia", 1, to=45000)), (("Giá", "G1", "10%"), change("thuế suất", "thue", to=0.1)), (("Bán", "C5", "12"), change("số lượng", "ban", 3, 2, to=12)),
    (("Bán", "B7", "0201"), change("đổi mã hàng, thêm một mã chưa bán bao giờ", "ban", 5, 1, to="0201")), (("Bán", "A9", "15/01/2026"), change("đổi ngày sang tháng khác", "ban", 7, 0, to=D(2026, 1, 15))),
    (("Quý 2", "B2", "250"), change("trang ở giữa của tham chiếu ba chiều", "quy", 1, to=250)), (("Bán lẻ", "B3", "7"), change("một dòng của bảng", "le", 1, 1, to=7)), (("Giá", "G2", "20"), change("ngưỡng, cũng là độ dời của OFFSET", "nguong", to=20)),
    (("Bán", "B10", "ABCD"), change("gõ nhầm mã: lỗi phải hiện ra, không thành 0", "ban", 8, 1, to="ABCD")), (("Bán", "B10", "0108"), change("sửa lại mã: lỗi phải hết", "ban", 8, 1, to="0108")),
]
LISTED = [(("Bảng kê", "C3", "13"), change("sửa 12 thành 13", "sl", 0, to=13))]
BOOKS = {
    "bang-ke.xlsx": ("bảng kê trong tiêu chí nghiệm thu, tệp không có sẵn giá trị", lambda: {"sl": [12, 8, 15, 6, 20]}, list_answer, LISTED),
    "nhieu-trang.xlsx": ("tra cứu, tên vùng, bảng, ba chiều, vùng tự tràn", first, answer, STEPS),
    "thu-cong.xlsx": ("sổ đặt tính thủ công, số trong tệp đều cũ", first, answer, STEPS[:3]),
}


def states(name):
    """Đáp án trước khi sửa và sau từng bước."""
    _, begin, reply, steps = BOOKS[name]
    data = begin()
    out = [reply(data)]
    for _, (_, apply) in steps:
        apply(data)
        out.append(reply(data))
    return out


def shown(state):
    return {s: {r: plain(v) for r, v in cells.items()} for s, cells in state.items()}


def make(folder):
    from make_samples import xlsx
    folder = Path(folder)
    xlsx(folder / "bang-ke.xlsx")
    (folder / "nhieu-trang.xlsx").write_bytes(workbook(first()))
    (folder / "thu-cong.xlsx").write_bytes(workbook(first(), manual=True, stale=True))
    return [{"name": n, "about": b[0], "steps": [{"sheet": s, "cell": c, "text": t, "about": w} for (s, c, t), (w, _) in b[3]], "states": [shown(x) for x in states(n)]} for n, b in BOOKS.items()]


def same(want, got):
    want = plain(want)
    if isinstance(want, dict):
        return got == want["error"]
    if want is None or isinstance(want, str):
        return (got if got is not None else "") == (want or "")
    return isinstance(got, (int, float)) and not isinstance(got, bool) and abs(got - want) <= 1e-9 * max(1, abs(want))


def formulas(path):
    """Mọi công thức trong tệp, viết theo một kiểu. Ô thuộc vùng tự tràn chỉ có công thức ở ô đầu."""
    from openpyxl import load_workbook
    out = {}
    for ws in load_workbook(path):
        for row in ws.iter_rows():
            for c in row:
                text = getattr(c.value, "text", c.value)
                if isinstance(text, str) and text.startswith("="):
                    out[ws.title, c.coordinate] = re.sub(r"\s+|'|_xlfn\.|_xlws\.", "", text)
    return out


def check(path, name, step, source):
    from openpyxl import load_workbook
    out, wb = [], load_workbook(path, data_only=True)
    for sheet, cells in states(name)[int(step)].items():
        for ref, want in cells.items():
            got = wb[sheet][ref].value
            if isinstance(got, (datetime.date, datetime.datetime)):
                got = serial(got)
            if not same(want, got):
                out.append(f"{sheet}!{ref}: có {got!r}, phải là {plain(want)!r}")
    before, after = formulas(source), formulas(path)
    out += [f"công thức {'!'.join(k)}: {before.get(k)} thành {after.get(k)}" for k in sorted({*before, *after}) if before.get(k) != after.get(k)]
    if name == "thu-cong.xlsx" and wb.calculation.calcMode != "manual":
        out.append(f"chế độ tính trong tệp: {wb.calculation.calcMode}, người lập đã đặt manual")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(make(sys.argv[2]) if sys.argv[1] == "make" else check(*sys.argv[2:6]), ensure_ascii=False))
