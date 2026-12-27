#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Hợp đồng có hai người cùng sửa, để thử theo dõi thay đổi, nhận xét và so sánh.

    python tests/compat/review_files.py make <thư mục>       tạo mẫu, in các đáp án
    python tests/compat/review_files.py read <tệp.docx>       đọc một tệp: chữ, thay đổi còn lại, nhận xét, định dạng

Mỗi đoạn được khai bằng các mẩu: mẩu thường, mẩu ai đó thêm, mẩu ai đó xóa. Từ đó suy ra ba bản: đang rà soát, chấp nhận hết, từ chối hết. Bộ đọc bên dưới tự
duyệt XML của tệp, không dùng mã của ứng dụng.
"""
import json
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "m0"), str(HERE.parents[1] / "tools" / "brand")]
from papers.ooxml import esc  # noqa: E402
from papers.word import Doc, R, words  # noqa: E402

LAN, MINH, DATE = "Đỗ Thị Lan", "Vũ Quang Minh", "2026-12-20T03:00:00Z"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

# Đoạn: (dấu đoạn, các mẩu). Mẩu: chữ thường, hoặc (loại, người, chữ). Loại "bỏ mẩu thêm": người thứ hai xóa chữ mà người thứ nhất vừa thêm
BODY = [
    ("", ["HỢP ĐỒNG THUÊ CỬA HÀNG"]),
    ("", ["Giá thuê mỗi tháng là ", ("del", LAN, "10.000.000"), ("ins", LAN, "12.000.000"), " đồng, trả trước ngày ", ("del", MINH, "05"), ("ins", MINH, "10"), " hằng tháng."]),
    ("del", [("del", MINH, "Bên thuê đặt cọc ba tháng tiền nhà.")]),
    ("ins", [("ins", LAN, "Bên thuê đặt cọc hai tháng tiền nhà, trả lại khi hết hợp đồng.")]),
    ("", ["Bên cho thuê sửa mái và đường nước", ("ins", LAN, " trong vòng bảy ngày"), ("bỏ mẩu thêm", (LAN, MINH), " làm việc"), " kể từ khi được báo."]),
    ("", [("fmt", LAN, "Không được cho thuê lại."), " Muốn cho thuê lại phải có văn bản đồng ý."]),
    ("giữa", ["Hai bên cùng ký tên dưới đây."]),
    ("", [("move-from", MINH, "Tiền điện, nước do bên thuê trả theo đồng hồ.")]),
    ("", ["Hợp đồng có hiệu lực một năm kể từ ngày ký."]),
    ("", [("move-to", MINH, "Tiền điện, nước do bên thuê trả theo đồng hồ.")]),
]
ROWS = [("", ["Khoản", "Số tiền"]), ("", ["Tiền nhà", "12.000.000"]), ("del", ["Tiền gửi xe", "300.000"]), ("ins", ["Phí vệ sinh", "150.000"])]
SECOND = ["HỢP ĐỒNG THUÊ CỬA HÀNG", "Giá thuê mỗi tháng là 15.000.000 đồng, trả trước ngày 05 hằng tháng.", "Bên thuê đặt cọc một tháng tiền nhà.", "Hợp đồng có hiệu lực hai năm kể từ ngày ký.", "Hai bên giữ mỗi bên một bản."]
FIRST = ["HỢP ĐỒNG THUÊ CỬA HÀNG", "Giá thuê mỗi tháng là 10.000.000 đồng, trả trước ngày 05 hằng tháng.", "Bên thuê đặt cọc ba tháng tiền nhà.", "Hợp đồng có hiệu lực hai năm kể từ ngày ký."]


def version(accept):
    """Chữ của từng đoạn sau khi chấp nhận hết hoặc từ chối hết."""
    keep = {"ins": accept, "del": not accept, "bỏ mẩu thêm": False, "fmt": True, "move-from": not accept, "move-to": accept}
    lines = []
    for mark, parts in BODY:
        if mark == ("del" if accept else "ins"):
            continue
        lines.append("".join(p if isinstance(p, str) else p[2] if keep[p[0]] else "" for p in parts))
    rows = [r for how, r in ROWS if how != ("del" if accept else "ins")]
    return [x for x in lines if x], rows


def make(folder):
    d, n = Doc("Hợp đồng thuê cửa hàng"), iter(range(9000, 9999))
    who = lambda a: f'w:id="{next(n)}" w:author="{esc(a)}" w:date="{DATE}"'  # noqa: E731
    for mark, parts in BODY:
        out = ""
        for p in parts:
            kind, author, text = ("", "", p) if isinstance(p, str) else p
            if kind == "ins":
                out += f"<w:ins {who(author)}><w:r>{words(text)}</w:r></w:ins>"
            elif kind == "del":
                out += f'<w:del {who(author)}><w:r>{words(text, "delText")}</w:r></w:del>'
            elif kind == "bỏ mẩu thêm":
                out += f'<w:ins {who(author[0])}><w:del {who(author[1])}><w:r>{words(text, "delText")}</w:r></w:del></w:ins>'
            elif kind == "fmt":
                out += f"<w:r><w:rPr><w:b/><w:rPrChange {who(author)}><w:rPr/></w:rPrChange></w:rPr>{words(text)}</w:r>"
            elif kind in ("move-from", "move-to"):
                tag, i = "moveFrom" if kind == "move-from" else "moveTo", next(n)
                out += f'<w:{tag}RangeStart w:id="{i}" w:name="chuyen1" w:author="{esc(author)}" w:date="{DATE}"/><w:{tag} {who(author)}><w:r>{words(text)}</w:r></w:{tag}><w:{tag}RangeEnd w:id="{i}"/>'
            else:
                out += f"<w:r>{words(text)}</w:r>"
        ppr = f'<w:rPr><w:{mark} {who(LAN if mark == "ins" else MINH)}/></w:rPr>' if mark in ("ins", "del") else ""
        ppr = f'<w:jc w:val="center"/><w:pPrChange {who(LAN)}><w:pPr/></w:pPrChange>' if mark == "giữa" else ppr
        d.add(R(f"<w:p>{f'<w:pPr>{ppr}</w:pPr>' if ppr else ''}{out}</w:p>"))
    rows = ""
    for how, cells in ROWS:
        inner = "".join(f'<w:tc><w:tcPr><w:tcW w:w="4500" w:type="dxa"/></w:tcPr><w:p><w:r>{words(c)}</w:r></w:p></w:tc>' for c in cells)
        if how:
            tag, author = ("delText", MINH) if how == "del" else ("t", LAN)
            inner = "".join(f'<w:tc><w:tcPr><w:tcW w:w="4500" w:type="dxa"/></w:tcPr><w:p><w:pPr><w:rPr><w:{how} {who(author)}/></w:rPr></w:pPr><w:{how} {who(author)}><w:r>{words(c, tag)}</w:r></w:{how}></w:p></w:tc>' for c in cells)
        mark = f"<w:trPr><w:{how} {who(author)}/></w:trPr>" if how else ""
        rows += f"<w:tr>{mark}{inner}</w:tr>"
    border = "".join(f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="auto"/>' for s in ("top", "left", "bottom", "right", "insideH", "insideV"))
    d.add(R(f'<w:tbl><w:tblPr><w:tblW w:w="9000" w:type="dxa"/><w:tblBorders>{border}</w:tblBorders></w:tblPr><w:tblGrid><w:gridCol w:w="4500"/><w:gridCol w:w="4500"/></w:tblGrid>{rows}</w:tbl>'))
    d.p("Bên thuê: ", d.comment("Cửa hàng Bình Minh", LAN, "Ghi thêm mã số thuế.", replies=[(MINH, "Đã hỏi, chờ trả lời.")]), "; bên cho thuê: ", d.comment("ông Nguyễn Văn Tám", MINH, "Kiểm lại số căn cước."), ".")
    folder = Path(folder)
    (folder / "hop-dong.docx").write_bytes(d.bytes())
    for name, lines in (("ban-1.docx", FIRST), ("ban-2.docx", SECOND)):
        x = Doc(name)
        for t in lines:
            x.p(t)
        (folder / name).write_bytes(x.bytes())
    return {"accept": version(True), "reject": version(False), "tail": "Bên thuê: Cửa hàng Bình Minh; bên cho thuê: ông Nguyễn Văn Tám.", "review": read(folder / "hop-dong.docx"), "first": FIRST, "second": SECOND, "lan": LAN, "minh": MINH, "secret": ["ba tháng", "10.000.000", " làm việc", "Tiền gửi xe"]}


def read(path):
    with zipfile.ZipFile(path) as z:
        parts = {n: z.read(n) for n in z.namelist() if n.endswith(".xml")}
    root = ET.fromstring(parts["word/document.xml"])
    lines, changes, bold, center, tables = [], [], [], [], []
    text_of = lambda e: "".join(t.text or "" for t in e.iter() if t.tag in (W + "t", W + "delText"))  # noqa: E731
    gone = {id(t) for e in root.iter() if e.tag in (W + "del", W + "moveFrom") for t in e.iter(W + "delText")} | {id(t) for e in root.iter(W + "moveFrom") for t in e.iter(W + "t")} | {id(t) for e in root.iter(W + "del") for t in e.iter(W + "t")}

    def shown(e):
        return "".join(t.text or "" for t in e.iter(W + "t") if id(t) not in gone)

    def paragraph(p):
        if shown(p):
            lines.append(shown(p))
        jc = p.find(f"{W}pPr/{W}jc")
        if jc is not None and jc.get(W + "val") == "center" and shown(p):
            center.append(shown(p))
        for r in p.iter(W + "r"):
            if r.find(f"{W}rPr/{W}b") is not None and r.find(f"{W}rPr/{W}b").get(W + "val") not in ("0", "false") and shown(r):
                bold.append(shown(r))
    for e in root.find(W + "body"):
        if e.tag == W + "p":
            paragraph(e)
        elif e.tag == W + "tbl":
            tables.append([[shown(c) for c in r.iter(W + "tc")] for r in e.iter(W + "tr")])
    for tag in ("ins", "del", "moveFrom", "moveTo", "rPrChange", "pPrChange"):
        for e in root.iter(W + tag):
            changes.append([tag, e.get(W + "author"), (e.get(W + "date") or "")[:10], text_of(e)])
    comments = []
    for n in parts:
        if n.startswith("word/comments") and n == "word/comments.xml":
            comments = [[c.get(W + "author"), text_of(c)] for c in ET.fromstring(parts[n]).iter(W + "comment")]
    return {"lines": lines, "tables": tables, "changes": sorted(changes), "bold": "".join(bold), "center": center, "comments": sorted(comments), "raw": " ".join(v.decode("utf-8", "replace") for v in parts.values()) if len(sys.argv) > 3 else ""}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(make(sys.argv[2]) if sys.argv[1] == "make" else read(sys.argv[2]), ensure_ascii=False))
