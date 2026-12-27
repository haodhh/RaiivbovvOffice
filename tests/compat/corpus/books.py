# SPDX-License-Identifier: AGPL-3.0-only
"""34 tệp XLSX. Mọi số liệu đều bịa. Mỗi hàm trả về (Book, thao tác sửa kèm giá trị phải ra sau khi sửa)."""
import calendar
import datetime

from .functions import dap_an_ham
from papers.ooxml import HEAD, JPEG, logo, photo
from papers.sheets import DAY, MONEY, NS, PERCENT, WHOLE, Book, E, F, Rich, col

D = datetime.date
TITLE = dict(b=1, size=16, align="center")
TOP = dict(b=1, fill="0B5A4C", color="FFFFFF", align="center", border="thin")
BOX = dict(border="thin")
CUSTOMERS = ["Nguyễn Văn An", "Trần Thị Bình", "Lê Văn Cường", "Phạm Thu Hà", "Vũ Đức Dũng", "Hoàng Thị Mai"]


def half_up(x, digits=0):
    """ROUND của Excel: nửa thì ra xa số không."""
    m = 10 ** digits
    v = int(abs(x) * m + 0.5 + 1e-9) / m
    v = -v if x < 0 else v
    return int(v) if digits <= 0 else v


def change(sheet, cell, value, expect, then=None):
    return {"sheet": sheet, "cell": cell, "type": value, "expect": expect, "then": then}


def bang_ke():
    b = Book("Bảng kê bán hàng tháng 12")
    s = b.sheet("Bảng kê")
    s.put("A1", "BẢNG KÊ BÁN HÀNG THÁNG 12", **TITLE)
    s.merge("A1:F1")
    s.row(2, ["Ngày", "Tên hàng", "Số lượng", "Đơn giá", "Thuế", "Thành tiền"], **TOP)
    goods = [("Cà phê sữa đá", 12, 35000), ("Phở bò", 8, 65000), ("Bánh cuốn", 15, 40000), ("Nước ép ổi", 6, 45000), ("Trà đào", 20, 38000)]
    pay = lambda q, p: half_up(q * p * 1.08)  # noqa: E731
    for i, (n, q, p) in enumerate(goods):
        r = i + 3
        s.row(r, [D(2026, 12, 18 + i), n, q, p, 0.08, F(f"ROUND(C{r}*D{r}*(1+E{r}),0)", pay(q, p))], each=[dict(fmt=DAY), None, None, dict(fmt=MONEY), dict(fmt=PERCENT), dict(fmt=MONEY)], **BOX)
    s.row(8, [None, "Tổng cộng", F("SUM(C3:C7)", 61), None, None, F("SUM(F3:F7)", sum(pay(q, p) for _, q, p in goods))], each=[None, None, None, None, None, dict(fmt=MONEY)], b=1)
    s.row(9, [None, "Mặt hàng cao nhất", F("INDEX(B3:B7,MATCH(MAX(F3:F7),F3:F7,0))", "Trà đào")])
    s.widths.update({1: 13, 2: 22, 3: 12, 4: 14, 5: 8, 6: 18})
    s.freeze = "A3"
    s.chart("H2", 150, 80, "bar", "Doanh thu theo món", [g[0] for g in goods], [("Thành tiền", [pay(q, p) for _, q, p in goods])], ("'Bảng kê'!$B$3:$B$7", ["'Bảng kê'!$F$2"], ["'Bảng kê'!$F$3:$F$7"]))
    b.sheet("Ghi chú").put("A1", "Dữ liệu bịa để thử nghiệm")
    b.keep["shown"] = {"Bảng kê!A3": "18/12/2026", "Bảng kê!F3": "453.600 ₫", "Bảng kê!E3": "8%"}
    return b, change("Bảng kê", "C4", "20", {"F4": 1404000, "C8": 73, "F8": 3618000, "C9": "Phở bò"}, change("Bảng kê", "D3", "36000", {"F3": 466560, "F8": 3630960}))


def danh_muc():
    b = Book("Danh mục hàng hóa")
    s = b.sheet("Danh mục")
    s.row(1, ["Mã hàng", "Mã vạch", "Tên hàng", "Đơn vị", "Giá bán", "Tồn"], **TOP)
    for i in range(1, 501):
        s.row(i + 1, [f"{i:06}", f"893{i * 7919 % 10 ** 10:010}", f"Hàng hóa số {i}, loại {i % 9 + 1}", ("Cái", "Hộp", "Kg", "Thùng")[i % 4], 5000 + i * 250, i * 13 % 97], each=[dict(fmt="@"), dict(fmt="@"), None, None, dict(fmt=WHOLE)])
    s.freeze, s.filter = "D2", "A1:F501"
    s.widths.update({1: 11, 2: 16, 3: 34, 5: 12})
    return b, change("Danh mục", "E3", "7777", {"A3": "000002"}, change("Danh mục", "F4", "50", {"A4": "000003"}))


def bang_luong():
    b = Book("Bảng lương tháng 12")
    s = b.sheet("Lương")
    s.put("A1", "BẢNG THANH TOÁN TIỀN LƯƠNG THÁNG 12 NĂM 2026", **TITLE)
    s.merge("A1:K1")
    s.row(3, ["TT", "Họ và tên", "Lương cơ bản", "Ngày công", "Phụ cấp", "Người phụ thuộc", "Tổng thu nhập", "BHXH 10,5%", "Thu nhập tính thuế", "Thuế TNCN", "Thực lĩnh"], wrap=1, **TOP)

    def pay(c, d, e, f):
        g = half_up(c / 26 * d) + e
        h = half_up(c * 0.105)
        i = max(0, g - h - 11000000 - f * 4400000)
        j = half_up(i * 0.05 if i <= 5e6 else i * 0.1 - 250000 if i <= 1e7 else i * 0.15 - 750000 if i <= 1.8e7 else i * 0.2 - 1650000)
        return g, h, i, j, g - h - j
    rows, total = [(18000000, 26, 1500000, 1), (9500000, 25, 730000, 0), (32000000, 26, 3000000, 2), (12500000, 24, 730000, 0), (26000000, 26, 2000000, 0), (7800000, 26, 730000, 1)], [0] * 5
    for k, (row, who) in enumerate(zip(rows, CUSTOMERS)):
        r, v = k + 4, pay(*row)
        total = [a + x for a, x in zip(total, v)]
        s.row(r, [k + 1, who, *row, F(f"ROUND(C{r}/26*D{r},0)+E{r}", v[0]), F(f"ROUND(C{r}*10.5%,0)", v[1]), F(f"MAX(0,G{r}-H{r}-11000000-F{r}*4400000)", v[2]),
                  F(f"ROUND(IF(I{r}<=5000000,I{r}*5%,IF(I{r}<=10000000,I{r}*10%-250000,IF(I{r}<=18000000,I{r}*15%-750000,I{r}*20%-1650000))),0)", v[3]), F(f"G{r}-H{r}-J{r}", v[4])], each=[None, None] + [dict(fmt=WHOLE)] * 9, **BOX)
    s.row(10, [None, "Cộng", None, None, None, None] + [F(f"SUM({c}4:{c}9)", t) for c, t in zip("GHIJK", total)], b=1, fmt=WHOLE)
    s.widths.update({2: 22, **{c: 15 for c in range(3, 12)}})
    s.heights[3] = 36
    new = pay(18000000, 22, 1500000, 1)
    return b, change("Lương", "D4", "22", {"G4": new[0], "J4": new[3], "K4": new[4], "K10": total[4] - pay(*rows[0])[4] + new[4]}, change("Lương", "E5", "1000000", {"G5": pay(9500000, 25, 1000000, 0)[0]}))


def so_quy():
    b = Book("Sổ quỹ tiền mặt")
    s = b.sheet("Sổ quỹ")
    s.row(1, ["Ngày", "Diễn giải", "Thu", "Chi", "Tồn quỹ"], **TOP)
    s.row(2, [None, "Số dư đầu kỳ", None, None, 5000000], fmt=WHOLE)
    left, ins, outs = 5000000, 0, 0
    for i in range(40):
        r, get, give = i + 3, (i * 137000 % 2900000 if i % 3 else None), (i * 91000 % 1700000 + 50000 if i % 3 == 0 else None)
        left += (get or 0) - (give or 0)
        ins, outs = ins + (get or 0), outs + (give or 0)
        s.row(r, [D(2026, 12, i * 30 // 40 + 1), f"{'Thu tiền bán hàng' if get is not None else 'Chi mua vật tư'}, chứng từ {i + 1:03}", get, give, F(f"E{r - 1}+C{r}-D{r}", left)], each=[dict(fmt=DAY), None] + [dict(fmt=WHOLE)] * 3)
    s.row(43, [None, "Cộng phát sinh", F("SUM(C3:C42)", ins), F("SUM(D3:D42)", outs), F("E2+C43-D43", left)], b=1, fmt=WHOLE)
    s.widths.update({1: 12, 2: 38, 3: 14, 4: 14, 5: 16})
    return b, change("Sổ quỹ", "C4", "1000000", {"E4": 5000000 - 50000 + 1000000, "E43": left - 137000 + 1000000}, change("Sổ quỹ", "E2", "6000000", {"E43": left - 137000 + 2000000}))


def cong_no():
    b = Book("Theo dõi công nợ")
    a = b.sheet("Phát sinh")
    a.row(1, ["Ngày", "Mã KH", "Loại", "Số tiền"], **TOP)
    data = [(D(2026, 1 + i % 12, 1 + i % 27), f"KH{i % 6 + 1:02}", "Nợ" if i % 5 < 3 else "Có", 150000 * (i % 11 + 1)) for i in range(60)]
    for i, r in enumerate(data, 2):
        a.row(i, r, each=[dict(fmt=DAY), None, None, dict(fmt=WHOLE)])
    a.widths.update({1: 12, 4: 12})
    s = b.sheet("Tổng hợp")
    s.row(1, ["Mã KH", "Khách hàng", "Phát sinh nợ", "Phát sinh có", "Còn nợ", "Số lần"], **TOP)
    owe = lambda k, t: sum(v for _, c, x, v in data if c == k and x == t)  # noqa: E731
    for i, n in enumerate(CUSTOMERS, 2):
        k = f"KH{i - 1:02}"
        s.row(i, [k, n] + [F(f"SUMIFS('Phát sinh'!$D$2:$D$61,'Phát sinh'!$B$2:$B$61,$A{i},'Phát sinh'!$C$2:$C$61,\"{t}\")", owe(k, t)) for t in ("Nợ", "Có")] + [F(f"C{i}-D{i}", owe(k, "Nợ") - owe(k, "Có")), F(f"COUNTIFS('Phát sinh'!$B$2:$B$61,A{i})", sum(c == k for _, c, _, _ in data))], each=[None, None] + [dict(fmt=WHOLE)] * 4)
    s.row(8, ["Cộng", None] + [F(f"SUM({c}2:{c}7)", v) for c, v in (("C", sum(v for *_, t, v in data if t == "Nợ")), ("D", sum(v for *_, t, v in data if t == "Có")), ("E", sum(v if t == "Nợ" else -v for *_, t, v in data)), ("F", 60))], b=1, fmt=WHOLE)
    s.put("A10", "Khách nợ trên 2 triệu")
    s.put("C10", F('SUMPRODUCT(--(E2:E7>2000000))', sum(owe(f"KH{i:02}", "Nợ") - owe(f"KH{i:02}", "Có") > 2000000 for i in range(1, 7))))
    s.widths.update({2: 22, 3: 16, 4: 16, 5: 16})
    first = owe("KH01", "Nợ")
    return b, change("Phát sinh", "D2", "1150000", {"Tổng hợp!C2": first + 1000000}, change("Tổng hợp", "B3", "Trần Thị Bích", {}))


def nhap_xuat_ton():
    b = Book("Nhập xuất tồn")
    m, n, x, s = (b.sheet(t) for t in ("Danh mục", "Nhập", "Xuất", "Tồn kho"))
    goods = [(f"VT{i:03}", f"Vật tư số {i}", 12000 + i * 1500, i * 4) for i in range(1, 11)]
    m.row(1, ["Mã", "Tên", "Đơn giá", "Tồn đầu"], **TOP)
    for i, g in enumerate(goods, 2):
        m.row(i, g)
    ins, outs = ([(D(2026, 12, 1 + i % 28), goods[(i * k) % 10][0], (i * 7) % h + 1) for i in range(30)] for k, h in ((3, 40), (7, 25)))
    for sheet, rows in ((n, ins), (x, outs)):
        sheet.row(1, ["Ngày", "Mã", "Số lượng"], **TOP)
        sheet.widths[1] = 12
        for i, r in enumerate(rows, 2):
            sheet.row(i, r, each=[dict(fmt=DAY)])
    s.row(1, ["Mã", "Tên", "Tồn đầu", "Nhập", "Xuất", "Tồn cuối", "Giá trị"], **TOP)
    worth, take = 0, lambda rows, k: sum(q for _, c, q in rows if c == k)
    for i, (k, name, price, start) in enumerate(goods, 2):
        end = start + take(ins, k) - take(outs, k)
        worth += end * price
        s.row(i, [k, F(f"VLOOKUP(A{i},'Danh mục'!$A$2:$D$11,2,FALSE)", name), F(f"VLOOKUP(A{i},'Danh mục'!$A$2:$D$11,4,0)", start), F(f"SUMIF('Nhập'!B:B,A{i},'Nhập'!C:C)", take(ins, k)), F(f"SUMIF('Xuất'!B:B,A{i},'Xuất'!C:C)", take(outs, k)), F(f"C{i}+D{i}-E{i}", end), F(f"F{i}*VLOOKUP(A{i},'Danh mục'!$A$2:$D$11,3,FALSE)", end * price)], each=[None] * 6 + [dict(fmt=WHOLE)])
    s.put("F12", "Cộng", b=1)
    s.put("G12", F("SUM(G2:G11)", worth), b=1, fmt=WHOLE)
    k, price = goods[0][0], goods[0][2]
    end = goods[0][3] + take(ins, k) - take(outs, k)
    return b, change("Danh mục", "D2", "104", {"Tồn kho!C2": 104, "Tồn kho!F2": end + 100, "Tồn kho!G12": worth + 100 * price}, change("Nhập", "C2", "11", {}))


def hoa_don():
    b = Book("Hóa đơn bán hàng")
    s = b.sheet("Hóa đơn")
    for r, t, how in ((1, "CÔNG TY TNHH THỬ NGHIỆM", dict(b=1)), (2, "Địa chỉ: số 15, đường Trường Chinh, Hà Nội", {}), (4, "HÓA ĐƠN BÁN HÀNG", TITLE), (5, "Số: 0000125", dict(align="center")), (7, "Khách hàng: Phạm Thu Hà", {})):
        s.put(f"A{r}", t, **how)
        s.merge(f"A{r}:F{r}")
    s.row(9, ["TT", "Tên hàng", "ĐVT", "Số lượng", "Đơn giá", "Thành tiền"], **TOP)
    goods = [("Bút bi", "Cây", 120, 3500), ("Sổ tay bìa cứng", "Quyển", 15, 42000), ("Giấy in A4", "Ram", 20, 68500), ("Kẹp tài liệu", "Hộp", 8, 23750)]
    for i, (n, u, q, p) in enumerate(goods, 1):
        s.row(9 + i, [i, n, u, q, p, F(f"D{9 + i}*E{9 + i}", q * p)], each=[None] * 4 + [dict(fmt=WHOLE)] * 2, **BOX)
    net = sum(q * p for *_, q, p in goods)
    for r, t, f, v in ((14, "Cộng tiền hàng", "SUM(F10:F13)", net), (15, "Thuế GTGT 8%", "ROUND(F14*8%,0)", half_up(net * 0.08)), (16, "Tổng thanh toán", "F14+F15", net + half_up(net * 0.08))):
        s.put(f"A{r}", t, b=1, align="right", **BOX)
        s.merge(f"A{r}:E{r}")
        s.put(f"F{r}", F(f, v), b=1, fmt=MONEY, **BOX)
    s.put("A18", "Người mua hàng", b=1, align="center")
    s.put("D18", "Người bán hàng", b=1, align="center")
    s.merge("A18:C18", "D18:F18")
    s.widths.update({1: 6, 2: 26, 3: 9, 4: 11, 5: 14, 6: 18})
    s.page = dict(paper=11, turn="landscape", fit=(1, 1), area="$A$1:$F$19", center=1, margins=(0.4, 0.4, 0.4, 0.4))
    return b, change("Hóa đơn", "D10", "100", {"F10": 350000, "F14": net - 70000, "F16": net - 70000 + half_up((net - 70000) * 0.08)}, change("Hóa đơn", "E13", "24000", {"F13": 192000}))


def tra_cuu():
    b = Book("Tra cứu và lỗi")
    s = b.sheet("Tra cứu")
    s.row(1, ["Từ mức", "Chiết khấu", None, "Mã", "Tên", "Doanh số"], **TOP)
    for i, (lo, rate) in enumerate(((0, 0), (5000000, 0.02), (10000000, 0.035), (50000000, 0.05)), 2):
        s.row(i, [lo, rate], each=[dict(fmt=WHOLE), dict(fmt="0.0%")])
    for i, (n, v) in enumerate(zip(CUSTOMERS, (4200000, 5000000, 12750000, 88000000, 9999999, 50000000)), 2):
        s.row(i, [f"KH{i - 1:02}", n, v], start=4, each=[None, None, dict(fmt=WHOLE)])
    s.row(10, ["Phép tra", "Kết quả"], **TOP)
    for i, (t, f, v) in enumerate((("Chiết khấu của KH03", "VLOOKUP(VLOOKUP(\"KH03\",D2:F7,3,FALSE),A2:B5,2,TRUE)", 0.035), ("Chiết khấu đúng ngưỡng", "VLOOKUP(F3,A2:B5,2)", 0.02), ("Tên có doanh số cao nhất", "INDEX(E2:E7,MATCH(MAX(F2:F7),F2:F7,0))", "Phạm Thu Hà"), ("Tra ngược theo tên", 'INDEX(D2:D7,MATCH("Vũ Đức Dũng",E2:E7,0))', "KH05"),
                                   ("Không có thì báo", 'IFERROR(VLOOKUP("KH99",D2:F7,2,FALSE),"Không tìm thấy")', "Không tìm thấy"), ("Lỗi không tìm thấy", 'VLOOKUP("KH99",D2:F7,2,FALSE)', E("#N/A")), ("Chia cho không", "F2/B2", E("#DIV/0!")), ("Sai kiểu", 'E2+1', E("#VALUE!")), ("Đếm lỗi", "SUMPRODUCT(--ISERROR(B16:B18))", 3), ("Tra ngang", "HLOOKUP(\"Doanh số\",D1:F7,4,FALSE)", 12750000)), 11):
        s.row(i, [t, F(f, v)])
    s.widths.update({1: 30, 2: 18, 4: 8, 5: 20, 6: 16})
    return b, change("Tra cứu", "F4", "60000000", {"B11": 0.05, "B20": 60000000}, change("Tra cứu", "B2", "1", {"B2": 0.01, "B17": 420000000}))       # ô phần trăm: gõ 1 là 1%


def ham_dong():
    b = Book("Hàm mảng động")
    s = b.sheet("Mảng động")
    data = [("Hà Nội", 320), ("Đà Nẵng", 95), ("Huế", 150), ("Hà Nội", 80), ("Cần Thơ", 210), ("Huế", 45), ("Đà Nẵng", 400), ("Cần Thơ", 60)]
    s.row(1, ["Tỉnh", "Số bán", None, "Tỉnh không trùng", None, "Bán trên 100", None, None, "Tra cứu", "Dãy số"], **TOP)
    for i, r in enumerate(data, 2):
        s.row(i, r)
    only = list(dict.fromkeys(t for t, _ in data))
    s.put("D2", F("_xlfn.UNIQUE(A2:A9)", only[0], area="D2:D5", dynamic=True))
    for i, t in enumerate(only[1:], 3):
        s.put(f"D{i}", t)
    big = [r for r in data if r[1] > 100]
    s.put("F2", F("_xlfn._xlws.FILTER(A2:B9,B2:B9>100)", big[0][0], area="F2:G5", dynamic=True))
    s.put("G2", big[0][1])
    for i, r in enumerate(big[1:], 3):
        s.row(i, r, start=6)
    s.put("I2", F('_xlfn.XLOOKUP("Huế",A2:A9,B2:B9,"không có",0,-1)', 45))
    s.put("J2", F("_xlfn.SEQUENCE(4,1,10,5)", 10, area="J2:J5", dynamic=True))
    for i in range(1, 4):
        s.put(f"J{i + 2}", 10 + 5 * i)
    s.widths.update({4: 18, 6: 14})
    return b, change("Mảng động", "B3", "500", {"F3": "Đà Nẵng", "G3": 500, "F4": "Huế", "G4": 150, "F5": "Cần Thơ", "G5": 210, "F6": "Đà Nẵng", "G6": 400}, change("Mảng động", "A2", "Lào Cai", {"D2": "Lào Cai", "D5": "Hà Nội", "D6": "Cần Thơ", "F2": "Lào Cai"}))


def pivot():
    b = Book("Phân tích doanh thu bằng Pivot")
    d, p = b.sheet("Dữ liệu"), b.sheet("Pivot")
    shops, groups = ["Cửa hàng 1", "Cửa hàng 2", "Cửa hàng 3"], ["Đồ uống", "Bánh"]
    rows = [(shops[i % 3], f"Tháng {i % 4 + 1}", groups[i * 5 // 3 % 2], 100 + i * 37 % 210) for i in range(24)]
    d.row(1, ["Cửa hàng", "Tháng", "Nhóm", "Doanh thu"], **TOP)
    for i, r in enumerate(rows, 2):
        d.row(i, r)
    of = lambda s=None, g=None: sum(v for a, _, c, v in rows if (s is None or a == s) and (g is None or c == g))  # noqa: E731
    p.row(3, ["Tổng Doanh thu", "Nhóm"])
    order = sorted(groups)
    p.row(4, ["Cửa hàng", *order, "Tổng"])
    for i, s in enumerate(shops, 5):
        p.row(i, [s, *(of(s, g) for g in order), of(s)])
    p.row(8, ["Tổng", *(of(None, g) for g in order), of()])
    months = sorted({r[1] for r in rows})
    items = lambda names: f'<sharedItems count="{len(names)}">{"".join(f"<s v={chr(34)}{n}{chr(34)}/>" for n in names)}</sharedItems>'  # noqa: E731
    low, high = min(r[3] for r in rows), max(r[3] for r in rows)
    fields = f'<cacheField name="Cửa hàng" numFmtId="0">{items(shops)}</cacheField><cacheField name="Tháng" numFmtId="0">{items(months)}</cacheField><cacheField name="Nhóm" numFmtId="0">{items(order)}</cacheField><cacheField name="Doanh thu" numFmtId="0"><sharedItems containsSemiMixedTypes="0" containsString="0" containsNumber="1" containsInteger="1" minValue="{low}" maxValue="{high}"/></cacheField>'
    cache, home = "xl/pivotCache/pivotCacheDefinition1.xml", "application/vnd.openxmlformats-officedocument.spreadsheetml."
    records = b.pkg.put("xl/pivotCache/pivotCacheRecords1.xml", f'{HEAD}<pivotCacheRecords {NS} count="{len(rows)}">{"".join(f"<r><x v={chr(34)}{shops.index(a)}{chr(34)}/><x v={chr(34)}{months.index(m)}{chr(34)}/><x v={chr(34)}{order.index(g)}{chr(34)}/><n v={chr(34)}{v}{chr(34)}/></r>" for a, m, g, v in rows)}</pivotCacheRecords>', home + "pivotCacheRecords+xml")
    rid = b.pkg.link(cache, "pivotCacheRecords", records)
    b.pkg.put(cache, f'{HEAD}<pivotCacheDefinition {NS} r:id="{rid}" refreshedBy="Nguyễn Văn An" refreshedDate="46383" createdVersion="6" refreshedVersion="6" minRefreshableVersion="3" recordCount="{len(rows)}"><cacheSource type="worksheet"><worksheetSource ref="A1:D25" sheet="Dữ liệu"/></cacheSource><cacheFields count="4">{fields}</cacheFields></pivotCacheDefinition>', home + "pivotCacheDefinition+xml")
    axis = lambda a, n: f'<pivotField axis="{a}" showAll="0"><items count="{n + 1}">{"".join(f"<item x={chr(34)}{i}{chr(34)}/>" for i in range(n))}<item t="default"/></items></pivotField>'  # noqa: E731
    lines = lambda n: f'<i><x/></i>{"".join(f"<i><x v={chr(34)}{i}{chr(34)}/></i>" for i in range(1, n))}<i t="grand"><x/></i>'  # noqa: E731
    table = b.pkg.put("xl/pivotTables/pivotTable1.xml", f'{HEAD}<pivotTableDefinition {NS} name="PivotTable1" cacheId="1" applyNumberFormats="0" applyBorderFormats="0" applyFontFormats="0" applyPatternFormats="0" applyAlignmentFormats="0" applyWidthHeightFormats="1" dataCaption="Giá trị" updatedVersion="6" minRefreshableVersion="3" useAutoFormatting="1" itemPrintTitles="1" createdVersion="6" indent="0" outline="1" outlineData="1" multipleFieldFilters="0">'
                      f'<location ref="A3:D8" firstHeaderRow="1" firstDataRow="2" firstDataCol="1"/><pivotFields count="4">{axis("axisRow", 3)}<pivotField showAll="0"/>{axis("axisCol", 2)}<pivotField dataField="1" showAll="0"/></pivotFields><rowFields count="1"><field x="0"/></rowFields><rowItems count="4">{lines(3)}</rowItems><colFields count="1"><field x="2"/></colFields><colItems count="3">{lines(2)}</colItems>'
                      '<dataFields count="1"><dataField name="Tổng Doanh thu" fld="3" baseField="0" baseItem="0"/></dataFields><pivotTableStyleInfo name="PivotStyleLight16" showRowHeaders="1" showColHeaders="1" showRowStripes="0" showColStripes="0" showLastColumn="1"/></pivotTableDefinition>', home + "pivotTable+xml")
    b.pkg.link(table, "pivotCacheDefinition", cache)
    p.pivots.append((table, cache))
    b.caches = [(1, cache)]
    b.keep["pivots"] = {"Pivot": [{"name": "PivotTable1", "at": "A3:D8", "rows": ["Cửa hàng"], "cols": ["Nhóm"], "data": ["Tổng Doanh thu"], "source": "Dữ liệu!A1:D25"}]}
    return b, change("Dữ liệu", "D2", "1100", {}, change("Dữ liệu", "D3", "200", {}))


def dieu_kien():
    b = Book("Định dạng có điều kiện")
    s = b.sheet("Điểm thi")
    s.row(1, ["Họ tên", "Toán", "Văn", "Anh", "Trung bình", "Ghi chú"], **TOP)
    for i in range(20):
        a, v, e = 4 + i * 7 % 7, 5 + i * 3 % 6, 3 + i * 5 % 8
        s.row(i + 2, [f"Học sinh {i + 1:02}", a, v, e, F(f"AVERAGE(B{i + 2}:D{i + 2})", (a + v + e) / 3), "Cần gặp phụ huynh" if a + v + e < 15 else "Đạt"], each=[None] * 4 + [dict(fmt="0.0")])
    s.rule("B2:B21", '<cfRule type="colorScale"@><colorScale><cfvo type="min"/><cfvo type="percentile" val="50"/><cfvo type="max"/><color rgb="FFF8696B"/><color rgb="FFFFEB84"/><color rgb="FF63BE7B"/></colorScale></cfRule>', "colorScale")
    s.rule("C2:C21", '<cfRule type="dataBar"@><dataBar><cfvo type="min"/><cfvo type="max"/><color rgb="FF638EC6"/></dataBar></cfRule>', "dataBar")
    s.rule("D2:D21", '<cfRule type="iconSet"@><iconSet iconSet="3TrafficLights1"><cfvo type="percent" val="0"/><cfvo type="percent" val="33"/><cfvo type="percent" val="67"/></iconSet></cfRule>', "iconSet")
    s.rule("E2:E21", '<cfRule type="cellIs"@ operator="lessThan"><formula>5</formula></cfRule>', "cellIs", dict(color="9C0006", fill="FFC7CE"))
    s.rule("E2:E21", '<cfRule type="top10"@ rank="3"/>', "top10", dict(b=1, color="006100", fill="C6EFCE"))
    s.rule("F2:F21", '<cfRule type="containsText"@ operator="containsText" text="gặp"><formula>NOT(ISERROR(SEARCH("gặp",F2)))</formula></cfRule>', "containsText", dict(fill="FFEB9C"))
    s.rule("A2:F21", '<cfRule type="expression"@><formula>MOD(ROW(),2)=0</formula></cfRule>', "expression", dict(fill="F2F2F2"))
    s.widths.update({1: 16, 6: 22})
    return b, change("Điểm thi", "B2", "10", {"E2": (10 + 5 + 3) / 3}, change("Điểm thi", "C2", "9", {"E2": 22 / 3}))


def rang_buoc():
    b = Book("Phiếu nhập có ràng buộc")
    s, k = b.sheet("Phiếu nhập"), b.sheet("Danh sách")
    for i, t in enumerate(("Kho Hà Nội", "Kho Đà Nẵng", "Kho Cần Thơ"), 1):
        k.put(f"A{i}", t)
    s.row(1, ["Kho", "Giới tính", "Số lượng", "Tỷ lệ", "Ngày", "Mã", "Chẵn"], **TOP)
    s.row(2, ["Kho Hà Nội", "Nữ", 12, 0.5, D(2026, 12, 27), "AB12", 4], each=[None, None, None, dict(fmt=PERCENT), dict(fmt=DAY)])
    s.allow("A2:A50", "list", "'Danh sách'!$A$1:$A$3", title="Chọn kho", text="Bấm mũi tên để chọn", error="Kho không có trong danh sách")
    s.allow("B2:B50", "list", '"Nam,Nữ"')
    s.allow("C2:C50", "whole", "1", "1000", error="Số lượng từ 1 đến 1000")
    s.allow("D2:D50", "decimal", "0", "1")
    s.allow("E2:E50", "date", "46023", op="greaterThanOrEqual")
    s.allow("F2:F50", "textLength", "4", op="equal")
    s.allow("G2:G50", "custom", "MOD(G2,2)=0")
    return b, change("Phiếu nhập", "C3", "25", {}, change("Phiếu nhập", "A3", "Kho Đà Nẵng", {}))


def bieu_do():
    b = Book("Biểu đồ kết hợp")
    s = b.sheet("Doanh thu")
    s.row(1, ["Tháng", "Doanh thu", "Chi phí", "Tỷ suất"], **TOP)
    data = [(f"T{i}", 300 + i * 23 % 140, 200 + i * 17 % 90) for i in range(1, 13)]
    for i, (m, x, y) in enumerate(data, 2):
        s.row(i, [m, x, y, F(f"(B{i}-C{i})/B{i}", (x - y) / x)], each=[None, None, None, dict(fmt="0.0%")])
    cats, ref = [d[0] for d in data], lambda c: f"'Doanh thu'!${c}$2:${c}$13"
    s.chart("F2", 160, 80, "bar", "Doanh thu và tỷ suất lợi nhuận", cats, [("Doanh thu", [d[1] for d in data]), ("Chi phí", [d[2] for d in data]), ("Tỷ suất", [(x - y) / x for _, x, y in data])], (ref("A"), [f"'Doanh thu'!${c}$1" for c in "BCD"], [ref(c) for c in "BCD"]), second=(2,))
    s.chart("F20", 100, 80, "pie", "Cơ cấu quý 1", cats[:3], [("Doanh thu", [d[1] for d in data[:3]])], ("'Doanh thu'!$A$2:$A$4", ["'Doanh thu'!$B$1"], ["'Doanh thu'!$B$2:$B$4"]))
    s.chart("L20", 100, 80, "line", "Chi phí theo tháng", cats, [("Chi phí", [d[2] for d in data])], (ref("A"), ["'Doanh thu'!$C$1"], [ref("C")]))
    x, y = data[0][1:]
    return b, change("Doanh thu", "B2", "500", {"D2": (500 - y) / 500}, change("Doanh thu", "C2", "100", {"D2": 0.8}))


def khoa_trang():
    b = Book("Bảng tính có khóa")
    s = b.sheet("Tính lãi")
    s.put("A1", "Chỉ nhập vào ô nền vàng", i=1)
    for r, t, v, how in ((3, "Số tiền gửi", 100000000, dict(fmt=WHOLE)), (4, "Lãi suất năm", 0.055, dict(fmt="0.00%")), (5, "Số tháng", 12, {})):
        s.put(f"A{r}", t)
        s.put(f"B{r}", v, open=1, fill="FFF4B8", **how)
    s.put("A7", "Tiền lãi", b=1)
    s.put("B7", F("ROUND(B3*B4/12*B5,0)", 5500000), secret=1, fmt=WHOLE, b=1)
    s.protect, b.lock = "", True
    b.keep["locked_book"] = True
    s.widths.update({1: 26, 2: 18})
    return b, change("Tính lãi", "B5", "6", {"B7": 2750000}, change("Tính lãi", "B4", "6%", {"B4": 0.06, "B7": 3000000}))


def an_hien():
    b = Book("Sổ có phần ẩn")
    s = b.sheet("Báo cáo")
    s.row(1, ["Khoản", "Quý 1", "Quý 2", "Giá vốn", "Quý 3"], **TOP)
    for i in range(2, 12):
        s.row(i, [f"Khoản {i - 1}", i * 10, i * 11, i * 7, i * 12])
    s.row(12, ["Cộng"] + [F(f"SUM({c}2:{c}11)", sum(i * k for i in range(2, 12))) for c, k in zip("BCDE", (10, 11, 7, 12))], b=1)
    s.hidden_rows, s.hidden_cols = {5, 6, 7}, {4}
    h, v = b.sheet("Tham số", "hidden"), b.sheet("Nội bộ", "veryHidden")
    h.row(1, ["Tỷ giá", 26350])
    v.row(1, ["Hệ số", 1.15])
    s.put("A14", "Quy đổi")
    s.put("B14", F("ROUND(B12/'Tham số'!B1*'Nội bộ'!B1*1000,2)", half_up(650 / 26350 * 1.15 * 1000, 2)))
    return b, change("Báo cáo", "B2", "120", {"B12": 750, "B14": half_up(750 / 26350 * 1.15 * 1000, 2)}, change("Báo cáo", "E3", "0", {"E12": 780 - 36}))


def in_an():
    b = Book("Báo cáo in nhiều trang")
    s = b.sheet("In")
    s.put("A1", "BÁO CÁO CHI TIẾT BÁN HÀNG", **TITLE)
    s.merge("A1:F1")
    s.row(3, ["TT", "Ngày", "Khách hàng", "Số chứng từ", "Số tiền", "Ghi chú"], **TOP)
    for i in range(1, 121):
        s.row(i + 3, [i, D(2026, 1 + (i - 1) // 10, 1 + i % 28), CUSTOMERS[i % 6], f"CT{i:05}", i * 12500, "Đã thu" if i % 4 else "Còn nợ"], each=[None, dict(fmt=DAY), None, None, dict(fmt=WHOLE)], **BOX)
    s.put("D124", "Tổng cộng", b=1)
    s.put("E124", F("SUM(E4:E123)", 12500 * 7260), b=1, fmt=WHOLE)
    s.page = dict(paper=9, turn="landscape", fit=(1, 0), area="$A$1:$F$124", titles="$1:$3", head='&L&"Times New Roman,Bold"Công ty TNHH Thử Nghiệm&RNgày in: 27/12/2026', foot="&CTrang &P/&N", center=1)
    s.breaks = [43, 83]
    s.widths.update({1: 6, 2: 13, 3: 24, 4: 15, 5: 16, 6: 14})
    return b, change("In", "E4", "1012500", {"E124": 12500 * 7260 + 1000000}, change("In", "F4", "Đã thu đủ", {}))


def ngay_gio():
    b = Book("Ngày và giờ")
    s = b.sheet("Chấm công")
    s.row(1, ["Kiểu", "Giá trị"], **TOP)
    moment = datetime.datetime(2026, 12, 27, 7, 45, 30)
    for i, (t, v, f) in enumerate((("Ngày ngắn", D(2026, 12, 27), DAY), ("Ngày dài", D(2026, 12, 27), '[$-42A]dddd", ngày "dd" tháng "mm" năm "yyyy'), ("Tháng năm", D(2026, 12, 1), "mm/yyyy"), ("Ngày giờ", moment, "dd/mm/yyyy hh:mm:ss"), ("Giờ 12", moment, "h:mm AM/PM"), ("Ngày nhuận", D(2028, 2, 29), DAY), ("Trước năm 2000", D(1975, 4, 30), DAY)), 2):
        s.row(i, [t, v], each=[None, dict(fmt=f)])
    s.row(10, ["Vào", "Ra", "Số giờ"], **TOP)
    total = 0
    for i, (a, z) in enumerate(((7.75, 17.25), (8, 20.5), (21, 30)), 11):
        total += (z - a) / 24
        s.row(i, [a / 24, z / 24, F(f"B{i}-A{i}", z / 24 - a / 24)], each=[dict(fmt="hh:mm"), dict(fmt="[h]:mm"), dict(fmt="[h]:mm")])
    s.put("C14", F("SUM(C11:C13)", total), fmt="[h]:mm", b=1)
    s.put("A15", "Số ngày tới Tết")
    s.put("B15", F("DATE(2027,2,6)-B2", 41), fmt="0")
    s.widths.update({1: 20, 2: 40})
    b.keep["shown"] = {"Chấm công!B2": "27/12/2026", "Chấm công!C14": "31:00", "Chấm công!B7": "29/02/2028"}
    return b, change("Chấm công", "A12", "0,375", {"C12": 20.5 / 24 - 0.375}, change("Chấm công", "B2", "28/12/2026", {"B15": 40}))


def faktura():
    b = Book("Faktura", lang="cs-CZ", font="Calibri", size=11)
    s, kc = b.sheet("Faktura"), '#,##0.00\\ "Kč"'
    s.put("A1", "FAKTURA č. 2026-0125", b=1, size=16)
    s.put("A2", "Dodavatel: Zkušební společnost s.r.o., Praha")
    s.row(4, ["Položka", "Množství", "Cena bez DPH", "DPH", "Celkem s DPH"], **TOP)
    goods, sums = [("Příslušenství k tiskárně", 3, 1249.9), ("Kancelářský papír", 25, 98.5), ("Žlutá šňůra", 7, 15.33)], []
    for i, (n, q, p) in enumerate(goods, 5):
        sums.append(half_up(q * p * 1.21, 2))
        s.row(i, [n, q, p, 0.21, F(f"ROUND(B{i}*C{i}*(1+D{i}),2)", sums[-1])], each=[None, None, dict(fmt=kc), dict(fmt=PERCENT), dict(fmt=kc)], **BOX)
    s.put("D8", "Celkem", b=1)
    s.put("E8", F("SUM(E5:E7)", round(sum(sums), 2)), fmt=kc, b=1)
    s.widths.update({1: 28, 3: 16, 5: 18})
    return b, change("Faktura", "B7", "10", {"E7": half_up(153.3 * 1.21, 2), "E8": round(sums[0] + sums[1] + half_up(153.3 * 1.21, 2), 2)}, change("Faktura", "B5", "4", {"E5": half_up(4 * 1249.9 * 1.21, 2)}))


def cong_thuc_mang():
    b = Book("Công thức mảng")
    s = b.sheet("Mảng")
    s.row(1, ["Hàng", "SL", "Giá"], **TOP)
    data = [("A", 3, 100), ("B", 5, 80), ("C", 2, 250), ("D", 7, 60), ("E", 4, 120)]
    for i, r in enumerate(data, 2):
        s.row(i, r)
    s.put("A8", "Tổng một ô")
    s.put("B8", F("SUM(B2:B6*C2:C6)", sum(q * p for _, q, p in data), area="B8"))
    s.put("A9", "Giá cao nhất của SL trên 3")
    s.put("B9", F("MAX(IF(B2:B6>3,C2:C6))", 120, area="B9"))
    s.put("E2", F("TRANSPOSE(B2:C6)", 3, area="E2:I3"))
    for k, (_, q, p) in enumerate(data):
        if k:
            s.put(f"{col(5 + k)}2", q)
        s.put(f"{col(5 + k)}3", p)
    b.keep["arrays"] = {"Mảng": ["B8", "B9", "E2:I3"]}
    s.widths[1] = 28
    return b, change("Mảng", "B2", "10", {"B8": sum(q * p for _, q, p in data) + 700, "E2": 10}, change("Mảng", "C3", "300", {"B8": 3900, "B9": 300, "F3": 300}))


def ten_vung():
    b = Book("Vùng có tên")
    s, k = b.sheet("Tính"), b.sheet("Tham số")
    k.row(1, ["Thuế suất", 0.08])
    k.row(2, ["Tỷ giá USD", 26350])
    for i, v in enumerate((120, 340, 75, 90), 2):
        s.put(f"A{i}", v)
    s.put("A1", "Giá USD", **TOP)
    b.name("GiaUSD", "'Tính'!$A$2:$A$5")
    b.name("ThueSuat", "'Tham số'!$B$1")
    b.name("TyGia", "'Tham số'!$B$2")
    b.name("PhiCoDinh", "150000")
    b.name("TongVND", "SUM(GiaUSD)*TyGia")
    b.name("OGhiChu", "'Tính'!$D$1", only="Tính")
    s.put("D1", "Ghi chú của trang này")
    s.put("C2", F("SUM(GiaUSD)", 625))
    s.put("C3", F("TongVND*(1+ThueSuat)+PhiCoDinh", 625 * 26350 * 1.08 + 150000), fmt=WHOLE)
    return b, change("Tính", "A2", "220", {"C2": 725, "C3": 725 * 26350 * 1.08 + 150000}, change("Tham số", "B1", "0,1", {"Tính!C3": 725 * 26350 * 1.1 + 150000}))


def bang_cau_truc():
    b = Book("Bảng có cấu trúc")
    s = b.sheet("Bán hàng")
    head = ["Mã", "Tên hàng", "SL", "Đơn giá", "Thành tiền"]
    s.row(1, head)
    data = [(f"H{i:02}", f"Hàng {i}", i * 3 % 11 + 1, 10000 + i * 1500) for i in range(1, 13)]
    for i, (k, n, q, p) in enumerate(data, 2):
        s.row(i, [k, n, q, p, F("BanHang[[#This Row],[SL]]*BanHang[[#This Row],[Đơn giá]]", q * p)], each=[None] * 3 + [dict(fmt=WHOLE)] * 2)
    total = sum(q * p for *_, q, p in data)
    s.row(14, ["Cộng", None, F("SUBTOTAL(109,BanHang[SL])", sum(d[2] for d in data)), None, F("SUBTOTAL(109,BanHang[Thành tiền])", total)], fmt=WHOLE)
    s.put("G1", "Tổng ngoài bảng")
    s.put("G2", F("SUM(BanHang[Thành tiền])", total), fmt=WHOLE)
    s.put("G3", F('SUMIF(BanHang[Mã],"H05",BanHang[Thành tiền])', data[4][2] * data[4][3]), fmt=WHOLE)
    columns = "".join(f'<tableColumn id="{i}" name="{n}"' + (' totalsRowLabel="Cộng"/>' if i == 1 else ' totalsRowFunction="sum"/>' if i == 3 else ' totalsRowFunction="sum"><calculatedColumnFormula>BanHang[[#This Row],[SL]]*BanHang[[#This Row],[Đơn giá]]</calculatedColumnFormula></tableColumn>' if i == 5 else "/>") for i, n in enumerate(head, 1))
    s.tables.append(f'{HEAD}<table xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" id="@" name="BanHang" displayName="BanHang" ref="A1:E14" totalsRowCount="1"><autoFilter ref="A1:E13"/><tableColumns count="5">{columns}</tableColumns><tableStyleInfo name="TableStyleMedium2" showFirstColumn="0" showLastColumn="0" showRowStripes="1" showColumnStripes="0"/></table>')
    b.keep["tables"] = {"Bán hàng": [{"name": "BanHang", "ref": "A1:E14", "columns": head, "style": "TableStyleMedium2", "totals": 1}]}
    s.widths.update({2: 16, 4: 12, 5: 16, 7: 18})
    q, p = data[0][2:]
    return b, change("Bán hàng", "C2", "20", {"E2": 20 * p, "E14": total + (20 - q) * p, "G2": total + (20 - q) * p}, change("Bán hàng", "D3", "1000", {"E3": data[1][2] * 1000}))


def loc_nhom():
    b = Book("Lọc và nhóm")
    s = b.sheet("Lọc")
    s.row(1, ["Miền", "Tỉnh", "Số bán"], **TOP)
    data = [("Miền Bắc", "Hà Nội", 320), ("Miền Trung", "Huế", 95), ("Miền Bắc", "Hải Phòng", 150), ("Miền Nam", "Cần Thơ", 80), ("Miền Bắc", "Lào Cai", 45), ("Miền Nam", "Cà Mau", 60)]
    for i, r in enumerate(data, 2):
        s.row(i, r)
        if r[0] != "Miền Bắc":
            s.hidden_rows.add(i)
    s.filter, s.filter_xml = "A1:C7", '<filterColumn colId="0"><filters><filter val="Miền Bắc"/></filters></filterColumn>'
    s.put("E1", "Tổng đang hiện")
    s.put("E2", F("SUBTOTAL(109,C2:C7)", 515))
    s.put("F1", "Tổng cả bảng")
    s.put("F2", F("SUM(C2:C7)", 750))
    g = b.sheet("Nhóm")
    g.row(1, ["Khoản", "Số tiền"], **TOP)
    r = 2
    for k in range(1, 4):
        for i in range(1, 4):
            g.row(r, [f"Chi tiết {k}.{i}", k * 100 + i])
            g.outline_rows[r] = 1
            r += 1
        g.row(r, [f"Cộng nhóm {k}", F(f"SUBTOTAL(9,B{r - 3}:B{r - 1})", 300 * k + 6)], b=1)
        r += 1
    g.row(r, ["Tổng", F(f"SUBTOTAL(9,B2:B{r - 1})", 1818)], b=1)
    s.widths.update({1: 14, 2: 14, 5: 16, 6: 16})
    return b, change("Lọc", "C2", "400", {"E2": 595, "F2": 830}, change("Nhóm", "B2", "201", {"B5": 406, "B14": 1918}))


def ghi_chu():
    b = Book("Ghi chú và liên kết")
    s = b.sheet("Kế hoạch")
    s.row(1, ["Việc", "Người làm", "Hạn", "Liên kết"], **TOP)
    s.row(2, ["Chốt sổ quỹ", "An", D(2026, 12, 31), "Trang nội bộ"], each=[None, None, dict(fmt=DAY), dict(color="0563C1", u=1)])
    s.row(3, ["Kiểm kê kho", "Bình", D(2027, 1, 2), "Gửi thư"], each=[None, None, dict(fmt=DAY), dict(color="0563C1", u=1)])
    s.row(4, ["Lập báo cáo", "Cường", D(2027, 1, 5), "Xem danh sách"], each=[None, None, dict(fmt=DAY), dict(color="0563C1", u=1)])
    s.link("D2", "https://example.com/ke-hoach?nam=2026&thang=12")
    s.link("D3", "mailto:kho@example.com?subject=Kiem%20ke")
    s.link("D4", "'Danh sách'!A1", inside=True)
    b.sheet("Danh sách").put("A1", "An, Bình, Cường")
    s.comment("A2", "Nguyễn Văn An", "Nhớ đối chiếu với sao kê ngân hàng.\nXong trước 17 giờ.")
    s.comment("B3", "Trần Thị Bình", "Cần thêm một người.")
    s.thread("C4", ("Lê Văn Cường", "Có thể lùi hai ngày không?"), ("Nguyễn Văn An", "Đã đồng ý lùi."))
    s.widths.update({1: 22, 3: 13, 4: 18})
    return b, change("Kế hoạch", "B2", "An và Hà", {}, change("Kế hoạch", "A5", "Họp tổng kết", {}))


def anh():
    b = Book("Danh sách có ảnh")
    s = b.sheet("Nhân viên")
    s.picture(logo(), "png", "A1", 30, 15)
    s.row(5, ["Ảnh", "Họ tên", "Chức vụ"], **TOP)
    for i, (n, c) in enumerate((("Nguyễn Minh Anh", "Kế toán"), ("Lê Minh Châu", "Thủ kho")), 6):
        s.row(i, [None, n, c])
        s.heights[i] = 90
        s.picture(photo(i * 9), "png", f"A{i}", 22, 29)
    s.picture(JPEG, "jpeg", "E6", 36, 24)
    s.widths.update({1: 16, 2: 24, 3: 16})
    return b, change("Nhân viên", "C6", "Kế toán trưởng", {}, change("Nhân viên", "B8", "Phạm Thu Hà", {}))


def so_lon():
    b = Book("Số lớn và mã số")
    s = b.sheet("Số")
    rows = [("Căn cước công dân", "001098012345", "@"), ("Số điện thoại", "0912345678", "@"), ("Số tài khoản 19 chữ số", "9704361234567890123", "@"), ("15 chữ số", 123456789012345, "0"), ("Số tiền lớn", 9876543210987, WHOLE), ("Số âm", -1234567, "#,##0;[Red]-#,##0"), ("Rất nhỏ", 1.5e-10, "0.00E+00"), ("Phần trăm lẻ", 0.12345, "0.000%"), ("Phân số", 0.375, "# ?/?"), ("Một phần ba", 1 / 3, "0.000000"), ("Không", 0, '#,##0;-#,##0;"-"'), ("Đúng sai", True, "General")]
    s.row(1, ["Loại", "Giá trị"], **TOP)
    for i, (t, v, f) in enumerate(rows, 2):
        s.row(i, [t, v], each=[None, dict(fmt=f)])
    s.put("A15", "0,1 + 0,2 = 0,3 ?")
    s.put("B15", F("ROUND(0.1+0.2,2)=0.3", True))
    s.put("A16", "Tổng có cả số âm")
    s.put("B16", F("SUM(B5:B7)", 123456789012345 + 9876543210987 - 1234567), fmt="0")
    s.put("A17", "Độ dài số căn cước")
    s.put("B17", F("LEN(B2)", 12))
    s.widths.update({1: 28, 2: 26})
    b.keep["shown"] = {"Số!B2": "001098012345", "Số!B4": "9704361234567890123"}
    return b, change("Số", "B7", "-234567", {"B16": 123456789012345 + 9876543210987 - 234567}, change("Số", "B3", "0987654321", {"B3": "0987654321"}))       # ô kiểu chữ: giữ số 0 đầu


def mot_nam():
    b = Book("Sổ cả năm mười hai trang")
    total = 0
    for m in range(1, 13):
        s = b.sheet(f"Tháng {m}")
        s.tab = f"{20 * m:02X}7A66"
        s.row(1, ["Khoản", "Số tiền"], **TOP)
        values = [(m * 31 + i * 17) % 90 * 1000 + 5000 for i in range(10)]
        for i, v in enumerate(values, 2):
            s.row(i, [f"Khoản {i - 1}", v], each=[None, dict(fmt=WHOLE)])
        s.row(12, ["Cộng", F("SUM(B2:B11)", sum(values))], each=[None, dict(fmt=WHOLE)], b=1)
        total += sum(values)
        if m == 3:
            third = sum(values)
    y = b.sheet("Cả năm")
    y.row(1, ["Chỉ tiêu", "Số tiền"], **TOP)
    y.row(2, ["Tổng 12 tháng", F("SUM('Tháng 1:Tháng 12'!B12)", total)], each=[None, dict(fmt=WHOLE)])
    y.row(3, ["Tháng 3", F("'Tháng 3'!B12", third)], each=[None, dict(fmt=WHOLE)])
    y.row(4, ["Trung bình tháng", F("AVERAGE('Tháng 1:Tháng 12'!B12)", total / 12)], each=[None, dict(fmt=WHOLE)])
    y.widths[1] = 22
    return b, change("Tháng 1", "B2", "1000000", {"Cả năm!B2": total - (31 % 90 * 1000 + 5000) + 1000000}, change("Tháng 3", "B2", "0", {"Cả năm!B3": third - (93 % 90 * 1000 + 5000)}))


def lien_ket_ngoai():
    b = Book("Đơn hàng lấy giá từ sổ khác")
    b.outside.append(("bang-gia.xlsx", "Giá", {"A2": "Bút bi", "B2": 3500, "A3": "Sổ tay", "B3": 42000}))
    s = b.sheet("Đơn hàng")
    s.row(1, ["Hàng", "SL", "Đơn giá", "Thành tiền"], **TOP)
    for i, (n, q, p) in enumerate((("Bút bi", 10, 3500), ("Sổ tay", 3, 42000)), 2):
        s.row(i, [n, q, F(f"[1]Giá!$B${i}", p), F(f"B{i}*C{i}", q * p)])
    s.put("D4", F("SUM(D2:D3)", 161000), b=1)
    b.keep["external"] = ["bang-gia.xlsx"]
    return b, change("Đơn hàng", "B2", "20", {"D2": 70000, "D4": 196000}, change("Đơn hàng", "B3", "1", {"D3": 42000}))


def sparkline():
    b = Book("Đồ thị trong ô")
    s = b.sheet("Xu hướng")
    s.row(1, ["Cửa hàng"] + [f"T{i}" for i in range(1, 7)] + ["Đường", "Cột"], **TOP)
    for r in range(2, 6):
        s.row(r, [f"Cửa hàng {r - 1}"] + [50 + (r * i * 13) % 60 for i in range(1, 7)])
    s.sparks += [("line", [(f"'Xu hướng'!B{r}:G{r}", f"H{r}") for r in range(2, 6)]), ("column", [(f"'Xu hướng'!B{r}:G{r}", f"I{r}") for r in range(2, 6)])]
    s.widths.update({1: 14, 8: 16, 9: 16})
    return b, change("Xu hướng", "B2", "99", {}, change("Xu hướng", "C2", "10", {}))


def ngay_1904():
    b = Book("Sổ dùng hệ ngày 1904", base1904=True)
    s = b.sheet("Lịch")
    s.row(1, ["Sự kiện", "Ngày"], **TOP)
    for i, (t, d) in enumerate((("Quốc khánh", D(2026, 9, 2)), ("Giáng sinh", D(2026, 12, 25))), 2):
        s.row(i, [t, d], each=[None, dict(fmt=DAY)])
    s.put("A4", "Cách nhau")
    s.put("B4", F("B3-B2", 114), fmt="0")
    b.keep["date1904"] = True
    b.keep["shown"] = {"Lịch!B2": "02/09/2026", "Lịch!B3": "25/12/2026"}
    s.widths.update({1: 16, 2: 14})
    return b, change("Lịch", "A5", "Đã xem", {}, change("Lịch", "A2", "Lễ Quốc khánh", {}))


def chu_nhieu_kieu():
    b = Book("Chữ nhiều kiểu trong ô")
    s = b.sheet("Trình bày")
    s.put("A1", Rich(("Giá ", {}), ("mới", dict(b=1, color="C00000")), (" từ ngày ", {}), ("01/01/2027", dict(i=1))))
    s.put("A2", "Dòng một\nDòng hai\nDòng ba", wrap=1, valign="center", border="medium")
    s.put("B2", "Xoay 45 độ", turn=45)
    s.put("C2", "Chữ dọc", turn=90, align="center")
    s.put("A3", "Thụt vào", indent=3)
    s.put("A4", "Gạch ngang", strike=1)
    s.put("A5", "Căn giữa ba cột", align="center", fill="EAF6F2")
    s.merge("A5:C5")
    s.put("A6", "Viền đôi", border="double")
    b.keep["rich"] = {"Trình bày": {"A1": ["Giá ", "mới", " từ ngày ", "01/01/2027"]}}
    b.keep["looks"] = {"Trình bày!A2": {"wrap": True, "border": "medium"}, "Trình bày!B2": {"turn": 45}, "Trình bày!C2": {"turn": 90}, "Trình bày!A3": {"indent": 3}, "Trình bày!A5": {"fill": "EAF6F2", "align": "center"}, "Trình bày!A6": {"border": "double"}}
    s.heights[2] = 60
    s.widths[1] = 30
    return b, change("Trình bày", "A7", "Thêm dòng", {}, change("Trình bày", "A3", "Thụt vào nữa", {}))


def ham_chu():
    b = Book("Hàm xử lý chữ")
    s = b.sheet("Hàm chữ")
    s.row(1, ["Dữ liệu", "Kết quả", "Phép tính"], **TOP)
    name = "nguyễn thị ngọc huyền"
    s.put("A2", name)
    s.put("A3", "  Trà   sữa  ")
    s.put("A4", "SP-2026-0015")
    for i, (t, f, v) in enumerate((("Viết hoa", "UPPER(A2)", name.upper()), ("Hoa đầu từ", "PROPER(A2)", name.title()), ("Độ dài", "LEN(A2)", 21), ("Bỏ dấu cách thừa", "TRIM(A3)", "Trà sữa"), ("Bốn chữ cuối", "RIGHT(A4,4)", "0015"), ("Năm trong mã", "MID(A4,4,4)", "2026"), ("Thành số", "VALUE(RIGHT(A4,4))", 15), ("Vị trí chữ ngọc", 'SEARCH("NGỌC",A2)', 12),
                                   ("Thay chữ", 'SUBSTITUTE(A4,"-","/")', "SP/2026/0015"), ("Ghép chữ", 'PROPER(A2)&", mã "&A4', name.title() + ", mã SP-2026-0015"), ("Đủ ba chữ số", 'TEXT(7,"000")', "007"), ("Ngày thành chữ", 'TEXT(DATE(2026,12,27),"dd/mm/yyyy")', "27/12/2026"), ("Nối danh sách", '_xlfn.TEXTJOIN(", ",TRUE,A4,"x","y")', "SP-2026-0015, x, y"), ("So không phân biệt hoa", 'A2=UPPER(A2)', True), ("So đúng từng chữ", 'EXACT(A2,UPPER(A2))', False)), 5):
        s.put(f"B{i}", F(f, v))
        s.put(f"C{i}", t)
    s.widths.update({1: 26, 2: 40, 3: 24})
    return b, change("Hàm chữ", "A2", "lê đức ân", {"B5": "LÊ ĐỨC ÂN", "B6": "Lê Đức Ân", "B7": 9}, change("Hàm chữ", "A4", "SP-2027-0100", {"B9": "0100", "B11": 100}))


def ham_ngay():
    b = Book("Hàm ngày tháng")
    s = b.sheet("Hàm ngày")
    a, z = D(2024, 2, 29), D(2026, 12, 27)
    s.row(1, ["Từ ngày", "Đến ngày"], **TOP)
    s.row(2, [a, z], fmt=DAY)
    work = sum((a + datetime.timedelta(i)).weekday() < 5 for i in range((z - a).days + 1))
    last = lambda y, m: D(y, m, calendar.monthrange(y, m)[1])  # noqa: E731
    for i, (t, f, v, how) in enumerate((("Số ngày", "B2-A2", (z - a).days, "0"), ("Số tháng tròn", 'DATEDIF(A2,B2,"m")', 33, "0"), ("Số năm tròn", 'DATEDIF(A2,B2,"y")', 2, "0"), ("Sau 12 tháng", "EDATE(A2,12)", D(2025, 2, 28), DAY), ("Cuối tháng", "EOMONTH(A2,0)", last(2024, 2), DAY), ("Ngày làm việc", "NETWORKDAYS(A2,B2)", work, "0"), ("Thứ trong tuần", "WEEKDAY(B2,2)", z.isoweekday(), "0"), ("Tuần ISO", "_xlfn.ISOWEEKNUM(B2)", z.isocalendar()[1], "0"), ("Năm", "YEAR(B2)", 2026, "0"), ("Tháng", "MONTH(B2)", 12, "0"), ("Ngày thứ 10 làm việc", "WORKDAY(B2,10)", D(2027, 1, 8), DAY)), 4):
        s.put(f"A{i}", t)
        s.put(f"B{i}", F(f, v), fmt=how)
    s.widths.update({1: 24, 2: 14})
    new = D(2025, 1, 31)
    return b, change("Hàm ngày", "A2", "31/01/2025", {"B4": (z - new).days, "B8": 45688}, None)


def loan():
    b = Book("Loan schedule", lang="en-US", font="Arial", size=10)
    s, usd = b.sheet("Loan"), '"$"#,##0.00'
    s.row(1, ["Amount", 250000], each=[None, dict(fmt=usd)])
    s.row(2, ["Annual rate", 0.0625], each=[None, dict(fmt="0.00%")])
    s.row(3, ["Months", 24])
    rate, n, pv = 0.0625 / 12, 24, 250000
    pay = pv * rate / (1 - (1 + rate) ** -n)
    s.row(4, ["Payment", F("PMT(B2/12,B3,-B1)", pay)], each=[None, dict(fmt=usd)], b=1)
    s.row(6, ["No.", "Payment", "Interest", "Principal", "Balance"], **TOP)
    left, paid = pv, 0
    for i in range(1, 25):
        r, interest = 6 + i, left * rate
        left -= pay - interest
        paid += interest
        s.row(r, [i, F("$B$4", pay), F(f"{'$B$1' if i == 1 else f'E{r - 1}'}*$B$2/12", interest), F(f"B{r}-C{r}", pay - interest), F(f"{'$B$1' if i == 1 else f'E{r - 1}'}-D{r}", left)], each=[None] + [dict(fmt=usd)] * 4)
    s.put("A32", "Total interest", b=1)
    s.put("C32", F("SUM(C7:C30)", paid), fmt=usd, b=1)
    flows = [-1000, 300, 420, 560]
    s.row(34, ["Flows", *flows])
    low, high = 0.0, 1.0
    for _ in range(200):
        mid = (low + high) / 2
        low, high = (mid, high) if sum(v / (1 + mid) ** k for k, v in enumerate(flows)) > 0 else (low, mid)
    s.row(35, ["IRR", F("IRR(B34:E34)", low)], each=[None, dict(fmt="0.00%")])
    s.row(36, ["NPV 10%", F("B34+NPV(10%,C34:E34)", sum(v / 1.1 ** k for k, v in enumerate(flows)))], each=[None, dict(fmt=usd)])
    s.widths.update({c: 14 for c in range(1, 6)})
    new = 300000 * rate / (1 - (1 + rate) ** -n)
    return b, change("Loan", "B1", "300000", {"B4": new, "C32": new * 24 - 300000}, change("Loan", "B3", "12", {}))


def du_lieu_lon():
    b = Book("Dữ liệu lớn hai mươi nghìn dòng")
    s, n = b.sheet("Dữ liệu"), 20000
    s.big = True
    s.row(4, ["Mã", "Ngày", "Tên hàng", "Số lượng", "Đơn giá", "Thành tiền"], **TOP)
    total = most = 0
    for i in range(1, n + 1):
        q, p, r = i * 7 % 23 + 1, 1000 + i * 37 % 9000, i + 4
        total += q * p
        most = max(most, q * p)
        s.row(r, [f"{i:08}", D(2026, 1, 1) + datetime.timedelta(i % 365), f"Hàng hóa số {i % 500}", q, p, F(f"D{r}*E{r}", q * p)], each=[dict(fmt="@"), dict(fmt=DAY), None, None, dict(fmt=WHOLE), dict(fmt=WHOLE)])
    s.big = False
    s.row(1, ["Tổng", F(f"SUM(F5:F{n + 4})", total), "Lớn nhất", F(f"MAX(F5:F{n + 4})", most), "Số dòng", F(f"COUNTA(A5:A{n + 4})", n)], fmt=WHOLE)
    s.row(2, ["Hàng số 7", F(f'SUMIF(C5:C{n + 4},"Hàng hóa số 7",F5:F{n + 4})', sum((i * 7 % 23 + 1) * (1000 + i * 37 % 9000) for i in range(1, n + 1) if i % 500 == 7))], fmt=WHOLE)
    b.keep["sums"] = {f"Dữ liệu!F5:F{n + 4}": total}
    b.keep["size"] = {"Dữ liệu": n + 4}
    s.freeze = "A5"
    s.widths.update({1: 12, 2: 16, 3: 22, 4: 14, 5: 12, 6: 16})
    more, less = total + (100 - 8) * 1037, 15 * 1074                  # hàng 1: 8 x 1.037, hàng 2: 15 x 1.074

    def sums(value):
        return {"B1": value, "sums": {f"Dữ liệu!F5:F{n + 4}": value}}
    return b, change("Dữ liệu", "D5", "100", {"F5": 103700} | sums(more), change("Dữ liệu", "E6", "0", {"F6": 0} | sums(more - less)))


# Ngoài 120 tệp chính
EXTRA = [("PHU-XLSX-01", "dap-an-ham", dap_an_ham, 0, "544 công thức và 34 mảng tự tràn, giá trị ghi sẵn đều sai")]

FILES = [
    ("XLSX-01", "bang-ke-ban-hang", bang_ke, 1, "tiền hàng, tổng, biểu đồ"), ("XLSX-02", "danh-muc-hang", danh_muc, 1, "mã có số 0 đứng đầu, mã vạch, 500 dòng"), ("XLSX-03", "bang-luong", bang_luong, 1, "thuế thu nhập nhiều bậc"), ("XLSX-04", "so-quy", so_quy, 1, "tồn quỹ cộng dồn"),
    ("XLSX-05", "cong-no", cong_no, 1, "SUMIFS, COUNTIFS giữa hai trang"), ("XLSX-06", "nhap-xuat-ton", nhap_xuat_ton, 1, "bốn trang, tra cứu và cộng theo mã"), ("XLSX-07", "hoa-don", hoa_don, 1, "hóa đơn in khổ A5"), ("XLSX-08", "tra-cuu-va-loi", tra_cuu, 0, "VLOOKUP, INDEX, các lỗi"),
    ("XLSX-09", "ham-mang-dong", ham_dong, 0, "UNIQUE, FILTER, XLOOKUP"), ("XLSX-10", "pivot", pivot, 1, "bảng Pivot kèm bộ nhớ đệm"), ("XLSX-11", "dinh-dang-dieu-kien", dieu_kien, 0, "bảy loại quy tắc"), ("XLSX-12", "rang-buoc-nhap", rang_buoc, 0, "bảy loại ràng buộc"), ("XLSX-13", "bieu-do-ket-hop", bieu_do, 0, "cột và đường hai trục, tròn, đường"),
    ("XLSX-14", "khoa-trang", khoa_trang, 1, "ô mở, công thức giấu, khóa cấu trúc"), ("XLSX-15", "an-hien", an_hien, 1, "hàng, cột, trang ẩn và ẩn sâu"), ("XLSX-16", "in-nhieu-trang", in_an, 1, "vùng in, hàng lặp, ngắt trang, đầu chân trang"), ("XLSX-17", "ngay-gio", ngay_gio, 0, "ngày dài tiếng Việt, tổng giờ quá 24"),
    ("XLSX-18", "faktura-cz", faktura, 0, "hóa đơn tiếng Séc, Kč"), ("XLSX-19", "cong-thuc-mang", cong_thuc_mang, 0, "công thức mảng kiểu cũ"), ("XLSX-20", "vung-co-ten", ten_vung, 0, "tên vùng, tên hằng, tên công thức"), ("XLSX-21", "bang-cau-truc", bang_cau_truc, 1, "bảng có cấu trúc, dòng tổng"),
    ("XLSX-22", "loc-va-nhom", loc_nhom, 0, "bộ lọc đang bật, nhóm hàng, SUBTOTAL"), ("XLSX-23", "ghi-chu-lien-ket", ghi_chu, 0, "ghi chú, trao đổi, liên kết"), ("XLSX-24", "danh-sach-co-anh", anh, 0, "bốn ảnh trong trang tính"), ("XLSX-25", "so-lon-ma-so", so_lon, 1, "căn cước, tài khoản, 15 chữ số"),
    ("XLSX-26", "so-ca-nam", mot_nam, 1, "13 trang, tham chiếu xuyên trang"), ("XLSX-27", "lien-ket-ngoai", lien_ket_ngoai, 0, "lấy giá từ tệp khác"), ("XLSX-28", "do-thi-trong-o", sparkline, 0, "Sparkline"), ("XLSX-29", "ngay-1904", ngay_1904, 0, "hệ ngày 1904"), ("XLSX-30", "chu-nhieu-kieu", chu_nhieu_kieu, 0, "chữ nhiều kiểu trong một ô"),
    ("XLSX-31", "ham-chu", ham_chu, 1, "hàm chữ với tiếng Việt"), ("XLSX-32", "ham-ngay", ham_ngay, 0, "hàm ngày, năm nhuận"), ("XLSX-33", "loan-en", loan, 0, "tài chính, tiếng Anh"), ("XLSX-34", "du-lieu-lon", du_lieu_lon, 1, "20.000 dòng có công thức"),
]
