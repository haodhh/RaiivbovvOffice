# SPDX-License-Identifier: AGPL-3.0-only
"""Phần dùng chung của các mẫu: trang giấy, đầu văn bản, khối ký, bảng tính có ô nhập và ô tính, đọc số tiền thành chữ.

Tệp được dựng bằng bộ viết OOXML của bộ mẫu thử (tests/compat/corpus), nên dựng ở máy nào cũng ra đúng từng byte.
Cách trình bày văn bản hành chính theo Phụ lục I, Nghị định 30/2020/NĐ-CP ngày 05/3/2020 của Chính phủ về công tác văn thư, hiệu lực từ 05/3/2020.
"""
from corpus.ooxml import HEAD, OFFICE  # noqa: F401
from corpus.sheets import DAY, WHOLE, Book, F  # noqa: F401
from corpus.word import Doc, bold, field, para, run, tw

NATION, MOTTO = "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", "Độc lập - Tự do - Hạnh phúc"
GREEN, PALE, INPUT, LINE = "0B5A4C", "EAF6F2", "FFFBE6", "thin"
DATE = "[Địa danh], ngày [..] tháng [..] năm 20[..]"


# ---------- văn bản ----------
def paper(title, size=14, after=6, line=1.15, lang="vi-VN", font="Times New Roman", margins=(20, 15, 20, 30), **how):
    d = Doc(title, lang=lang, font=font, size=size, after=after, line=line, **how)
    d.page["margins"] = margins
    return d


def numbered(d):
    """Số trang ở giữa lề trên, bỏ trang đầu."""
    d.page["title"] = 1
    d.head("header", "default", para(field("PAGE", "2"), align="center"))


def rule(left, right, size=6, gap=1):
    """Đường kẻ ngang nét liền, cách hai mép ô chừng ấy milimét."""
    return (f'<w:p><w:pPr><w:pBdr><w:bottom w:val="single" w:sz="{size}" w:space="{gap}" w:color="auto"/></w:pBdr><w:spacing w:before="0" w:after="0" w:line="60" w:lineRule="exact"/>'
            f'<w:ind w:left="{tw(left)}" w:right="{tw(right)}"/></w:pPr></w:p>')


def place(d, rows, widths, gap=6):
    """Bảng không viền để xếp chữ thành cột. Mỗi ô là một danh sách đoạn."""
    out = ""
    for row in rows:
        out += "<w:tr><w:trPr><w:cantSplit/></w:trPr>" + "".join(f'<w:tc><w:tcPr><w:tcW w:w="{tw(w)}" w:type="dxa"/></w:tcPr>{"".join(cell) or para("", after=0)}</w:tc>' for cell, w in zip(row, widths)) + "</w:tr>"
    sides = "".join(f'<w:{s} w:val="nil"/>' for s in ("top", "left", "bottom", "right", "insideH", "insideV"))
    d.body.append(f'<w:tbl><w:tblPr><w:tblW w:w="{tw(sum(widths))}" w:type="dxa"/><w:tblBorders>{sides}</w:tblBorders><w:tblLayout w:type="fixed"/></w:tblPr>'
                  f'<w:tblGrid>{"".join(f"<w:gridCol w:w={chr(34)}{tw(w)}{chr(34)}/>" for w in widths)}</w:tblGrid>{out}</w:tbl>')
    if gap:
        d.body.append(f'<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="{gap * 20}" w:lineRule="exact"/></w:pPr></w:p>')


def c(*runs, **how):
    return para(*runs, align="center", **{"after": 0, **how})


def head(d, number, about="", parent="[TÊN CƠ QUAN CẤP TRÊN]", org="[TÊN CƠ QUAN, ĐƠN VỊ]", date=DATE):
    """Đầu văn bản: cơ quan và số ở bên trái, quốc hiệu, tiêu ngữ và ngày ở bên phải."""
    left = [c(run(parent, size=12.5)), c(bold(org, size=12.5)), rule(20, 20)]
    right = [c(bold(NATION, size=12.5)), c(bold(MOTTO, size=13.5)), rule(18.5, 18.5)]
    below = [c(run(number, size=13), before=6)] + ([c(run(about, size=12.5), before=6)] if about else [])
    place(d, [[left, right], [below, [c(run(date, i=1, size=13.5), before=6)]]], (64, 101))


def nation(d, title, sub="", date=""):
    """Đầu trang của đơn, hợp đồng, biên bản giữa các bên: quốc hiệu ở giữa."""
    d.body += [c(bold(NATION, size=13)), c(bold(MOTTO, size=14)), rule(50, 50)]
    if date:
        d.p(run(date, i=1), align="right", before=8, after=0)
    d.p(bold(title, size=16), align="center", before=14, after=2 if sub else 10)
    if sub:
        d.p(sub, align="center", after=10)


def text(d, *lines, **how):
    """Đoạn văn: căn đều hai lề, thụt dòng đầu 1 cm."""
    for x in lines:
        d.p(*(x if isinstance(x, tuple) else (x,)), **{"align": "both", "first": 10, **how})


def sign(d, title, name="[Họ và tên]", to=(), hint="(Ký, ghi rõ họ tên)", space=4):
    """Khối cuối văn bản hành chính: nơi nhận bên trái, chức vụ và họ tên người ký bên phải."""
    left = [para(bold("Nơi nhận:", i=1, size=12), before=12, after=0)] + [para(run(f"- {t}", size=11), after=0) for t in to] if to else []
    place(d, [[left, [c(bold(title), before=12), c(run(hint, i=1, size=12))] + [c("")] * space + [c(bold(name))]]], (82, 83), gap=0)


def parties(d, *people, space=4):
    """Hai hay nhiều bên cùng ký."""
    w = round(165 / len(people))
    place(d, [[[c(bold(a), before=12), c(run("(Ký, ghi rõ họ tên)", i=1, size=12))] + [c("")] * space + [c("[Họ và tên]")] for a in people]], [w] * len(people), gap=0)


def blanks(d, *labels, after=3):
    """Dòng khai: nhãn rồi chấm tới lề phải."""
    for t in labels:
        d.p(f"{t}: ", "\t", tabs=[(165, "right", "dot")], after=after)


# ---------- bảng tính ----------
HEADCELL = dict(b=1, fill=GREEN, color="FFFFFF", align="center", valign="center", wrap=1, border=LINE)
CELL, NUMBER, FREE = dict(border=LINE), dict(border=LINE, fmt=WHOLE), dict(open=1, fill=INPUT)


def sheet(book, name, widths, title="", last="", turn="portrait", titles="", fit=(1, 0), **page):
    s = book.sheet(name)
    s.widths = {i: w for i, w in enumerate(widths, 1)}
    s.grid = False
    s.page = {"paper": 9, "turn": turn, "fit": fit, "center": 1, "margins": (0.5, 0.5, 0.6, 0.6), "foot": "&CTrang &P/&N", **page}
    if titles:
        s.page["titles"] = titles
    return s


def numbers(s, *areas, least="", what="số"):
    """Ô chỉ nhận số. Gõ 3.500.000đ hay 3 triệu thì ô thành chữ, các phép cộng bỏ qua nó mà không báo gì."""
    for a in areas:
        if least != "":
            s.allow(a, "decimal", least, op="greaterThanOrEqual", error=f"Ô này chỉ nhận {what} từ {least} trở lên, không kèm chữ")
        else:
            s.allow(a, "decimal", "-1000000000000000", "1000000000000000", op="between", error=f"Ô này chỉ nhận {what}, không kèm chữ")


def days(s, *areas):
    """Ô chỉ nhận ngày. Ngày gõ sai dạng thành chữ, và chữ thì luôn được coi là sau mọi ngày."""
    for a in areas:
        s.allow(a, "date", "36526", op="greaterThanOrEqual", error="Nhập ngày theo dạng ngày/tháng/năm, ví dụ 05/01/2027")


# Đọc số tiền thành chữ bằng công thức thường, đặt ở một trang phụ đã ẩn. Người nhận mở bằng chương trình bảng tính nào cũng thấy đúng, không cần macro hay hàm riêng
DIGIT = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]
UNITS = ["", " nghìn", " triệu", " tỷ", " nghìn tỷ"]


def group_words(n, full):
    """Đọc nhóm ba chữ số. full: phía trước còn nhóm khác, phải đọc cả "không trăm"."""
    a, b, x = n // 100, n // 10 % 10, n % 10
    out = [DIGIT[a], "trăm"] if a or full else []
    if b == 0:
        out += ["lẻ"] if x and out else []
    else:
        out += ["mười"] if b == 1 else [DIGIT[b], "mươi"]
    if x:
        out.append("mốt" if x == 1 and b > 1 else "tư" if x == 4 and b > 1 else "lăm" if x == 5 and b else DIGIT[x])
    return " ".join(out)


def words(n, unit="đồng"):
    """Số tiền thành chữ, tính riêng bằng Python để làm đáp án cho công thức."""
    n = round(n)
    if abs(n) >= TOO_MUCH:
        return NO_WORDS
    sign_, n, parts, high = "âm " if n < 0 else "", abs(n), [], False
    for i in range(4, -1, -1):
        g = n // 1000 ** i % 1000
        if g:
            parts.append(group_words(g, high) + UNITS[i])
            high = True
    out = sign_ + (" ".join(parts) or "không") + f" {unit}" + (" chẵn" if n and n % 1000 == 0 else "")
    # "nghìn tỷ" và "tỷ" đứng liền nhau thì chữ tỷ chỉ đọc một lần
    out = out.replace(" nghìn tỷ", " nghìn") if n // 10 ** 12 % 1000 and n // 10 ** 9 % 1000 else out
    return out[0].upper() + out[1:] + "."


TOO_MUCH, NO_WORDS = 10 ** 15, "Số quá lớn, hãy tự viết bằng chữ."


def say_money(book, source, amount, name="Đọc số", unit="đồng"):
    """Thêm trang phụ đọc số ở ô source (kèm tên trang). Trả về công thức lấy kết quả và chữ phải ra.

    Không dùng MOD: chương trình đời cũ báo lỗi khi số bị chia lớn hơn số chia hơn 134 triệu lần.
    """
    s = book.sheet(name, "hidden")
    s.widths = {1: 14, 2: 10, 3: 8, 4: 8, 5: 8, 6: 34, 7: 40}
    n, high = abs(round(amount)), False
    s.row(1, ["Số tiền", F(f"ROUND({source},0)", round(amount)), F("ABS(B1)", n)])
    s.row(2, ["Nhóm", "Ba số", "Trăm", "Chục", "Đơn vị", "Chữ", "Kèm hàng"], b=1)
    s.row(20, DIGIT)
    pick = lambda x: f"INDEX($A$20:$J$20,{x}+1)"  # noqa: E731
    for r, i in zip(range(3, 8), range(4, -1, -1)):
        g = n // 1000 ** i % 1000
        a, b, x = f"C{r}", f"D{r}", f"E{r}"
        before = f"SUM(B$2:B{r - 1})>0" if r > 3 else "FALSE"
        hundred = f'IF(OR({a}>0,{before}),{pick(a)}&" trăm ","")'
        ten = f'IF({b}=0,IF(AND({x}>0,OR({a}>0,{before})),"lẻ ",""),IF({b}=1,"mười ",{pick(b)}&" mươi "))'
        one = f'IF({x}=0,"",IF(AND({x}=1,{b}>1),"mốt",IF(AND({x}=4,{b}>1),"tư",IF(AND({x}=5,{b}>0),"lăm",{pick(x)}))))'
        said = group_words(g, high) if g else ""
        unit_ = UNITS[i] if i != 4 else (" nghìn" if n // 10 ** 9 % 1000 else " nghìn tỷ")
        shown = f'" {UNITS[i].strip()}"' if i and i != 4 else '""' if not i else 'IF(B4>0," nghìn"," nghìn tỷ")'
        s.row(r, [10 ** (3 * i), F(f"INT($C$1/A{r})-1000*INT($C$1/(1000*A{r}))", g), F(f"INT(B{r}/100)", g // 100), F(f"INT(B{r}/10)-10*C{r}", g // 10 % 10), F(f"B{r}-10*INT(B{r}/10)", g % 10),
                  F(f'IF(B{r}=0,"",TRIM({hundred}&{ten}&{one}))', said), F(f'IF(B{r}=0,"",F{r}&{shown}&" ")', f"{said}{unit_} " if g else "")])
        high = high or bool(g)
    line = f'IF(C1>={TOO_MUCH},"{NO_WORDS}",IF(B1<0,"âm ","")&IF(C1=0,"không ",G3&G4&G5&G6&G7)&"{unit}"&IF(AND(C1>0,B7=0)," chẵn","")&".")'
    small = words(amount, unit)
    s.row(9, ["Kết quả", F(line, small[0].lower() + small[1:])])
    return f"UPPER(LEFT('{name}'!B9,1))&MID('{name}'!B9,2,400)", small
