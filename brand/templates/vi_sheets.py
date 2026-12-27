# SPDX-License-Identifier: AGPL-3.0-only
"""Mẫu bảng tính tiếng Việt. Ô nền vàng nhạt là ô để nhập, ô trắng tự tính. Số liệu trong mẫu chỉ là ví dụ, xóa đi rồi nhập số của mình.

Mẫu có liên quan tới kế toán, tiền lương là mẫu tham khảo; tỷ lệ và mức đóng nằm ở ô nhập để người dùng đặt theo quy định đang áp dụng.
"""
import calendar
import datetime
from decimal import ROUND_HALF_UP, Decimal

from papers.sheets import DAY, WHOLE, Book, F, col, serial
from office import CELL, FREE, GREEN, HEADCELL, INPUT, LINE, NUMBER, PALE, days, numbers, say_money, sheet

D = datetime.date
ROW = 19.5                                                            # dòng nhập liệu cao hơn mặc định cho dễ đọc và dễ viết tay
TITLE, SUB, BOLD = dict(b=1, size=16, color=GREEN, align="center"), dict(i=1, align="center"), dict(b=1)
IN, INN, INP = {**CELL, **FREE}, {**NUMBER, **FREE}, {**CELL, **FREE, "fmt": "0%"}
SUM, LABEL = dict(b=1, border=LINE, fill=PALE, fmt=WHOLE), dict(b=1, border=LINE, fill=PALE, align="right")


STALE = False                                                         # phép thử đặt True: số ghi sẵn đều sai, ứng dụng phải tự tính ra đúng


def book(title):
    return Book(title, font="Times New Roman", size=12, stale=STALE)


def dong(x):
    """Làm tròn tới đồng như hàm ROUND: nửa đồng thì lên."""
    return int(Decimal(x).quantize(Decimal(1), ROUND_HALF_UP))


def top(s, last, title, sub="", r=1):
    s.put(f"A{r}", title, **TITLE)
    s.merge(f"A{r}:{last}{r}")
    s.heights[r] = 27
    if sub:
        s.put(f"A{r + 1}", sub, **SUB)
        s.merge(f"A{r + 1}:{last}{r + 1}")


def company(s, last, right=""):
    s.put("A1", "[TÊN CỬA HÀNG, CÔNG TY]", b=1)
    s.put("A2", "[Địa chỉ]  -  [Điện thoại]  -  [Mã số thuế]", size=11)
    if right:
        s.put(f"{last}1", right, align="right", size=11)


def signs(s, r, *who):
    """who: (cột đầu, cột cuối, chức danh)."""
    for a, b, name in who:
        for i, (t, how) in enumerate(((name, dict(b=1)), ("(Ký, họ tên)", dict(i=1, size=11)))):
            s.put(f"{a}{r + i}", t, align="center", **how)
            if a != b:
                s.merge(f"{a}{r + i}:{b}{r + i}")


def total(s, r, first, last_label, label, cells):
    s.put(f"{first}{r}", label, **LABEL)
    for i in range(ord(first) + 1, ord(last_label) + 1):
        s.put(f"{chr(i)}{r}", None, **LABEL)
    if first != last_label:
        s.merge(f"{first}{r}:{last_label}{r}")
    for ref, v in cells.items():
        s.put(f"{ref}{r}", v, **SUM)


GOODS = [("Máy in A4 hai mặt", "Chiếc", 2, 4850000), ("Mực in chính hãng", "Hộp", 6, 1290000), ("Giấy A4 định lượng 80", "Thùng", 10, 365000), ("Cáp mạng Cat6 dài 5 m", "Sợi", 12, 78500)]


def _goods_table(s, r, rows=12, note=False):
    """Bảng hàng: TT, tên, đơn vị, số lượng, đơn giá, thành tiền. Trả về (dòng cuối, tổng)."""
    s.row(r, ["TT", "Tên hàng, quy cách", "ĐVT", "Số lượng", "Đơn giá", "Thành tiền"] + (["Ghi chú"] if note else []), **HEADCELL)
    s.heights[r] = 24
    amount = 0
    for i in range(1, rows + 1):
        x = r + i
        g = GOODS[i - 1] if i <= len(GOODS) else ("", "", None, None)
        value = dong(Decimal(str(g[2])) * g[3]) if g[2] else ""
        amount += value or 0
        s.row(x, [F(f'IF(B{x}="","",ROW()-{r})', i if g[0] else ""), g[0] or None, g[1] or None, g[2], g[3], F(f'IF(D{x}*E{x}=0,"",ROUND(D{x}*E{x},0))', value)] + ([None] if note else []),
              each=[{**CELL, "align": "center"}, IN, {**IN, "align": "center"}, INN, INN, NUMBER, IN])
        for c_ in ("BCDE" if not g[0] else "") + ("G" if note else ""):
            s.put(f"{c_}{x}", None, **(INN if c_ in "DE" else IN))
        s.heights[x] = ROW
    return r + rows, amount


def bao_gia():
    b = book("Báo giá")
    s = sheet(b, "Báo giá", (6, 38, 9, 11, 15, 18))
    company(s, "F", "Số: [BG-001]")
    top(s, "F", "BẢNG BÁO GIÁ", "Ngày [..] tháng [..] năm 20[..], có hiệu lực trong 15 ngày", 4)
    for r, t in ((7, "Kính gửi:"), (8, "Người liên hệ:"), (9, "Điện thoại, email:")):
        s.put(f"A{r}", t, b=1)
        s.put(f"C{r}", "[Tên khách hàng]" if r == 7 else None, **FREE)
        for c_ in "DEF":
            s.put(f"{c_}{r}", None, **FREE)
        s.merge(f"C{r}:F{r}")
    end, amount = _goods_table(s, 11)
    tax = dong(Decimal(amount) * 8 / 100)
    total(s, end + 1, "A", "E", "Cộng tiền hàng", {"F": F(f"SUM(F12:F{end})", amount)})
    total(s, end + 2, "A", "D", "Thuế giá trị gia tăng", {})
    s.put(f"E{end + 2}", 0.08, **{**INP, "b": 1})
    s.put(f"F{end + 2}", F(f"ROUND(F{end + 1}*E{end + 2},0)", tax), **SUM)
    total(s, end + 3, "A", "E", "TỔNG THANH TOÁN", {"F": F(f"F{end + 1}+F{end + 2}", amount + tax)})
    line, shown = say_money(b, f"'Báo giá'!F{end + 3}", amount + tax)
    s.put(f"A{end + 5}", "Bằng chữ:", b=1, valign="top")
    s.put(f"C{end + 5}", F(line, shown), i=1, wrap=1, valign="top")
    s.merge(f"C{end + 5}:F{end + 5}")
    s.heights[end + 5] = 33
    for i, t in enumerate(("Giá trên đã gồm vận chuyển nội thành.", "Giao hàng trong [..] ngày sau khi đặt. Bảo hành [..] tháng.", "Thanh toán: [..]% khi đặt hàng, phần còn lại khi giao hàng.")):
        s.put(f"A{end + 7 + i}", f"- {t}")
    signs(s, end + 11, ("A", "C", "KHÁCH HÀNG"), ("E", "F", "NGƯỜI BÁO GIÁ"))
    numbers(s, f"D12:E{end}", least="0")
    numbers(s, f"E{end + 2}", least="0", what="tỷ lệ phần trăm")
    return b


def _voucher(title, payer, reason, name, amount, book_name):
    """Phiếu thu, phiếu chi khổ A5 ngang."""
    b = book(book_name)
    s = sheet(b, book_name, (20, 16, 16, 16, 20), turn="landscape", fit=(1, 1), paper=11)
    company(s, "E", "Quyển số: [..]")
    s.put("E2", "Số: [..]", align="right", size=11)
    top(s, "E", title, "Ngày [..] tháng [..] năm 20[..]", 3)
    rows = [(6, payer, name), (7, "Địa chỉ:", "[Địa chỉ]"), (8, reason, "[Nội dung]"), (9, "Số tiền:", amount), (10, "Bằng chữ:", None), (11, "Kèm theo:", "[..] chứng từ gốc")]
    for r, t, v in rows:
        s.put(f"A{r}", t, b=1, **({"valign": "top"} if r == 10 else {}))
        s.heights[r] = ROW
        how = {} if r == 10 else {**FREE, **({"fmt": '#,##0\\ "đồng"', "align": "left", "b": 1} if r == 9 else {})}
        s.put(f"B{r}", v, **how)
        for c_ in "CDE":
            s.put(f"{c_}{r}", None, **how)
        s.merge(f"B{r}:E{r}")
    line, shown = say_money(b, f"'{book_name}'!B9", amount)
    s.put("B10", F(line, shown), i=1, wrap=1, valign="top")
    s.heights[10] = 33
    people = ["Giám đốc", "Kế toán", "Thủ quỹ", "Người lập phiếu", "Người nộp tiền" if "THU" in title else "Người nhận tiền"]
    signs(s, 13, *[(c_, c_, p) for c_, p in zip("ABCDE", people)])
    numbers(s, "B9", least="0", what="số tiền")
    return b


def phieu_thu():
    return _voucher("PHIẾU THU", "Người nộp tiền:", "Lý do nộp:", "[Họ và tên]", 1950000, "Phiếu thu")


def phieu_chi():
    return _voucher("PHIẾU CHI", "Người nhận tiền:", "Lý do chi:", "[Họ và tên]", 3250000, "Phiếu chi")


def _stock_note(title, side, book_name, people):
    b = book(book_name)
    s = sheet(b, book_name, (6, 38, 9, 11, 15, 18, 16))
    company(s, "G", "Số: [..]")
    top(s, "G", title, "Ngày [..] tháng [..] năm 20[..]", 4)
    for r, t in ((7, side), (8, "Theo chứng từ:"), (9, "Kho:")):
        s.put(f"A{r}", t, b=1)
        for c_ in "CDEFG":
            s.put(f"{c_}{r}", None, **FREE)
        s.merge(f"C{r}:G{r}")
    end, amount = _goods_table(s, 11, note=True)
    total(s, end + 1, "A", "C", "Cộng", {"D": F(f"SUM(D12:D{end})", sum(g[2] for g in GOODS)), "E": None, "F": F(f"SUM(F12:F{end})", amount), "G": None})
    line, shown = say_money(b, f"'{book_name}'!F{end + 1}", amount)
    s.put(f"A{end + 3}", "Bằng chữ:", b=1, valign="top")
    s.put(f"C{end + 3}", F(line, shown), i=1, wrap=1, valign="top")
    s.merge(f"C{end + 3}:G{end + 3}")
    s.heights[end + 3] = 33
    signs(s, end + 5, ("A", "B", people[0]), ("C", "D", people[1]), ("E", "E", people[2]), ("F", "G", people[3]))
    numbers(s, f"D12:E{end}", least="0")
    return b


def phieu_nhap():
    return _stock_note("PHIẾU NHẬP KHO", "Người giao hàng:", "Phiếu nhập kho", ("Người lập phiếu", "Người giao", "Thủ kho", "Kế toán"))


def phieu_xuat():
    return _stock_note("PHIẾU XUẤT KHO", "Người nhận hàng:", "Phiếu xuất kho", ("Người lập phiếu", "Người nhận", "Thủ kho", "Kế toán"))


MARKS = ("X", "/", "P", "O", "K")


def cham_cong():
    """Tổng chỉ cộng những ngày có thật trong tháng đang chọn. Chấm ở ngày 31 rồi đổi sang tháng 2 thì dấu đó vẫn còn nhưng không được tính, ô tô đỏ và có lời báo."""
    b = book("Bảng chấm công")
    s = sheet(b, "Chấm công", (5, 24, *[4.3] * 31, 8, 8, 8), turn="landscape", fit=(1, 1), margins=(0.3, 0.3, 0.4, 0.5))
    month, year, last, rows = 1, 2027, 20, "C6:AG20"
    length = calendar.monthrange(year, month)[1]
    top(s, "AJ", "BẢNG CHẤM CÔNG")
    s.put("B2", "Tháng:", b=1, align="right")
    s.put("C2", month, **{**FREE, "b": 1, "align": "center"})
    s.put("F2", "Năm:", b=1, align="right")
    s.put("G2", year, **{**FREE, "b": 1, "align": "center"})
    s.put("J2", "X: đủ công   /: nửa công   P: nghỉ phép   O: ốm   K: nghỉ không lương", i=1, size=11)
    s.put("B3", "Số ngày trong tháng:", align="right", size=11)
    s.put("C3", F("IF(AND(ISNUMBER(C2),ISNUMBER(G2)),IF(AND(C2>=1,C2<=12,C2=INT(C2),G2>=2000,G2<=2199,G2=INT(G2)),DAY(DATE(G2,C2+1,0)),0),0)", length), align="center", size=11)
    s.merge("C2:D2", "G2:H2", "C3:D3", "F3:AJ3")
    s.heights[3] = 18
    # Dấu ở ngày không có trong tháng, và ký hiệu lạ do dán từ nơi khác: cả hai đều không được tính, nên phải nói ra
    lost = f'SUMPRODUCT(($C$4:$AG$4="")*({rows}<>""))'
    odd = f'SUMPRODUCT(($C$4:$AG$4<>"")*({rows}<>"")' + "".join(f'*({rows}<>"{m}")' for m in MARKS) + ")"
    s.put("F3", F(f'IF(C3=0,"Tháng phải từ 1 đến 12, năm phải đủ bốn chữ số. Chưa tính được công.",IF({lost}>0,"Có "&{lost}&" ô chấm ở ngày không có trong tháng này, tô đỏ bên dưới. Các ô đó không được tính, hãy xem lại rồi xóa. ","")&IF({odd}>0,"Có "&{odd}&" ô dùng ký hiệu lạ, không được tính.",""))', ""),
          b=1, color="C00000", size=11)
    s.row(4, ["TT", "Họ và tên"], **HEADCELL)
    s.row(5, [None, None], **HEADCELL)
    s.merge("A4:A5", "B4:B5")
    first = D(year, month, 1)
    names = ["CN", "T2", "T3", "T4", "T5", "T6", "T7"]
    for k in range(31):
        c_, there = col(3 + k), k < length
        s.put(f"{c_}4", F(f'IF({k + 1}<=$C$3,{k + 1},"")', k + 1 if there else ""), **HEADCELL)
        s.put(f"{c_}5", F(f'IF({c_}4="","",CHOOSE(WEEKDAY(DATE($G$2,$C$2,{c_}4)),"CN","T2","T3","T4","T5","T6","T7"))', names[((first + datetime.timedelta(days=k)).weekday() + 1) % 7] if there else ""), **{**HEADCELL, "size": 10})
    for i, t in enumerate(("Công", "Phép", "Ốm")):
        c_ = col(34 + i)
        s.put(f"{c_}4", t, **HEADCELL)
        s.put(f"{c_}5", None, **HEADCELL)
        s.merge(f"{c_}4:{c_}5")
    people = ["Nguyễn Văn An", "Trần Thị Bình"]
    for i in range(1, 16):
        r = 5 + i
        name = people[i - 1] if i <= len(people) else None
        s.put(f"A{r}", F(f'IF(B{r}="","",ROW()-5)', i if name else ""), **{**CELL, "align": "center"})
        s.put(f"B{r}", name, **IN)
        s.heights[r] = 21
        marks = [("X" if (first + datetime.timedelta(days=k)).weekday() != 6 else None) if name and k < 5 else None for k in range(31)]
        for k, m in enumerate(marks):
            s.put(f"{col(3 + k)}{r}", m, **{**IN, "align": "center", "size": 11})
        count = lambda m: f'COUNTIFS($C$4:$AG$4,">0",C{r}:AG{r},"{m}")'  # noqa: E731
        full = sum(m == "X" for m in marks)
        s.put(f"AH{r}", F(f'IF(B{r}="","",{count("X")}+{count("/")}/2)', full if name else ""), **{**CELL, "align": "center", "b": 1})
        s.put(f"AI{r}", F(f'IF(B{r}="","",{count("P")})', 0 if name else ""), **{**CELL, "align": "center"})
        s.put(f"AJ{r}", F(f'IF(B{r}="","",{count("O")})', 0 if name else ""), **{**CELL, "align": "center"})
    s.rule(rows, '<cfRule type="expression"@ stopIfTrue="1"><formula>AND($C$3&gt;0,C$4="",C6&lt;&gt;"")</formula></cfRule>', "expression", dict(color="FFFFFF", fill="C00000", b=1))
    s.rule(f"C4:AG{last}", '<cfRule type="expression"@ stopIfTrue="1"><formula>C$4=""</formula></cfRule>', "expression", dict(color="808080", fill="D9D9D9"))
    s.rule(f"C4:AG{last}", '<cfRule type="expression"@><formula>C$5="CN"</formula></cfRule>', "expression", dict(color="C00000", fill="FDE2E2"))
    # Danh sách chọn của một ngày không có thật chỉ có đúng một dòng nói vì sao, nên gõ X vào đó thì bị từ chối
    n = b.sheet("Ký hiệu", "hidden")
    for i, m in enumerate(MARKS, 1):
        n.put(f"A{i}", m)
    n.put("B1", "tháng này không có ngày đó")
    s.allow(rows, "list", "IF(C$4=\"\",'Ký hiệu'!$B$1,'Ký hiệu'!$A$1:$A$5)", error="Chỉ dùng các ký hiệu X, /, P, O, K, và chỉ ở ngày có trong tháng này")
    s.allow("C2", "whole", "1", "12", op="between", error="Tháng từ 1 đến 12")
    s.allow("G2", "whole", "2000", "2199", op="between", error="Năm phải đủ bốn chữ số, ví dụ 2027")
    s.freeze = "C6"
    signs(s, 22, ("B", "F", "NGƯỜI CHẤM CÔNG"), ("Z", "AJ", "NGƯỜI DUYỆT"))
    return b


def bang_luong():
    b = book("Bảng lương")
    s = sheet(b, "Bảng lương", (5, 23, 14, 9, 14, 13, 14, 13, 13, 14, 13), turn="landscape")
    top(s, "K", "BẢNG THANH TOÁN TIỀN LƯƠNG", "Tháng [..] năm 20[..]")
    for i, (t, v, how) in enumerate((("Công chuẩn trong tháng", 26, {**FREE, "align": "center"}), ("Tỷ lệ đóng bảo hiểm", 0.105, {**FREE, "fmt": "0.0%", "align": "center"}))):
        s.put(f"B{4 + i}", t, b=1)
        s.put(f"C{4 + i}", v, **how)
    s.put("D5", "Phần người lao động đóng; kiểm lại tỷ lệ theo quy định đang áp dụng", i=1, size=11)
    s.row(7, ["TT", "Họ và tên", "Lương tháng", "Ngày công", "Lương theo công", "Phụ cấp", "Tổng thu nhập", "Bảo hiểm", "Tạm ứng", "Thực nhận", "Ký nhận"], **HEADCELL)
    s.heights[7] = 34
    people = [("Nguyễn Văn An", 12000000, 26, 800000, 2000000), ("Trần Thị Bình", 9000000, 24.5, 500000, 0)]
    sums = [0] * 6
    for i in range(1, 16):
        r = 7 + i
        if i <= len(people):
            name, pay, days, more, early = people[i - 1]
            by_days, insure = dong(Decimal(pay) * Decimal(str(days)) / 26), dong(Decimal(pay) * 105 / 1000)
            values = [by_days, by_days + more, insure, by_days + more - insure - early]
            sums = [a + x for a, x in zip(sums, (by_days, more, by_days + more, insure, early, values[3]))]
        else:
            name = pay = days = more = early = None
            values = [""] * 4
        test = lambda f: f'IF($B{r}="","",{f})'  # noqa: E731
        s.row(r, [F(test("ROW()-7"), i if name else ""), name, pay, days, F(test(f"ROUND(C{r}*D{r}/$C$4,0)"), values[0]), more, F(test(f"E{r}+F{r}"), values[1]), F(test(f"ROUND(C{r}*$C$5,0)"), values[2]), early or None, F(test(f"G{r}-H{r}-I{r}"), values[3]), None],
              each=[{**CELL, "align": "center"}, IN, INN, {**IN, "align": "center"}, NUMBER, INN, NUMBER, NUMBER, INN, {**NUMBER, "b": 1}, CELL])
        s.heights[r] = ROW
        for c_, v, how in (("B", name, IN), ("C", pay, INN), ("D", days, {**IN, "align": "center"}), ("F", more, INN), ("I", early or None, INN), ("K", None, CELL)):
            s.put(f"{c_}{r}", v, **how)
    total(s, 23, "A", "D", "Tổng cộng", {c_: F(f"SUM({c_}8:{c_}22)", v) for c_, v in zip("EFGHIJ", sums)} | {"K": None})
    line, shown = say_money(b, "'Bảng lương'!J23", sums[5])
    s.put("A25", "Tổng thực nhận bằng chữ:", b=1)
    s.put("D25", F(line, shown), i=1)
    signs(s, 27, ("A", "C", "NGƯỜI LẬP"), ("E", "G", "KẾ TOÁN"), ("I", "K", "GIÁM ĐỐC"))
    s.freeze = "C8"
    s.page["titles"] = "$7:$7"
    numbers(s, "C4", least="1", what="số ngày")
    numbers(s, "C5", least="0", what="tỷ lệ phần trăm")
    numbers(s, "C8:D22", "F8:F22", "I8:I22", least="0")
    return b


def so_quy():
    b = book("Sổ quỹ tiền mặt")
    s = sheet(b, "Sổ quỹ", (12, 12, 40, 16, 16, 17, 18), titles="$6:$6")
    company(s, "G")
    top(s, "G", "SỔ QUỸ TIỀN MẶT", r=3)
    s.put("C4", "Số dư đầu kỳ:", b=1, align="right")
    s.put("D4", 5000000, **{**INN, "b": 1})
    s.put("E4", "Tồn quỹ hiện nay:", b=1, align="right")
    s.merge("E4:F4")
    s.row(6, ["Ngày", "Số phiếu", "Nội dung", "Thu", "Chi", "Tồn quỹ", "Ghi chú"], **HEADCELL)
    s.heights[6] = 22
    lines = [(D(2027, 1, 2), "PT001", "Thu tiền bán hàng", 3500000, None), (D(2027, 1, 3), "PC001", "Mua văn phòng phẩm", None, 420000), (D(2027, 1, 5), "PC002", "Trả tiền điện, nước", None, 1180000)]
    left, last = 5000000, 206
    for i in range(200):
        r = 7 + i
        x = lines[i] if i < len(lines) else (None,) * 5
        left += (x[3] or 0) - (x[4] or 0)
        s.row(r, [None] * 7)
        for c_, v, how in zip("ABCDE", x, ({**IN, "fmt": DAY, "align": "center"}, {**IN, "align": "center"}, IN, INN, INN)):
            s.put(f"{c_}{r}", v, **how)
        s.put(f"F{r}", F(f'IF(AND(D{r}="",E{r}=""),"",$D$4+SUM(D$7:D{r})-SUM(E$7:E{r}))', left if x[0] else ""), **{**NUMBER, "b": 1})
        s.put(f"G{r}", None, **IN)
        s.heights[r] = ROW
    s.put("G4", F(f"D4+SUM(D7:D{last})-SUM(E7:E{last})", left), **SUM)
    total(s, last + 1, "A", "C", "Cộng phát sinh", {"D": F(f"SUM(D7:D{last})", 3500000), "E": F(f"SUM(E7:E{last})", 1600000), "F": None, "G": None})
    s.rule(f"F7:F{last}", '<cfRule type="cellIs"@ operator="lessThan"><formula>0</formula></cfRule>', "cellIs", dict(color="C00000", fill="FDE2E2"))
    s.freeze = "A7"
    days(s, f"A7:A{last}")
    numbers(s, "D4")
    numbers(s, f"D7:E{last}", least="0")
    return b


def cong_no():
    b = book("Theo dõi công nợ")
    s = sheet(b, "Công nợ", (6, 30, 16, 16, 14, 14, 14, 18), turn="landscape", titles="$5:$5")
    top(s, "H", "THEO DÕI CÔNG NỢ PHẢI THU")
    s.put("B3", "Tính đến ngày:", b=1, align="right")
    s.put("C3", D(2027, 1, 31), **{**FREE, "fmt": DAY, "align": "center", "b": 1})
    s.put("D3", "Muốn luôn lấy ngày hôm nay thì gõ =TODAY() vào ô này", i=1, size=11)
    s.row(5, ["TT", "Khách hàng", "Số phải thu", "Đã trả", "Còn nợ", "Hạn trả", "Quá hạn (ngày)", "Tình trạng"], **HEADCELL)
    s.heights[5] = 34
    rows = [("Cửa hàng Bình Minh", 18500000, 10000000, D(2027, 1, 15)), ("Công ty Thử Nghiệm", 42000000, None, D(2027, 2, 10)), ("Anh Tám, chợ Lớn", 3600000, 3600000, D(2027, 1, 20))]
    now, left = D(2027, 1, 31), 0
    for i in range(1, 101):
        r = 5 + i
        name, owe, paid, due = rows[i - 1] if i <= len(rows) else (None,) * 4
        rest = owe - (paid or 0) if name else ""
        late = max(0, (now - due).days) if name and rest else 0 if name else ""
        left += rest or 0
        state = "" if not name else "Đã trả đủ" if rest <= 0 else "Quá hạn" if late else "Trong hạn"
        s.heights[r] = ROW
        test = lambda f: f'IF(B{r}="","",{f})'  # noqa: E731
        for c_, v, how in (("A", F(test("ROW()-5"), i if name else ""), {**CELL, "align": "center"}), ("B", name, IN), ("C", owe, INN), ("D", paid, INN), ("E", F(test(f"C{r}-D{r}"), rest), {**NUMBER, "b": 1}), ("F", due, {**IN, "fmt": DAY, "align": "center"}),
                           ("G", F(test(f'IF(OR(E{r}<=0,F{r}=""),0,MAX(0,$C$3-F{r}))'), late), {**CELL, "align": "center"}), ("H", F(test(f'IF(E{r}<=0,"Đã trả đủ",IF(F{r}="","Chưa ghi hạn",IF(G{r}>0,"Quá hạn","Trong hạn")))'), state), {**CELL, "align": "center"})):
            s.put(f"{c_}{r}", v, **how)
    total(s, 106, "A", "B", "Tổng cộng", {"C": F("SUM(C6:C105)", sum(x[1] for x in rows)), "D": F("SUM(D6:D105)", sum(x[2] or 0 for x in rows)), "E": F("SUM(E6:E105)", left), "F": None, "G": None, "H": None})
    s.rule("A6:H105", '<cfRule type="expression"@><formula>$H6="Quá hạn"</formula></cfRule>', "expression", dict(color="C00000", fill="FDE2E2"))
    s.rule("A6:H105", '<cfRule type="expression"@><formula>$H6="Đã trả đủ"</formula></cfRule>', "expression", dict(color="5F6B66"))
    s.rule("A6:H105", '<cfRule type="expression"@><formula>$H6="Chưa ghi hạn"</formula></cfRule>', "expression", dict(color="7A5B00", fill="FFF2CC"))
    days(s, "C3", "F6:F105")
    numbers(s, "C6:D105")
    s.freeze = "C6"
    return b


def ban_hang():
    b = book("Bán hàng và tồn kho")
    t = sheet(b, "Tồn kho", (12, 32, 9, 13, 13, 11, 11, 11, 11, 15), turn="landscape", titles="$4:$4")
    n, x = sheet(b, "Nhập hàng", (12, 12, 32, 11, 14, 16), titles="$3:$3"), sheet(b, "Bán hàng", (12, 12, 32, 11, 14, 16, 22), titles="$3:$3")
    goods = [("SP001", "Cà phê rang xay 500 g", "Gói", 95000, 135000, 20), ("SP002", "Trà sen hộp 100 g", "Hộp", 70000, 110000, 15), ("SP003", "Đường phèn 1 kg", "Kg", 28000, 38000, 30)]
    bought, sold = [(D(2027, 1, 2), "SP001", 40, 95000), (D(2027, 1, 2), "SP003", 50, 28000)], [(D(2027, 1, 4), "SP001", 6, 135000), (D(2027, 1, 5), "SP002", 9, 110000), (D(2027, 1, 5), "SP001", 45, 132000)]
    top(t, "J", "HÀNG TỒN KHO", "Khai mã hàng ở đây một lần. Nhập và bán ghi ở hai trang bên, tồn kho tự tính")
    t.row(4, ["Mã hàng", "Tên hàng", "ĐVT", "Giá nhập", "Giá bán", "Tồn đầu", "Đã nhập", "Đã bán", "Còn lại", "Giá trị tồn"], **HEADCELL)
    t.heights[4] = 24
    price = {g[0]: g for g in goods}
    worth = 0
    for i in range(200):
        r = 5 + i
        g = goods[i] if i < len(goods) else (None,) * 6
        come, gone = sum(q for _, k, q, _ in bought if k == g[0]) if g[0] else "", sum(q for _, k, q, _ in sold if k == g[0]) if g[0] else ""
        left = g[5] + come - gone if g[0] else ""
        worth += left * g[3] if g[0] else 0
        test = lambda f: f'IF($A{r}="","",{f})'  # noqa: E731
        for c_, v, how in zip("ABCDEF", g, ({**IN, "fmt": "@"}, IN, {**IN, "align": "center"}, INN, INN, INN)):
            t.put(f"{c_}{r}", v, **how)
        for c_, f_, v, how in (("G", f"SUMPRODUCT(--('Nhập hàng'!$B$4:$B$503=$A{r}),'Nhập hàng'!$D$4:$D$503)", come, NUMBER), ("H", f"SUMPRODUCT(--('Bán hàng'!$B$4:$B$1003=$A{r}),'Bán hàng'!$D$4:$D$1003)", gone, NUMBER),
                               ("I", f"F{r}+G{r}-H{r}", left, {**NUMBER, "b": 1}), ("J", f"ROUND(I{r}*D{r},0)", left * g[3] if g[0] else "", NUMBER)):
            t.put(f"{c_}{r}", F(test(f_), v), **how)
    total(t, 205, "A", "I", "Tổng giá trị tồn", {"J": F("SUM(J5:J204)", worth)})
    t.rule("I5:I204", '<cfRule type="expression"@><formula>AND($A5&lt;&gt;"",$I5&lt;=5)</formula></cfRule>', "expression", dict(color="C00000", fill="FDE2E2"))
    # Một mã khai hai lần thì cả hai dòng cùng nhận số nhập và bán, tổng thành gấp đôi
    t.rule("A5:B204", '<cfRule type="expression"@><formula>AND($A5&lt;&gt;"",SUMPRODUCT(--($A$5:$A$204=$A5))&gt;1)</formula></cfRule>', "expression", dict(color="FFFFFF", fill="C00000", b=1))
    t.allow("A5:A204", "custom", "SUMPRODUCT(--($A$5:$A$204=$A5))=1", error="Mã này đã có ở dòng khác. Mỗi mã chỉ khai một lần")
    numbers(t, "D5:E204", least="0")
    numbers(t, "F5:F204")
    t.freeze = "C5"
    for s, title, rows, last, want in ((n, "NHẬP HÀNG", bought, 503, 3), (x, "BÁN HÀNG", sold, 1003, 4)):
        end = "G" if s is x else "F"
        top(s, end, title)
        s.row(3, ["Ngày", "Mã hàng", "Tên hàng", "Số lượng", "Đơn giá", "Thành tiền"] + (["Khách hàng"] if s is x else []), **HEADCELL)
        money = 0
        for i in range(last - 3):
            r = 4 + i
            day, code, q, p = rows[i] if i < len(rows) else (None,) * 4
            money += q * p if code else 0
            for c_, v, how in (("A", day, {**IN, "fmt": DAY, "align": "center"}), ("B", code, {**IN, "fmt": "@"}), ("C", F(f"""IF(B{r}="","",IFERROR(VLOOKUP(B{r},'Tồn kho'!$A$5:$E$204,2,FALSE),"Chưa có mã này"))""", price[code][1] if code else ""), CELL), ("D", q, INN),
                               ("E", p, INN), ("F", F(f'IF(B{r}="","",ROUND(D{r}*E{r},0))', q * p if code else ""), NUMBER)):
                s.put(f"{c_}{r}", v, **how)
            if s is x:
                s.put(f"G{r}", None, **IN)
        total(s, last + 1, "A", "E", "Tổng cộng", {"F": F(f"SUM(F4:F{last})", money)} | ({"G": None} if s is x else {}))
        s.allow(f"B4:B{last}", "list", "'Tồn kho'!$A$5:$A$204", error="Mã này chưa có ở trang Tồn kho")
        days(s, f"A4:A{last}")
        numbers(s, f"D4:E{last}")
        s.freeze = "A4"
        del want
    return b


def thu_chi_gia_dinh():
    b = book("Thu chi gia đình")
    s = sheet(b, "Cả năm", (26, *[11.5] * 12, 14), turn="landscape", fit=(1, 1))
    top(s, "N", "THU CHI GIA ĐÌNH NĂM 20[..]")
    s.row(3, ["Khoản", *[f"Tháng {i}" for i in range(1, 13)], "Cả năm"], **HEADCELL)
    s.heights[3] = 22
    example = {"Lương chồng": 15000000, "Lương vợ": 13000000, "Ăn uống": 7000000, "Điện, nước, mạng": 1600000, "Học phí": 3500000, "Xăng xe, đi lại": 1200000}

    def part(r, title, names):
        s.row(r, [title, *[None] * 13], b=1, fill=PALE, border=LINE)
        for i, name in enumerate(names, 1):
            v = example.get(name)
            s.put(f"A{r + i}", name, **IN)
            s.heights[r + i] = ROW
            for k in range(12):
                s.put(f"{col(2 + k)}{r + i}", v if not k else None, **INN)
            s.put(f"N{r + i}", F(f"SUM(B{r + i}:M{r + i})", v or 0), **{**NUMBER, "b": 1})
        end, first = r + len(names) + 1, sum(example.get(x, 0) for x in names)
        s.put(f"A{end}", f"Cộng {title.lower()}", **{**SUM, "align": "right"})
        for k in range(13):
            c_ = col(2 + k)
            s.put(f"{c_}{end}", F(f"SUM({c_}{r + 1}:{c_}{end - 1})", first if k in (0, 12) else 0), **SUM)
        return end, first
    a, income = part(4, "Thu", ("Lương chồng", "Lương vợ", "Thu khác"))
    z, spent = part(a + 1, "Chi", ("Ăn uống", "Điện, nước, mạng", "Học phí", "Xăng xe, đi lại", "Thuốc men, khám bệnh", "Hiếu hỉ, quà biếu", "Mua sắm", "Trả nợ", "Chi khác"))
    s.put(f"A{z + 1}", "Còn lại", b=1, border=LINE, fill=GREEN, color="FFFFFF", align="right")
    for k in range(13):
        c_ = col(2 + k)
        s.put(f"{c_}{z + 1}", F(f"{c_}{a}-{c_}{z}", income - spent if k in (0, 12) else 0), b=1, border=LINE, fill=GREEN, color="FFFFFF", fmt=WHOLE)
    s.rule(f"B{z + 1}:N{z + 1}", '<cfRule type="cellIs"@ operator="lessThan"><formula>0</formula></cfRule>', "cellIs", dict(color="FFFFFF", fill="C00000"))
    numbers(s, f"B5:M{a - 1}", f"B{a + 2}:M{z - 1}")
    s.freeze = "B4"
    return b


def tien_do():
    b = book("Kế hoạch công việc")
    s = sheet(b, "Công việc", (5, 40, 20, 13, 13, 11, 13, 24), turn="landscape", titles="$5:$5")
    top(s, "H", "KẾ HOẠCH VÀ TIẾN ĐỘ CÔNG VIỆC")
    s.put("B3", "Ngày kiểm tra:", b=1, align="right")
    s.put("C3", D(2027, 1, 15), **{**FREE, "fmt": DAY, "align": "center", "b": 1})
    s.put("E3", "Hoàn thành chung:", b=1, align="right")
    s.merge("D3:E3")
    s.put("D3", "Hoàn thành chung:", b=1, align="right")
    s.row(5, ["TT", "Việc cần làm", "Người làm", "Bắt đầu", "Hạn xong", "Đã làm", "Tình trạng", "Ghi chú"], **HEADCELL)
    s.heights[5] = 22
    rows = [("Khảo sát, lập kế hoạch", "Nguyễn Văn An", D(2027, 1, 4), D(2027, 1, 8), 1.0), ("Chuẩn bị vật tư", "Trần Thị Bình", D(2027, 1, 8), D(2027, 1, 13), 0.7), ("Thi công, lắp đặt", "Tổ kỹ thuật", D(2027, 1, 14), D(2027, 1, 29), 0.1)]
    now = D(2027, 1, 15)
    for i in range(1, 61):
        r = 5 + i
        name, who, start, due, done = rows[i - 1] if i <= len(rows) else (None,) * 5
        state = "" if not name else "Xong" if done >= 1 else "Trễ hạn" if due < now else "Chưa tới" if start > now else "Đang làm"
        s.heights[r] = ROW
        for c_, v, how in (("A", F(f'IF(B{r}="","",ROW()-5)', i if name else ""), {**CELL, "align": "center"}), ("B", name, IN), ("C", who, IN), ("D", start, {**IN, "fmt": DAY, "align": "center"}), ("E", due, {**IN, "fmt": DAY, "align": "center"}),
                           ("F", done, {**INP, "align": "center"}), ("G", F(f'IF(B{r}="","",IF(F{r}>=1,"Xong",IF(AND(E{r}<>"",E{r}<$C$3),"Trễ hạn",IF(D{r}>$C$3,"Chưa tới","Đang làm"))))', state), {**CELL, "align": "center"}), ("H", None, IN)):
            s.put(f"{c_}{r}", v, **how)
    s.put("F3", F('IF(SUMPRODUCT(--(B6:B65<>""))=0,0,SUMPRODUCT(--(B6:B65<>""),F6:F65)/SUMPRODUCT(--(B6:B65<>"")))', 0.6), b=1, fmt="0%", border=LINE, fill=PALE, align="center")
    for text_, look in (("Xong", dict(color="0B5A4C", fill="DDF1EA")), ("Trễ hạn", dict(color="C00000", fill="FDE2E2")), ("Đang làm", dict(color="7A5B00", fill="FFF2CC"))):
        s.rule("G6:G65", f'<cfRule type="cellIs"@ operator="equal"><formula>"{text_}"</formula></cfRule>', "cellIs", look)
    s.allow("F6:F65", "decimal", "0", "1", op="between", error="Nhập từ 0% đến 100%")
    days(s, "C3", "D6:E65")
    s.freeze = "C6"
    return b


SHEETS = [
    ("vi-bao-gia", "kinh doanh", "Báo giá", bao_gia), ("vi-phieu-thu", "kế toán", "Phiếu thu", phieu_thu), ("vi-phieu-chi", "kế toán", "Phiếu chi", phieu_chi), ("vi-phieu-nhap-kho", "kho", "Phiếu nhập kho", phieu_nhap),
    ("vi-phieu-xuat-kho", "kho", "Phiếu xuất kho", phieu_xuat), ("vi-ban-hang-ton-kho", "kho", "Bán hàng và tồn kho", ban_hang), ("vi-so-quy", "kế toán", "Sổ quỹ tiền mặt", so_quy), ("vi-cong-no", "kế toán", "Theo dõi công nợ", cong_no),
    ("vi-cham-cong", "nhân sự", "Bảng chấm công", cham_cong), ("vi-bang-luong", "nhân sự", "Bảng lương", bang_luong), ("vi-ke-hoach-cong-viec", "công việc", "Kế hoạch công việc", tien_do), ("vi-thu-chi-gia-dinh", "gia đình", "Thu chi gia đình", thu_chi_gia_dinh),
]
