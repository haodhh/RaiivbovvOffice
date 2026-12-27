# SPDX-License-Identifier: AGPL-3.0-only
"""Người dùng sửa số trong mẫu bảng tính thì mọi ô tính phải ra đúng theo dữ liệu mới.

Mỗi mẫu có một mô hình riêng viết từ quy tắc nghiệp vụ, không dùng lại công thức hay phép tính của tệp mẫu. Mỗi kịch bản là một
chuỗi bước sửa; sau từng bước, mô hình cho biết giá trị của mọi ô tính. Ô nào đổi mà không nằm trong đó thì cũng là sai.

Các kiểu sửa: ["type", trang, ô, giá trị] gõ như người dùng · ["refused", ...] gõ nhưng ứng dụng phải từ chối ·
["paste", ...] ghi thẳng như dán từ nơi khác, không qua kiểm tra nhập · ["clear", trang, vùng] phím Delete.
"""
import calendar
import datetime
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "brand" / "templates"), str(ROOT / "tests" / "compat")]
from office import words  # noqa: E402  # có bài kiểm riêng trong test_templates.py

D = datetime.date


def dong(x):
    return int(Decimal(str(x)).quantize(Decimal(1), ROUND_HALF_UP))


def letters(n):
    out = ""
    while n:
        n, r = divmod(n - 1, 26)
        out = chr(65 + r) + out
    return out


def day(d):
    return {"date": d.isoformat()}


class Case:
    """Một kịch bản: dữ liệu đang có, các bước đã sửa, đáp án sau từng bước."""

    def __init__(self, key, about, free=()):
        self.key, self.about, self.free, self.steps = key, about, list(free), []

    def step(self, about, *do):
        self.steps.append({"about": about, "do": [list(x) for x in do], "want": self.cells()})


class Timesheet(Case):
    sheet = "Chấm công"

    def __init__(self):
        super().__init__("vi-cham-cong", "đổi tháng khi đã chấm ngày 29, 30, 31")
        self.month, self.year, self.names, self.marks = 1, 2027, {6: "Nguyễn Văn An", 7: "Trần Thị Bình"}, {}
        s, me = self.sheet, self

        def mark(row, d, m, how="type"):
            if how != "refused":
                me.marks[row, d] = m
            return how, s, f"{letters(2 + d)}{row}", m
        self.step("xóa hết dấu của mẫu", ("clear", s, "C6:AG7"))
        self.step("chấm X ngày 29, P ngày 30, O ngày 31 ở tháng 1", mark(6, 29, "X"), mark(6, 30, "P"), mark(6, 31, "O"))
        self.step("người thứ hai làm nửa công ngày 3, 4 và 31", mark(7, 3, "/"), mark(7, 4, "/"), mark(7, 31, "/"))
        self.month = 2
        self.step("đổi sang tháng 2 năm 2027", ("type", s, "C2", 2))
        self.step("ngày 30 tháng 2 không nhận thêm dấu nào", mark(7, 30, "X", "refused"))
        self.year = 2028
        self.step("tháng 2 năm nhuận 2028", ("type", s, "G2", 2028))
        self.month, self.year = 1, 2027
        self.step("về lại tháng 1 năm 2027, không mất dấu nào", ("type", s, "C2", 1), ("type", s, "G2", 2027))
        self.step("dòng chưa có tên thì chưa tính", mark(8, 5, "X"), mark(8, 6, "/"))
        self.names[8] = "Lê Văn Cường"
        self.step("ghi tên vào dòng đó", ("type", s, "B8", "Lê Văn Cường"))
        self.step("tháng 13 bị từ chối", ("refused", s, "C2", 13))
        self.month = 13
        self.step("dán số 13 vào ô tháng: không tính bừa", ("paste", s, "C2", 13))
        self.month, self.year = 4, 27
        self.step("năm ghi hai chữ số", ("paste", s, "C2", 4), ("paste", s, "G2", 27))
        self.year = 2027
        self.step("tháng 4 năm 2027", ("type", s, "G2", 2027))
        self.step("ký hiệu lạ dán từ nơi khác thì báo", mark(8, 7, "V", "paste"))
        del self.marks[8, 7]
        self.step("xóa ký hiệu lạ", ("clear", s, "I8"))

    def cells(self):
        ok = self.month in range(1, 13) and self.year in range(2000, 2200)
        last = calendar.monthrange(self.year, self.month)[1] if ok else 0
        out = {"C3": last}
        for d in range(1, 32):
            c = letters(2 + d)
            out[f"{c}4"] = d if d <= last else ""
            out[f"{c}5"] = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"][D(self.year, self.month, d).weekday()] if d <= last else ""
        lost = sum(d > last for _, d in self.marks)
        odd = sum(d <= last and m not in "X/POK" for (_, d), m in self.marks.items())
        out["F3"] = "Tháng phải từ 1 đến 12, năm phải đủ bốn chữ số. Chưa tính được công." if not ok else \
            (f"Có {lost} ô chấm ở ngày không có trong tháng này, tô đỏ bên dưới. Các ô đó không được tính, hãy xem lại rồi xóa. " if lost else "") + (f"Có {odd} ô dùng ký hiệu lạ, không được tính." if odd else "")
        for row in range(6, 21):
            mine = [m for (r, d), m in self.marks.items() if r == row and d <= last]
            named = row in self.names
            out[f"A{row}"] = row - 5 if named else ""
            out[f"AH{row}"] = mine.count("X") + mine.count("/") / 2 if named else ""
            out[f"AI{row}"] = mine.count("P") if named else ""
            out[f"AJ{row}"] = mine.count("O") if named else ""
        return {self.sheet: out}


class Goods(Case):
    """Báo giá, phiếu nhập, phiếu xuất: cùng một bảng hàng từ dòng 12 đến 23."""

    def __init__(self, key, sheet, taxed):
        super().__init__(key, "sửa số lượng, đơn giá, thêm và bớt dòng hàng", free=["Đọc số"])
        self.sheet, self.taxed, self.tax = sheet, taxed, Decimal("0.08")
        self.rows = {12: ["Máy in A4 hai mặt", 2, 4850000], 13: ["Mực in chính hãng", 6, 1290000], 14: ["Giấy A4 định lượng 80", 10, 365000], 15: ["Cáp mạng Cat6 dài 5 m", 12, 78500]}
        s = sheet
        self.rows[12][1] = 3
        self.step("đổi số lượng dòng đầu", ("type", s, "D12", 3))
        self.rows[13][1] = None
        self.step("xóa số lượng của một dòng ở giữa", ("clear", s, "D13"))
        self.rows[23] = ["Vải cắt theo mét", 2.5, 333333]
        self.step("ghi vào dòng cuối bảng, số lượng lẻ", ("type", s, "B23", "Vải cắt theo mét"), ("type", s, "D23", 2.5), ("type", s, "E23", 333333))
        if taxed:
            self.tax = Decimal("0.1")
            self.step("đổi thuế sang 10%", ("type", s, "E25", {"percent": 10}))
        self.rows[12][2] = 987654321
        self.step("đơn giá gần một tỷ", ("type", s, "E12", 987654321))
        self.step("số lượng viết kèm chữ bị từ chối", ("refused", s, "D14", "10 thùng"))

    def cells(self):
        out, total, count = {}, 0, Decimal(0)
        for r in range(12, 24):
            name, n, price = self.rows.get(r, (None, None, None))
            amount = dong(Decimal(str(n)) * price) if n and price else ""
            out[f"A{r}"], out[f"F{r}"] = r - 11 if name else "", amount
            total += amount or 0
            count += Decimal(str(n or 0))
        out["F24"] = total
        if self.taxed:
            tax = dong(total * self.tax)
            out |= {"F25": tax, "F26": total + tax, "C28": words(total + tax)}
        else:
            out |= {"D24": float(count), "C26": words(total)}
        return {self.sheet: out}


class Voucher(Case):
    def __init__(self, key, sheet):
        super().__init__(key, "đổi số tiền, chữ đổi theo", free=["Đọc số"])
        self.sheet = sheet
        for self.amount in (0, 1005000, 12500000, 999999999999, 1000000000001, 1000000000000000):
            self.step(f"số tiền {self.amount}", ("type", sheet, "B9", self.amount))
        self.step("số âm bị từ chối", ("refused", sheet, "B9", -5))

    def cells(self):
        return {self.sheet: {"B10": words(self.amount)}}


class Cash(Case):
    sheet = "Sổ quỹ"

    def __init__(self):
        super().__init__("vi-so-quy", "ghi thêm dòng, bỏ cách dòng, đổi số dư đầu kỳ")
        self.start, self.rows = 5000000, {7: (3500000, 0), 8: (0, 420000), 9: (0, 1180000)}
        s = self.sheet
        self.rows[12] = (1000000, 0)
        self.step("ghi khoản thu cách hai dòng trống", ("type", s, "A12", day(D(2027, 1, 9))), ("type", s, "D12", 1000000))
        self.rows[13] = (0, 9250000)
        self.step("khoản chi làm quỹ âm", ("type", s, "E13", 9250000))
        self.start = 8000000
        self.step("đổi số dư đầu kỳ", ("type", s, "D4", 8000000))
        self.rows[206] = (50000, 0)
        self.step("ghi vào dòng cuối của sổ", ("type", s, "D206", 50000))
        self.step("số tiền viết kèm chữ bị từ chối", ("refused", s, "D14", "3 triệu"))
        self.step("ngày viết sai dạng bị từ chối", ("refused", s, "A14", "mùng 5 tháng 1"))

    def cells(self):
        left, out = self.start, {}
        for r in range(7, 207):
            come, gone = self.rows.get(r, (0, 0))
            left += come - gone
            out[f"F{r}"] = left if r in self.rows else ""
        come, gone = (sum(x[i] for x in self.rows.values()) for i in (0, 1))
        return {self.sheet: {**out, "G4": left, "D207": come, "E207": gone}}


class Debts(Case):
    sheet = "Công nợ"

    def __init__(self):
        super().__init__("vi-cong-no", "chưa ghi hạn, trả dư, đổi ngày tính")
        self.now = D(2027, 1, 31)
        self.rows = {6: ["Cửa hàng Bình Minh", 18500000, 10000000, D(2027, 1, 15)], 7: ["Công ty Thử Nghiệm", 42000000, 0, D(2027, 2, 10)], 8: ["Anh Tám, chợ Lớn", 3600000, 3600000, D(2027, 1, 20)]}
        s = self.sheet
        self.rows[9] = ["Khách mới", 5000000, 0, None]
        self.step("khách mới, chưa ghi hạn trả: không phải là quá hạn", ("type", s, "B9", "Khách mới"), ("type", s, "C9", 5000000))
        self.rows[6][2] = 20000000
        self.step("trả dư", ("type", s, "D6", 20000000))
        self.now = D(2027, 2, 15)
        self.step("tính đến ngày 15/02/2027", ("type", s, "C3", day(self.now)))
        self.rows[9][3] = self.now
        self.step("hạn trả đúng ngày tính", ("type", s, "F9", day(self.now)))
        self.rows[8][2] = 0
        self.step("bỏ số đã trả của một khách", ("clear", s, "D8"))

    def cells(self):
        out = {}
        for r in range(6, 106):
            name, owe, paid, due = self.rows.get(r, (None, 0, 0, None))
            rest = owe - paid
            late = max(0, (self.now - due).days) if due and rest > 0 else 0
            state = "Đã trả đủ" if rest <= 0 else "Chưa ghi hạn" if not due else "Quá hạn" if late else "Trong hạn"
            out |= {f"A{r}": r - 5, f"E{r}": rest, f"G{r}": late, f"H{r}": state} if name else {f"{c}{r}": "" for c in "AEGH"}
        rows = self.rows.values()
        return {self.sheet: {**out, "C106": sum(x[1] for x in rows), "D106": sum(x[2] for x in rows), "E106": sum(x[1] - x[2] for x in rows)}}


class Pay(Case):
    sheet = "Bảng lương"

    def __init__(self):
        super().__init__("vi-bang-luong", "đổi công chuẩn, tỷ lệ, thêm và bớt người", free=["Đọc số"])
        self.standard, self.rate = 26, Decimal("0.105")
        self.rows = {8: ["Nguyễn Văn An", 12000000, 26, 800000, 2000000], 9: ["Trần Thị Bình", 9000000, 24.5, 500000, 0]}
        s = self.sheet
        self.standard = 27
        self.step("tháng có 27 công chuẩn", ("type", s, "C4", 27))
        self.rows[8][2] = 25.5
        self.step("một người nghỉ một ngày rưỡi", ("type", s, "D8", 25.5))
        self.rate = Decimal("0.08")
        self.step("đổi tỷ lệ bảo hiểm", ("type", s, "C5", {"percent": 8}))
        self.rows[22] = ["Lê Văn Cường", 7777777, 13, 0, 0]
        self.step("thêm người ở dòng cuối, tiền chia lẻ", ("type", s, "B22", "Lê Văn Cường"), ("type", s, "C22", 7777777), ("type", s, "D22", 13))
        self.rows[9][0] = None
        self.step("xóa tên một người: người đó không còn trong tổng", ("clear", s, "B9"))
        self.rows[8][4] = 15000000
        self.step("tạm ứng nhiều hơn lương", ("type", s, "I8", 15000000))

    def cells(self):
        out, sums = {}, dict.fromkeys("EFGHIJ", 0)
        for r in range(8, 23):
            name, pay, days, more, early = self.rows.get(r, (None, 0, 0, 0, 0))
            # Phụ cấp và tạm ứng là ô nhập nên vẫn vào tổng cột dù dòng đó không có tên
            sums["F"] += more
            sums["I"] += early
            if not name:
                out |= {f"{c}{r}": "" for c in "AEGHJ"}
                continue
            by_days, insure = dong(Decimal(pay) * Decimal(str(days)) / self.standard), dong(pay * self.rate)
            row = {"E": by_days, "G": by_days + more, "H": insure, "J": by_days + more - insure - early}
            out |= {f"A{r}": r - 7, **{f"{c}{r}": v for c, v in row.items()}}
            for c, v in row.items():
                sums[c] += v
        return {self.sheet: {**out, **{f"{c}23": v for c, v in sums.items()}, "D25": words(sums["J"])}}


class Plan(Case):
    sheet = "Công việc"

    def __init__(self):
        super().__init__("vi-ke-hoach-cong-viec", "việc chưa ghi phần trăm, chưa ghi hạn, đổi ngày kiểm tra")
        self.now = D(2027, 1, 15)
        self.rows = {6: ["Khảo sát, lập kế hoạch", D(2027, 1, 4), D(2027, 1, 8), 1.0], 7: ["Chuẩn bị vật tư", D(2027, 1, 8), D(2027, 1, 13), 0.7], 8: ["Thi công, lắp đặt", D(2027, 1, 14), D(2027, 1, 29), 0.1]}
        s = self.sheet
        self.rows[9] = ["Nghiệm thu", None, None, 0]
        self.step("việc mới chưa ghi gì thêm: tính là 0%, chưa trễ", ("type", s, "B9", "Nghiệm thu"))
        self.rows[7][3] = 1.0
        self.step("một việc xong", ("type", s, "F7", {"percent": 100}))
        self.now = D(2027, 2, 1)
        self.step("kiểm tra ngày 01/02/2027", ("type", s, "C3", day(self.now)))
        self.rows[9][1] = D(2027, 2, 5)
        self.step("ghi ngày bắt đầu sau ngày kiểm tra", ("type", s, "D9", day(D(2027, 2, 5))))
        self.step("phần trăm quá 100 bị từ chối", ("refused", s, "F8", {"percent": 150}))

    def cells(self):
        out, done = {}, [x[3] for x in self.rows.values()]
        for r in range(6, 66):
            name, start, due, part = self.rows.get(r, (None,) * 4)
            out[f"A{r}"] = r - 5 if name else ""
            out[f"G{r}"] = "" if not name else "Xong" if part >= 1 else "Trễ hạn" if due and due < self.now else "Chưa tới" if start and start > self.now else "Đang làm"
        return {self.sheet: {**out, "F3": sum(done) / len(done)}}


class Shop(Case):
    def __init__(self):
        super().__init__("vi-ban-hang-ton-kho", "mã có số 0 ở đầu, mã vạch dài, mã trùng")
        self.goods = {5: ["SP001", "Cà phê rang xay 500 g", 95000, 20], 6: ["SP002", "Trà sen hộp 100 g", 70000, 15], 7: ["SP003", "Đường phèn 1 kg", 28000, 30]}
        self.bought = {4: ["SP001", 40, 95000], 5: ["SP003", 50, 28000]}
        self.sold = {4: ["SP001", 6, 135000], 5: ["SP002", 9, 110000], 6: ["SP001", 45, 132000]}
        t, n, x = "Tồn kho", "Nhập hàng", "Bán hàng"

        def goods(row, code, name, price, start):
            self.goods[row] = [code, name, price, start]
            return [("type", t, f"A{row}", code), ("type", t, f"B{row}", name), ("type", t, f"D{row}", price), ("type", t, f"F{row}", start)]

        def line(sheet, rows, row, code, count, price):
            rows[row] = [code, count, price]
            return [("type", sheet, f"B{row}", code), ("type", sheet, f"D{row}", count), ("type", sheet, f"E{row}", price)]
        self.step("khai hai mã 0012 và 12", *goods(8, "0012", "Bánh quy bơ", 40000, 3), *goods(9, "12", "Kẹo dừa", 25000, 7))
        self.step("nhập mỗi mã một số lượng: không được cộng lẫn", *line(n, self.bought, 6, "0012", 5, 40000), *line(n, self.bought, 7, "12", 11, 25000))
        self.step("hai mã vạch 16 số chỉ khác số cuối", *goods(10, "8934563138165001", "Nước mắm nhỏ", 30000, 0), *goods(11, "8934563138165002", "Nước mắm lớn", 55000, 0))
        self.step("nhập rồi bán hai mã đó", *line(n, self.bought, 8, "8934563138165001", 30, 30000), *line(n, self.bought, 9, "8934563138165002", 20, 55000), *line(x, self.sold, 7, "8934563138165002", 1.5, 70001))
        self.step("khai lại một mã đã có thì bị từ chối", ("refused", t, "A12", "SP001"))
        self.step("bán mã chưa khai thì bị từ chối", ("refused", x, "B8", "SP999"))
        self.sold[8] = ["SP999", 0, 0]
        self.step("dán mã chưa khai: phải nói là chưa có", ("paste", x, "B8", "SP999"))
        self.goods[5][3] = 0
        self.step("đổi tồn đầu của một mã", ("type", t, "F5", 0))

    def cells(self):
        stock, worth = {}, 0
        for r in range(5, 205):
            code, _, price, start = self.goods.get(r, (None,) * 4)
            if not code:
                stock |= {f"{c}{r}": "" for c in "GHIJ"}
                continue
            come, gone = (sum(n for k, n, _ in rows.values() if k == code) for rows in (self.bought, self.sold))
            left = start + come - gone
            value = dong(Decimal(str(left)) * price)
            worth += value
            stock |= {f"G{r}": come, f"H{r}": gone, f"I{r}": left, f"J{r}": value}
        out, names = {"Tồn kho": {**stock, "J205": worth}}, {g[0]: g[1] for g in self.goods.values()}
        for sheet, rows, last in (("Nhập hàng", self.bought, 503), ("Bán hàng", self.sold, 1003)):
            cells, money = {}, 0
            for r in range(4, last + 1):
                code, n, price = rows.get(r, (None, 0, 0))
                amount = dong(Decimal(str(n)) * price) if code else ""
                money += amount or 0
                cells |= {f"C{r}": names.get(code, "Chưa có mã này") if code else "", f"F{r}": amount}
            out[sheet] = {**cells, f"F{last + 1}": money}
        return out


class Home(Case):
    sheet = "Cả năm"
    COME, GO = range(5, 8), range(10, 19)

    def __init__(self):
        super().__init__("vi-thu-chi-gia-dinh", "ghi các tháng khác, chi quá thu")
        self.v = {(5, 1): 15000000, (6, 1): 13000000, (10, 1): 7000000, (11, 1): 1600000, (12, 1): 3500000, (13, 1): 1200000}
        s = self.sheet

        def put(row, month, value):
            self.v[row, month] = value
            return "type", s, f"{letters(1 + month)}{row}", value
        self.step("tháng 12 có thu và chi", put(5, 12, 30000000), put(18, 12, 4500000))
        self.step("tháng 2 chi mà không thu", put(14, 2, 2750000))
        self.v[10, 1] = 0
        self.step("xóa một khoản tháng 1", ("clear", s, "B10"))

    def cells(self):
        at = lambda r, m: self.v.get((r, m), 0)  # noqa: E731
        out, months = {}, range(1, 13)
        for r in (*self.COME, *self.GO):
            out[f"N{r}"] = sum(at(r, m) for m in months)
        for m in months:
            come, gone = (sum(at(r, m) for r in rows) for rows in (self.COME, self.GO))
            out |= {f"{letters(1 + m)}8": come, f"{letters(1 + m)}19": gone, f"{letters(1 + m)}20": come - gone}
        for r in (8, 19, 20):
            out[f"N{r}"] = sum(out[f"{letters(1 + m)}{r}"] for m in months)
        return {self.sheet: out}


def cases():
    return [Timesheet(), Goods("vi-bao-gia", "Báo giá", True), Goods("vi-phieu-nhap-kho", "Phiếu nhập kho", False), Goods("vi-phieu-xuat-kho", "Phiếu xuất kho", False), Voucher("vi-phieu-thu", "Phiếu thu"), Voucher("vi-phieu-chi", "Phiếu chi"),
            Cash(), Debts(), Pay(), Plan(), Shop(), Home()]


# Bốn ca của bảng chấm công trong bản review ngày 27/12/2026: chỉ X ngày 29, P ngày 30, O ngày 31, và ca thêm nửa công. (tháng, năm, các dấu, công, phép, ốm)
SHORT = {29: "X", 30: "P", 31: "O"}
MONTHS = [(1, 2027, SHORT, 1, 1, 1), (2, 2027, SHORT, 0, 0, 0), (2, 2028, SHORT, 1, 0, 0), (4, 2027, SHORT, 1, 1, 0), (2, 2027, {15: "/", 28: "/", 30: "/"}, 1, 0, 0), (4, 2027, {15: "/", 31: "/"}, 0.5, 0, 0)]
