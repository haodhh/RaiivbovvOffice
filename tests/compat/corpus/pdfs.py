# SPDX-License-Identifier: AGPL-3.0-only
"""Trình ghi PDF và 21 tệp PDF mẫu. Tọa độ tính bằng point từ góc trên bên trái. Luồng không nén nên tệp giống nhau từng byte trên mọi máy."""
import base64
import hashlib
import re
import struct
from pathlib import Path

from .crypt import Aes256, Rc4
from .legacy import tcvn3
from papers.ooxml import JPEG, store

HERE = Path(__file__).resolve().parent
A4, MARK = (595, 842), "\x01"
BLACK, GREEN, RED, BLUE = (0, 0, 0), (0.04, 0.35, 0.3), (0.75, 0.1, 0.1), (0.02, 0.35, 0.75)


class Font:
    """Phông TrueType nhúng, đủ để ghi chữ và biết bề rộng."""

    def __init__(self, name):
        self.name, self.data = name, (HERE / f"fonts/{name}-subset.ttf").read_bytes()
        d = self.data
        table = {d[12 + 16 * i:16 + 16 * i].decode(): struct.unpack(">II", d[20 + 16 * i:28 + 16 * i]) for i in range(struct.unpack(">H", d[4:6])[0])}
        at = {k: v[0] for k, v in table.items()}
        self.em, = struct.unpack(">H", d[at["head"] + 18:at["head"] + 20])
        self.box = [round(v * 1000 / self.em) for v in struct.unpack(">4h", d[at["head"] + 36:at["head"] + 44])]
        self.up, self.down = (round(v * 1000 / self.em) for v in struct.unpack(">2h", d[at["hhea"] + 4:at["hhea"] + 8]))
        n, = struct.unpack(">H", d[at["hhea"] + 34:at["hhea"] + 36])
        wide = [struct.unpack(">H", d[at["hmtx"] + 4 * i:at["hmtx"] + 4 * i + 2])[0] for i in range(n)]
        self.wide = lambda g: round(wide[min(g, n - 1)] * 1000 / self.em)
        self.map, c = {}, at["cmap"]
        for i in range(struct.unpack(">H", d[c + 2:c + 4])[0]):
            kind, _, off = struct.unpack(">HHI", d[c + 4 + 8 * i:c + 12 + 8 * i])
            s = c + off
            if struct.unpack(">H", d[s:s + 2])[0] != 4:
                continue
            k = struct.unpack(">H", d[s + 6:s + 8])[0] // 2
            part = lambda j, sign="H": struct.unpack(f">{k}{sign}", d[s + 14 + 2 * k * j + (2 if j else 0):s + 14 + 2 * k * (j + 1) + (2 if j else 0)])  # noqa: E731, B023
            ends, starts, deltas, offsets = part(0), part(1), part(2, "h"), part(3)
            for j in range(k):
                for ch in range(starts[j], min(ends[j], 0xFFFE) + 1):
                    if offsets[j]:
                        p = s + 16 + 2 * k * 3 + 2 * j + offsets[j] + 2 * (ch - starts[j])
                        g, = struct.unpack(">H", d[p:p + 2])
                        g = (g + deltas[j]) & 0xFFFF if g else 0
                    else:
                        g = (ch + deltas[j]) & 0xFFFF
                    self.map[ch] = g

    def glyphs(self, text):
        return [self.map[ord(c)] for c in text]

    def width(self, text, size):
        return sum(self.wide(g) for g in self.glyphs(text)) * size / 1000


FONTS = {k: Font(f"OpenSans-{k}") for k in ("Regular", "Bold")}


def num(v):
    return f"{v:.3f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


class Page:
    def __init__(self, pdf, w, h, turn):
        self.pdf, self.w, self.h, self.turn, self.ops, self.images, self.notes, self.lines, self.more, self.marks = pdf, w, h, turn, [], {}, [], [], "", []

    def op(self, *parts):
        self.ops.append(" ".join(num(p) for p in parts))

    def text(self, x, y, s, size=12, font="Regular", color=BLACK, mode=0, record=True, spin=None, tag=""):
        used = self.pdf.used.setdefault(font, set())
        used.update(s)
        glyphs = "".join(f"{g:04X}" for g in FONTS[font].glyphs(s))
        if tag:
            self.op(f"/{tag} << /MCID {len(self.marks)} >> BDC")
            self.marks.append((tag, s))
        self.op("BT", f"/{font}", size, "Tf", *color, "rg", *([mode, "Tr"] if mode else []), *(spin or (1, 0, 0, 1)), x, self.h - y, "Tm", f"<{glyphs}> Tj", *(["0 Tr"] if mode else []), "ET")
        if tag:
            self.op("EMC")
        if record:
            self.lines.append(s)
        return x + FONTS[font].width(s, size)

    def wrap(self, x, y, s, width, size=12, gap=1.5, **how):
        """Đoạn văn tự xuống dòng. Trả về vị trí dòng kế tiếp."""
        line = ""
        for word in s.split(" ") + [None]:
            longer = f"{line} {word}".strip() if word is not None else None
            if word is None or FONTS[how.get("font", "Regular")].width(longer, size) > width:
                self.text(x, y, line, size, **how)
                y += size * gap
                longer = word
            line = longer
        return y

    def line(self, x1, y1, x2, y2, width=0.7, color=BLACK):
        self.op(*color, "RG", width, "w", x1, self.h - y1, "m", x2, self.h - y2, "l", "S")

    def rect(self, x, y, w, h, fill=None, line=None, width=0.7):
        if fill:
            self.op(*fill, "rg")
        if line:
            self.op(*line, "RG", width, "w")
        self.op(x, self.h - y - h, w, h, "re", "B" if fill and line else "f" if fill else "S")

    def image(self, ref, x, y, w, h):
        self.images[f"Im{ref}"] = ref
        self.op("q", w, 0, 0, h, x, self.h - y - h, "cm", f"/Im{ref} Do", "Q")

    def table(self, x, y, widths, rows, size=11, height=22):
        for r, row in enumerate(rows):
            at = x
            for w, cell in zip(widths, row):
                self.rect(at, y, w, height, fill=(0.9, 0.96, 0.94) if r == 0 else None, line=BLACK)
                self.text(at + 5, y + height - 7, cell, size, font="Bold" if r == 0 else "Regular")
                at += w
            y += height
        return y

    def note(self, kind, box, more="", look=None, **answer):
        """Chú thích. box: (x, y, w, h). look: nội dung hình hiện, vẽ trong khung cùng cỡ."""
        x, y, w, h = box
        rect = f"[{num(x)} {num(self.h - y - h)} {num(x + w)} {num(self.h - y)}]"
        if look is not None:
            more += f" /AP << /N {self.pdf.stream(f'/Type /XObject /Subtype /Form /BBox [0 0 {num(w)} {num(h)}] /Resources << /Font {self.pdf.fonts} 0 R >>', look)} 0 R >>"
        ref = self.pdf.add(f"<< /Type /Annot /Subtype /{kind} /Rect {rect} /F 4 {more} >>")
        self.notes.append(ref)
        if answer.pop("record", True):
            self.pdf.keep.setdefault("notes", []).append({"page": len(self.pdf.pages), "kind": kind, **answer})
        return ref


class Pdf:
    def __init__(self, title, lang="vi-VN", version="1.7", lock=None):
        self.objs, self.pages, self.used, self.keep, self.catalog, self.version, self.title, self.lang, self.lock, self.info = [], [], {}, {}, "", version, title, lang, lock, ""
        self.root, self.tree, self.fonts = self.add(""), self.add(""), self.add("")

    def add(self, body):
        self.objs.append(body)
        return len(self.objs)

    def s(self, text):
        """Chuỗi chữ: UTF-16 nếu có dấu. Được mã hóa lúc ghi khi tệp có mật khẩu."""
        raw = text.encode("ascii") if text.isascii() else b"\xfe\xff" + text.encode("utf-16-be")
        return f"{MARK}{raw.hex()}{MARK}"

    def stream(self, head, data, plain=False):
        self.objs.append((head, data if isinstance(data, bytes) else data.encode("latin-1"), plain))
        return len(self.objs)

    def page(self, w=A4[0], h=A4[1], turn=0):
        self.pages.append(Page(self, w, h, turn))
        return self.pages[-1]

    def gray(self, w, h, data, bits=1):
        return self.stream(f"/Type /XObject /Subtype /Image /Width {w} /Height {h} /ColorSpace /DeviceGray /BitsPerComponent {bits}", data)

    def look(self, text, size, h, font="Regular", color=BLACK, x=3):
        self.used.setdefault(font, set()).update(text)
        glyphs = "".join(f"{g:04X}" for g in FONTS[font].glyphs(text))
        return f"/Tx BMC q BT /{font} {size} Tf {' '.join(map(num, color))} rg {x} {num((h - size) / 2 + size * 0.22)} Td <{glyphs}> Tj ET Q EMC"

    def _fonts(self, legacy):
        rows = ""
        for name in FONTS:
            f = FONTS[name]
            chars = sorted(self.used.get(name) or {" "})
            shown = {f.map[ord(c)]: (tcvn3(c) if legacy else c) for c in chars}
            widths = " ".join(f"{g} [{f.wide(g)}]" for g in sorted(shown))
            rows_map = [f"<{g:04X}> <{c.encode('utf-16-be').hex().upper()}>" for g, c in sorted(shown.items())]
            cmap = "/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /Adobe-Identity-UCS def /CMapType 2 def 1 begincodespacerange <0000> <FFFF> endcodespacerange\n"
            cmap += "".join(f"{len(rows_map[i:i + 100])} beginbfchar\n" + "\n".join(rows_map[i:i + 100]) + "\nendbfchar\n" for i in range(0, len(rows_map), 100)) + "endcmap CMapName currentdict /CMap defineresource pop end end"
            base = f"RBVTST+{f.name}"
            file = self.stream(f"/Length1 {len(f.data)}", f.data)
            info = self.add(f"<< /Type /FontDescriptor /FontName /{base} /Flags 32 /FontBBox [{' '.join(map(str, f.box))}] /ItalicAngle 0 /Ascent {f.up} /Descent {f.down} /CapHeight 714 /StemV {165 if name == 'Bold' else 88} /FontFile2 {file} 0 R >>")
            child = self.add(f"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /{base} /CIDSystemInfo << /Registry {self.s('Adobe')} /Ordering {self.s('Identity')} /Supplement 0 >> /FontDescriptor {info} 0 R /CIDToGIDMap /Identity /DW 600 /W [{widths}] >>")
            rows += f"/{name} {self.add(f'<< /Type /Font /Subtype /Type0 /BaseFont /{base} /Encoding /Identity-H /DescendantFonts [{child} 0 R] /ToUnicode {self.stream(chr(32), cmap)} 0 R >>')} 0 R "
        self.objs[self.fonts - 1] = f"<< {rows}/Helv {self.add('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>')} 0 R >>"

    def bytes(self, legacy=False, broken=False, packed=False, hybrid=False, nested=False):
        """legacy: chữ sao chép ra mã TCVN3. broken: bảng tra sai chỗ. packed: gom đối tượng vào luồng, bảng tra cũng là luồng.
        hybrid: như tệp do Word xuất ra, bảng thường cho nội dung, còn những đối tượng trong self.hidden nằm trong luồng và chỉ tra được qua XRefStm. nested: cây trang hai tầng, trang thừa hưởng khổ giấy và phông."""
        packed, extra = packed or hybrid, ""
        refs = []
        for p in self.pages:
            images = " ".join(f"/{k} {v} 0 R" for k, v in p.images.items())
            inside = self.stream(" ", "\n".join(p.ops))
            notes = f"/Annots [{' '.join(f'{n} 0 R' for n in p.notes)}]" if p.notes else ""
            shape = f"/MediaBox [0 0 {num(p.w)} {num(p.h)}] {f'/Rotate {p.turn}' if p.turn else ''} /Resources << /Font {self.fonts} 0 R {f'/XObject << {images} >>' if images else ''} {p.more} >>"
            refs.append(self.add(f"<< /Type /Page /Parent {self.tree} 0 R {'' if nested else shape} /Contents {inside} 0 R {notes} {getattr(p, 'entry', '')} >>"))
        self.refs = refs
        for hook in getattr(self, "later", ()):
            hook(refs)
        self._fonts(legacy)
        self.objs[self.tree - 1] = f"<< /Type /Pages /Count {len(refs)} /Kids [{' '.join(f'{r} 0 R' for r in refs)}] >>"
        if nested:
            half = (len(refs) + 1) // 2
            groups = [self.add(f"<< /Type /Pages /Parent {self.tree} 0 R {shape} /Count {len(g)} /Kids [{' '.join(f'{r} 0 R' for r in g)}] >>") for g in (refs[:half], refs[half:])]
            for g, node in zip((refs[:half], refs[half:]), groups):
                for r in g:
                    self.objs[r - 1] = self.objs[r - 1].replace(f"/Parent {self.tree} 0 R", f"/Parent {node} 0 R")
            self.objs[self.tree - 1] = f"<< /Type /Pages /Count {len(refs)} /Kids [{' '.join(f'{g} 0 R' for g in groups)}] >>"
        self.objs[self.root - 1] = f"<< /Type /Catalog /Pages {self.tree} 0 R /Lang {self.s(self.lang)} {self.catalog} >>"
        info = self.add(f"<< /Title {self.s(self.title)} /Author {self.s('Nguyễn Văn An')} /Producer {self.s('RaiivbovvOffice test corpus')} /CreationDate {self.s('D:20261227090000+07' + chr(39) + '00' + chr(39))} >>")
        ident = hashlib.md5(self.title.encode("utf-8")).digest()
        lock = self.lock and self.lock(ident)
        turned = [[p.h, p.w] if p.turn % 180 else [p.w, p.h] for p in self.pages]
        self.keep.update(pages=[p.lines for p in self.pages], sizes=[[round(a), round(b)] for a, b in turned])

        def fill(text, n):
            def one(m):
                raw = bytes.fromhex(m[1])
                return f"<{(lock.lock(n, raw) if lock else raw).hex()}>"
            return re.sub(f"{MARK}([0-9a-f]*){MARK}", one, text)
        out, at = bytearray(f"%PDF-{self.version}\n%\xe2\xe3\xcf\xd3\n".encode("latin-1")), {}
        plain = set(self.hidden) if hybrid else {n for n, o in enumerate(self.objs, 1) if packed and isinstance(o, str)}
        for n, o in enumerate(self.objs, 1):
            if n in plain:
                continue
            at[n] = len(out)
            if isinstance(o, tuple):
                data = lock.lock(n, o[1]) if lock and not o[2] else o[1]
                out += f"{n} 0 obj\n<< {fill(o[0], n)} /Length {len(data)} >>\nstream\n".encode("latin-1") + data + b"\nendstream\nendobj\n"
            else:
                out += f"{n} 0 obj\n{fill(o, n)}\nendobj\n".encode("latin-1")
        trailer = f"/Root {self.root} 0 R /Info {info} 0 R /ID [<{ident.hex()}> <{ident.hex()}>] {extra}"
        if packed:                                                    # đối tượng gom trong luồng, bảng tra cũng là luồng
            body, heads = "", ""
            for n in sorted(plain):
                heads += f"{n} {len(body)} "
                body += fill(self.objs[n - 1], n) + " "
            pack, table = len(self.objs) + 1, len(self.objs) + 2
            at[pack] = len(out)
            data = (heads + body).encode("latin-1")
            out += f"{pack} 0 obj\n<< /Type /ObjStm /N {len(plain)} /First {len(heads)} /Length {len(data)} >>\nstream\n".encode() + data + b"\nendstream\nendobj\n"
            at[table], order = len(out), sorted(plain)
            if hybrid:                                                # bảng thường cho phần để riêng; phần gom trong luồng chỉ tra được qua XRefStm
                rows = b"".join(b"\2" + struct.pack(">IH", pack, order.index(n)) for n in order)
                index = " ".join(f"{n} 1" for n in order)
                out += f"{table} 0 obj\n<< /Type /XRef /Size {table + 1} /W [1 4 2] /Index [{index}] /Length {len(rows)} {trailer} >>\nstream\n".encode() + rows + b"\nendstream\nendobj\n"
                start = len(out)
                out += f"xref\n0 {table + 1}\n0000000000 65535 f \n".encode() + b"".join(b"0000000000 65535 f \n" if n in plain else f"{at[n]:010} 00000 n \n".encode() for n in range(1, table + 1))
                out += f"trailer\n<< /Size {table + 1} {trailer} >>\nstartxref\n{start}\n%%EOF\n".encode()
                last = len(out)
                out += f"xref\n0 0\ntrailer\n<< /Size {table + 1} {trailer} /Prev {start} /XRefStm {at[table]} >>\nstartxref\n{last}\n%%EOF".encode()
                return bytes(out)
            rows = b"\0" + struct.pack(">IH", 0, 65535) + b"".join(b"\2" + struct.pack(">IH", pack, order.index(n)) if n in plain else b"\1" + struct.pack(">IH", at[n], 0) for n in range(1, table + 1))
            rows = store(rows)
            out += f"{table} 0 obj\n<< /Type /XRef /Size {table + 1} /W [1 4 2] /Filter /FlateDecode /Length {len(rows)} {trailer} >>\nstream\n".encode() + rows + f"\nendstream\nendobj\nstartxref\n{at[table]}\n%%EOF\n".encode()
            return bytes(out)
        if lock:
            trailer += f"/Encrypt {len(self.objs) + 1} 0 R"
            at[len(self.objs) + 1] = len(out)
            out += f"{len(self.objs) + 1} 0 obj\n{lock.entry}\nendobj\n".encode()
        start = len(out)
        shift = 7 if broken else 0
        out += f"xref\n0 {len(at) + 1}\n0000000000 65535 f \n".encode() + "".join(f"{at[n] + shift:010} 00000 n \n" for n in sorted(at)).encode()
        out += f"trailer\n<< /Size {len(at) + 1} {trailer} >>\nstartxref\n{start + 4 * shift}\n%%EOF\n".encode()
        return bytes(out)


def heading(p, text, y=70, size=20):
    p.text((p.w - FONTS["Bold"].width(text, size)) / 2, y, text, size, font="Bold")


def type_at(page, x, y, typed):
    """Chế độ sửa PDF: bấm vào chỗ này trên trang rồi gõ thêm một dòng."""
    return {"page": page, "at": [x, y], "type": typed}


CLAUSE = "Hai bên cam kết thực hiện đúng các điều khoản đã thỏa thuận; mọi thay đổi phải được lập thành văn bản và có chữ ký của người đại diện hợp pháp."


def phieu_thu():
    d = Pdf("Phiếu thu tiền mặt")
    p = d.page()
    heading(p, "PHIẾU THU TIỀN MẶT")
    for i, t in enumerate(("Họ và tên người nộp: Nguyễn Thị Ngọc Huyền", "Địa chỉ: số 15, ngõ 86, đường Trường Chinh, Hà Nội", "Lý do nộp: thanh toán tiền hàng tháng 12")):
        p.text(60, 115 + 24 * i, t)
    y = p.table(60, 190, (300, 150), [["Nội dung", "Số tiền"], ["Tiền hàng tháng 12", "1.950.000 ₫"], ["Tổng cộng", "1.950.000 ₫"]])
    p.text(60, y + 30, "Bằng chữ: Một triệu chín trăm năm mươi nghìn đồng chẵn.")
    p = d.page()
    p.text(60, 80, "Trang hai: các điều khoản kèm theo phiếu thu.")
    return d, type_at(1, 60, 420, "Đã đối chiếu với sổ quỹ")


def hop_dong():
    d = Pdf("Hợp đồng mua bán")
    p = d.page()
    heading(p, "HỢP ĐỒNG MUA BÁN HÀNG HÓA")
    y, n = 110, 1
    for i in range(1, 16):
        if y > 740:
            p.text(280, 810, f"Trang {n}", 10)
            p, y, n = d.page(), 70, n + 1
        p.text(60, y, f"Điều {i}.", font="Bold")
        y = p.wrap(60, y + 18, CLAUSE + f" Thời hạn thực hiện là {i * 5} ngày.", 475) + 14
    p.text(280, 810, f"Trang {n}", 10)
    return d, type_at(1, 60, 790, "Ghi chú: đã rà soát")


def tieng_sec():
    d = Pdf("Smlouva o dílo", lang="cs-CZ")
    p = d.page()
    heading(p, "SMLOUVA O DÍLO")
    y = p.wrap(60, 120, "Zhotovitel provede dílo na vlastní nebezpečí a předá je objednateli ve sjednané lhůtě. Příliš žluťoučký kůň úpěl ďábelské ódy.", 475)
    p.table(60, y + 10, (250, 150), [["Položka", "Cena"], ["Příslušenství", "24 990,50 Kč"]])
    return d, type_at(1, 60, 400, "Zkontrolováno")


def xoay_trang():
    d = Pdf("Trang xoay và nhiều khổ")
    for w, h, turn, t in ((595, 842, 0, "Trang một, khổ A4 dọc"), (595, 842, 90, "Trang hai, xoay 90 độ"), (842, 595, 0, "Trang ba, khổ A4 ngang"), (420, 595, 0, "Trang bốn, khổ A5"), (595, 842, 180, "Trang năm, xoay 180 độ"), (842, 1191, 270, "Trang sáu, khổ A3 xoay 270 độ")):
        p = d.page(w, h, turn)
        p.text(60, 80, t, 16)
        p.rect(40, 40, w - 80, h - 80, line=GREEN)
    d.keep["turns"] = [0, 90, 0, 0, 180, 270]
    return d, type_at(3, 60, 200, "Đã xem trang ngang")


def scan(name):
    """Ảnh quét 1 bit dựng sẵn, lưu kèm theo bộ mẫu. Trả về (rộng, cao, dữ liệu)."""
    raw = (HERE / f"images/{name}.bin").read_bytes()
    w, h = struct.unpack(">HH", raw[:4])
    out, row = bytearray(), (w + 7) // 8
    i = 4
    while i < len(raw):                                               # nén kiểu PackBits
        n = raw[i]
        if n < 128:
            out += raw[i + 1:i + 2 + n]
            i += n + 2
        else:
            out += raw[i + 1:i + 2] * (257 - n)
            i += 2
    assert len(out) == row * h, (len(out), row * h)
    return w, h, bytes(out)


SCANNED = ["GIẤY BIÊN NHẬN", "Tôi tên là Trần Đức Thắng, sinh năm 1985.", "Đã nhận của bà Phạm Thu Hà số tiền 3.500.000 đồng.", "Hẹn trả vào ngày 15 tháng 01 năm 2027.", "Hà Nội, ngày 27 tháng 12 năm 2026"]


def anh_quet():
    d = Pdf("Giấy biên nhận quét")
    w, h, data = scan("quet-vi")
    d.page().image(d.gray(w, h, data), 0, 0, *A4)
    w, h, data = scan("quet-cz")
    d.page().image(d.gray(w, h, data), 0, 0, *A4)
    d.keep["scanned"] = [SCANNED, SCANNED_CZ]
    d.keep["images"] = 2
    return d, None


SCANNED_CZ = ["POTVRZENÍ O PŘEVZETÍ", "Převzal jsem zásilku č. 2026-0125 dne 27. 12. 2026.", "Příslušenství k tiskárně, žlutá šňůra, papír.", "Podpis: Jiří Dvořák"]


def quet_co_chu():
    d = Pdf("Giấy biên nhận quét, có lớp chữ")
    w, h, data = scan("quet-vi")
    p = d.page()
    p.image(d.gray(w, h, data), 0, 0, *A4)
    for i, t in enumerate(SCANNED):
        p.text(70, 100 + 36 * i, t, 14, mode=3)
    d.keep["images"] = 1
    return d, None


def bieu_mau():
    d = Pdf("Đơn đăng ký có ô điền")
    p, fields = d.page(), []
    heading(p, "ĐƠN ĐĂNG KÝ KHÓA HỌC")

    def field(kind, name, box, value, more="", look=None):
        ref = p.note("Widget", box, f"/FT /{kind} /T {d.s(name)} /DA {d.s('/Regular 12 Tf 0 g')} /MK << /BC [0 0 0] >> {more}", look, record=False)
        fields.append(ref)
        d.keep.setdefault("fields", {})[name] = value
        return ref
    p.text(60, 130, "Họ và tên:")
    field("Tx", "HoTen", (150, 115, 300, 22), "Phạm Thu Hà", f"/V {d.s('Phạm Thu Hà')}", d.look("Phạm Thu Hà", 12, 22))
    p.text(60, 170, "Ghi chú:")
    field("Tx", "GhiChu", (150, 155, 300, 60), "", "/Ff 4096", "/Tx BMC EMC")
    p.text(60, 250, "Khóa học:")
    items = ("Tin học văn phòng", "Kế toán thực hành", "Tiếng Anh giao tiếp")
    field("Ch", "KhoaHoc", (150, 235, 300, 22), items[0], f"/Ff 131072 /Opt [{' '.join(d.s(i) for i in items)}] /V {d.s(items[0])}", d.look(items[0], 12, 22))
    d.keep["options"] = {"KhoaHoc": list(items)}
    none = "q 0 0 0 RG 1 w 0.5 0.5 15 15 re S Q"
    tick = none + " q 0 0 0 RG 1.5 w 3 8 m 7 3 l 13 13 l S Q"

    def button(name, box, state, on, more="", record=True):
        a, b = (d.stream(f"/Type /XObject /Subtype /Form /BBox [0 0 {box[2]} {box[3]}] /Resources << >>", x) for x in (tick, none))
        ref = p.note("Widget", box, f"{more} /MK << /BC [0 0 0] /CA {d.s('4')} >> /AS /{state} /AP << /N << /{on} {a} 0 R /Off {b} 0 R >> >>", record=False)
        if record:
            fields.append(ref)
            d.keep["fields"][name] = state
        return ref
    p.text(80, 290, "Tôi đồng ý với nội quy")
    button("DongY", (60, 278, 16, 16), "Yes", "Yes", f"/FT /Btn /T {d.s('DongY')} /V /Yes")
    p.text(80, 315, "Nhận tin qua thư điện tử")
    button("NhanTin", (60, 303, 16, 16), "Off", "Yes", f"/FT /Btn /T {d.s('NhanTin')} /V /Off")
    p.text(60, 350, "Ca học:")
    group = d.add("")
    kids = [button("Ca", (150 + 90 * i, 337, 16, 16), k if k == "Toi" else "Off", k, f"/Parent {group} 0 R", record=False) for i, k in enumerate(("Sang", "Chieu", "Toi"))]
    for i, t in enumerate(("Sáng", "Chiều", "Tối")):
        p.text(170 + 90 * i, 350, t)
    d.objs[group - 1] = f"<< /FT /Btn /Ff 49152 /T {d.s('CaHoc')} /V /Toi /Kids [{' '.join(f'{k} 0 R' for k in kids)}] >>"
    fields.append(group)
    d.keep["fields"]["CaHoc"] = "Toi"
    d.catalog = f"/AcroForm << /Fields [{' '.join(f'{f} 0 R' for f in fields)}] /DR << /Font {d.fonts} 0 R >> /DA {d.s('/Regular 12 Tf 0 g')} >>"
    return d, {"field": "GhiChu", "type": "Đi học buổi tối"}


def chu_thich():
    d = Pdf("Bản nháp có chú thích")
    p = d.page()
    heading(p, "BẢN NHÁP CẦN GÓP Ý")
    p.text(60, 130, "Câu này được tô sáng bằng bút vàng.")
    p.text(60, 160, "Câu này được gạch chân.")
    p.text(60, 190, "Câu này bị gạch bỏ.")
    who = lambda t: f"/T {d.s('Trần Thị Bình')} /Contents {d.s(t)} /M {d.s('D:20261227090000')}"  # noqa: E731
    for kind, y, color, t in (("Highlight", 118, "1 1 0", "Cần giữ câu này"), ("Underline", 148, "0 0.6 0", "Kiểm lại số liệu"), ("StrikeOut", 178, "1 0 0", "Bỏ câu này")):
        w, h, top = 230, 16, p.h - y
        look = {"Highlight": f"q /M gs {color} rg 0 0 {w} {h} re f Q", "Underline": f"{color} RG 1 w 0 1 m {w} 1 l S", "StrikeOut": f"{color} RG 1 w 0 7 m {w} 7 l S"}[kind]
        form = d.stream(f"/Type /XObject /Subtype /Form /BBox [0 0 {w} {h}] /Resources << /ExtGState << /M << /BM /Multiply >> >> >>", look)
        p.note(kind, (60, y, w, h), f"/C [{color}] /QuadPoints [60 {top} {60 + w} {top} 60 {top - h} {60 + w} {top - h}] {who(t)} /AP << /N {form} 0 R >>", text=t)
    p.note("Text", (480, 118, 20, 20), f"/Name /Comment /C [1 0.8 0] {who('Nhớ hỏi ý kiến phòng Kế toán')}", "1 0.8 0 rg 0 0 20 20 re f", text="Nhớ hỏi ý kiến phòng Kế toán")
    p.note("FreeText", (60, 230, 220, 26), f"/DA {d.s('/Regular 12 Tf 0.75 0.1 0.1 rg')} {who('Chèn bảng giá ở đây')}", d.look("Chèn bảng giá ở đây", 12, 26, color=RED), text="Chèn bảng giá ở đây")
    p.note("Square", (320, 230, 120, 60), f"/C [0 0.4 0.8] /BS << /W 2 >> {who('Khung cần thay ảnh')}", "0 0.4 0.8 RG 2 w 1 1 118 58 re S", text="Khung cần thay ảnh")
    p.note("Ink", (60, 300, 100, 40), f"/C [0.2 0.2 0.8] /InkList [[60 {p.h - 340} 90 {p.h - 300} 120 {p.h - 340} 160 {p.h - 300}]] {who('Ký nháy')}", "0.2 0.2 0.8 RG 2 w 0 0 m 30 40 l 60 0 l 100 40 l S", text="Ký nháy")
    p.note("Stamp", (380, 320, 130, 40), f"/Name /Draft {who('BẢN NHÁP')}", "0.75 0.1 0.1 RG 2 w 1 1 128 38 re S " + d.look("BẢN NHÁP", 18, 40, font="Bold", color=RED, x=14), text="BẢN NHÁP")
    return d, type_at(1, 60, 600, "Đã xem")


def dau_trang():
    d = Pdf("Sách có dấu trang")
    rows = []
    for c in range(1, 4):
        p = d.page()
        p.text(60, 80, f"Chương {c}", 20, font="Bold")
        rows.append((0, f"Chương {c}", len(d.pages)))
        for m in range(1, 3):
            p = d.page()
            p.text(60, 80, f"Mục {c}.{m}", 16, font="Bold")
            rows.append((1, f"Mục {c}.{m}", len(d.pages)))
    outline(d, rows)
    return d, type_at(2, 60, 200, "Đọc tới đây")


def outline(d, rows):
    """Dấu trang nhiều cấp. rows: (cấp, tên, số trang)."""
    d.keep["outline"] = [list(r) for r in rows]
    top, refs = d.add(""), [d.add("") for _ in rows]
    d.catalog += f" /Outlines {top} 0 R /PageMode /UseOutlines"

    def write(pages):
        parents, kids = [], {None: []}
        for i, (level, _, _) in enumerate(rows):
            parent = next((j for j in range(i - 1, -1, -1) if rows[j][0] < level), None)
            parents.append(parent)
            kids.setdefault(parent, []).append(i)
        for i, (_, name, page) in enumerate(rows):
            peers, mine = kids[parents[i]], kids.get(i, [])
            k = peers.index(i)
            more = (f" /Prev {refs[peers[k - 1]]} 0 R" if k else "") + (f" /Next {refs[peers[k + 1]]} 0 R" if k + 1 < len(peers) else "") + (f" /First {refs[mine[0]]} 0 R /Last {refs[mine[-1]]} 0 R /Count {len(mine)}" if mine else "")
            d.objs[refs[i] - 1] = f"<< /Title {d.s(name)} /Parent {refs[parents[i]] if parents[i] is not None else top} 0 R /Dest [{pages[page - 1]} 0 R /XYZ 0 800 0]{more} >>"
        d.objs[top - 1] = f"<< /Type /Outlines /First {refs[kids[None][0]]} 0 R /Last {refs[kids[None][-1]]} 0 R /Count {len(rows)} >>"
    d.later = [*getattr(d, "later", []), write]


def dinh_kem():
    d = Pdf("Hồ sơ có tệp đính kèm")
    d.page().text(60, 80, "Số liệu gốc nằm trong tệp đính kèm so-lieu.csv.")
    data = "mã,tên,giá\n001,Bút bi,3500\n002,Sổ tay,42000\n".encode("utf-8")
    file = d.stream(f"/Type /EmbeddedFile /Subtype /text#2Fcsv /Params << /Size {len(data)} >>", data)
    spec = d.add(f"<< /Type /Filespec /F {d.s('so-lieu.csv')} /UF {d.s('số liệu.csv')} /Desc {d.s('Số liệu gốc')} /EF << /F {file} 0 R >> >>")
    d.catalog = f"/Names << /EmbeddedFiles << /Names [{d.s('so-lieu.csv')} {spec} 0 R] >> >> /PageMode /UseAttachments"
    d.keep["attached"] = {"số liệu.csv": hashlib.sha256(data).hexdigest()}
    return d, type_at(1, 60, 200, "Đã kiểm tệp đính kèm")


def lien_ket():
    d = Pdf("Guide with links", lang="en-US")
    a, b = d.page(612, 792), d.page(612, 792)
    a.text(60, 80, "User guide", 20, font="Bold")
    a.text(60, 130, "Go to chapter 2", color=BLUE)
    a.text(60, 160, "Visit example.com", color=BLUE)
    b.text(60, 80, "Chapter 2", 20, font="Bold")
    inside = a.note("Link", (60, 118, 110, 16), "", record=False)
    d.later = [lambda refs: d.objs.__setitem__(inside - 1, d.objs[inside - 1].replace("/F 4", f"/F 4 /Border [0 0 0] /Dest [{refs[1]} 0 R /Fit]"))]
    a.note("Link", (60, 148, 120, 16), f"/Border [0 0 0] /A << /S /URI /URI {d.s('https://example.com/help?topic=1&page=2')} >>", record=False)
    d.keep["links"] = ["page 2", "https://example.com/help?topic=1&page=2"]
    return d, type_at(1, 60, 260, "Checked")


def mat_khau():
    d = Pdf("Bảng lương có mật khẩu mở", version="2.0", lock=lambda i: Aes256("matkhau123", "chuso456", -1084, i))
    p = d.page()
    heading(p, "BẢNG LƯƠNG THÁNG 12")
    p.table(60, 110, (200, 150), [["Họ và tên", "Thực lĩnh"], ["Nguyễn Văn An", "18.250.000"], ["Trần Thị Bình", "9.875.000"]])
    d.keep["password"] = {"open": "matkhau123", "owner": "chuso456"}
    d.keep["cipher"] = "AES-256"
    return d, None


def han_che():
    d = Pdf("Tài liệu chỉ cho đọc", lock=lambda i: Rc4("", "chuso456", -3904, i))
    p = d.page()
    heading(p, "TÀI LIỆU NỘI BỘ")
    p.text(60, 120, "Tệp này mở không cần mật khẩu nhưng chủ tệp không cho in và không cho sửa.")
    d.keep["password"] = {"open": "", "owner": "chuso456"}
    d.keep["cipher"] = "RC4-128"
    d.keep["allowed"] = {"print": False, "modify": False, "copy": False}
    return d, None


def chu_ky():
    """Ký rời kiểu PKCS#7. Chữ ký được tạo một lần bằng chứng thư thử, lưu trong chu-ky.txt; đổi nội dung tệp thì phải ký lại."""
    d = Pdf("Biên bản đã ký số")
    p = d.page()
    heading(p, "BIÊN BẢN NGHIỆM THU")
    p.text(60, 120, "Hai bên thống nhất nghiệm thu khối lượng đợt 2, giá trị 125.000.000 đồng.")
    p.text(60, 145, "Biên bản này được ký số bằng chứng thư thử, không có giá trị pháp lý.")
    look = "0.04 0.35 0.3 RG 1 w 1 1 218 58 re S " + d.look("Ký bởi: NGUYEN VAN AN (THU)", 11, 60, color=GREEN)
    size = 6000
    value = d.add(f"<< /Type /Sig /Filter /Adobe.PPKLite /SubFilter /adbe.pkcs7.detached /Name {d.s('NGUYEN VAN AN (THU)')} /Reason {d.s('Nghiệm thu')} /M {d.s('D:20261227090000+07' + chr(39) + '00' + chr(39))} /ByteRange [0 0000000000 0000000000 0000000000] /Contents <{'0' * size}> >>")
    ref = p.note("Widget", (60, 200, 220, 60), f"/FT /Sig /T {d.s('ChuKy1')} /V {value} 0 R", look, record=False)
    d.catalog = f"/AcroForm << /Fields [{ref} 0 R] /SigFlags 3 >>"
    d.keep["signatures"] = [{"field": "ChuKy1", "name": "NGUYEN VAN AN (THU)", "covers": "whole"}]
    make = d.bytes

    def signed(**how):
        raw = bytearray(make(**how))
        a = raw.index(b"/Contents <" + b"0" * 64) + len(b"/Contents ")
        b = a + size + 2
        ranges = f"/ByteRange [0 {a:010} {b:010} {len(raw) - b:010}]".encode()
        k = raw.index(b"/ByteRange [0 0")
        raw[k:k + len(ranges)] = ranges
        d.to_sign = bytes(raw[:a] + raw[b:])
        path = HERE / "chu-ky.txt"
        blob = base64.b64decode(path.read_text(encoding="ascii")) if path.is_file() else b""
        raw[a + 1:a + 1 + 2 * len(blob)] = blob.hex().upper().encode()
        return bytes(raw)
    d.bytes = signed
    return d, None


def icc():
    """Hồ sơ màu sRGB tối giản: ba màu gốc, điểm trắng D50, gamma 2,2."""
    fixed = lambda *v: b"".join(struct.pack(">i", round(x * 65536)) for x in v)  # noqa: E731
    text = b"sRGB"
    tags = [(b"desc", b"desc\0\0\0\0" + struct.pack(">I", 5) + text + b"\0" + bytes(8) + bytes(3) + bytes(67)), (b"cprt", b"text\0\0\0\0CC0\0"), (b"wtpt", b"XYZ \0\0\0\0" + fixed(0.9642, 1, 0.8249))]
    tags += [(k, b"XYZ \0\0\0\0" + fixed(*v)) for k, v in ((b"rXYZ", (0.4361, 0.2225, 0.0139)), (b"gXYZ", (0.3851, 0.7169, 0.0971)), (b"bXYZ", (0.1431, 0.0606, 0.7141)))]
    tags += [(k, b"curv\0\0\0\0" + struct.pack(">IH", 1, round(2.2 * 256)) + b"\0\0") for k in (b"rTRC", b"gTRC", b"bTRC")]
    at, table, body = 128 + 4 + 12 * len(tags), b"", b""
    for k, v in tags:
        v += bytes(-len(v) % 4)
        table += k + struct.pack(">II", at + len(body), len(v))
        body += v
    rest = struct.pack(">I", len(tags)) + table + body
    head = struct.pack(">I4sI4s4s4s", 128 + len(rest), bytes(4), 0x02100000, b"mntr", b"RGB ", b"XYZ ") + struct.pack(">6H", 2026, 12, 27, 0, 0, 0) + b"acsp" + bytes(28) + fixed(0.9642, 1, 0.8249) + bytes(48)
    return head + rest


def luu_tru():
    d = Pdf("Báo cáo lưu trữ PDF/A-2a có gắn thẻ")
    p = d.page()
    p.text(60, 80, "Báo cáo lưu trữ", 20, font="Bold", tag="H1")
    p.text(60, 120, "Tệp này theo chuẩn PDF/A-2a, chữ có gắn thẻ để trình đọc màn hình đọc được.", tag="P")
    p.text(60, 145, "Đoạn thứ hai của báo cáo.", tag="P")
    xmp = ('<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?><x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description rdf:about="" xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:pdf="http://ns.adobe.com/pdf/1.3/" xmlns:xmp="http://ns.adobe.com/xap/1.0/">'
           f'<pdfaid:part>2</pdfaid:part><pdfaid:conformance>A</pdfaid:conformance><dc:title><rdf:Alt><rdf:li xml:lang="x-default">{d.title}</rdf:li></rdf:Alt></dc:title><dc:creator><rdf:Seq><rdf:li>Nguyễn Văn An</rdf:li></rdf:Seq></dc:creator><pdf:Producer>RaiivbovvOffice test corpus</pdf:Producer><xmp:CreateDate>2026-12-27T09:00:00+07:00</xmp:CreateDate></rdf:Description></rdf:RDF></x:xmpmeta><?xpacket end="w"?>')
    meta = d.stream("/Type /Metadata /Subtype /XML", xmp.encode("utf-8"))
    profile = d.stream("/N 3 /Alternate /DeviceRGB", icc())
    root, parents = d.add(""), d.add("")

    def write(refs):
        kids = [d.add(f"<< /Type /StructElem /S /{t} /P {root} 0 R /Pg {refs[0]} 0 R /K {i} >>") for i, (t, _) in enumerate(p.marks)]
        d.objs[root - 1] = f"<< /Type /StructTreeRoot /K [{' '.join(f'{k} 0 R' for k in kids)}] /ParentTree {parents} 0 R /ParentTreeNextKey 1 >>"
        d.objs[parents - 1] = f"<< /Nums [0 [{' '.join(f'{k} 0 R' for k in kids)}]] >>"
    d.later, p.entry = [write], "/StructParents 0 /Tabs /S"
    d.catalog = f"/Metadata {meta} 0 R /MarkInfo << /Marked true >> /StructTreeRoot {root} 0 R /ViewerPreferences << /DisplayDocTitle true >> /OutputIntents [<< /Type /OutputIntent /S /GTS_PDFA1 /OutputConditionIdentifier {d.s('sRGB')} /DestOutputProfile {profile} 0 R >>]"
    d.keep["tags"] = ["H1", "P", "P"]
    d.keep["pdfa"] = "2A"
    return d, None


def nhieu_lop():
    d = Pdf("Bản vẽ có lớp")
    p = d.page(842, 595)
    a, b = (d.add(f"<< /Type /OCG /Name {d.s(t)} >>") for t in ("Tường", "Đường điện"))
    p.more = f"/Properties << /L1 {a} 0 R /L2 {b} 0 R >>"
    p.op("/OC /L1 BDC")
    p.rect(100, 100, 400, 300, line=BLACK, width=3)
    p.text(110, 130, "Phòng khách")
    p.op("EMC")
    p.op("/OC /L2 BDC")
    p.line(100, 250, 500, 250, 2, RED)
    p.text(110, 245, "Dây 2 x 2,5 mm", color=RED)
    p.op("EMC")
    d.catalog = f"/OCProperties << /OCGs [{a} 0 R {b} 0 R] /D << /ON [{a} 0 R] /OFF [{b} 0 R] /Order [{a} 0 R {b} 0 R] >> >>"
    d.keep["layers"] = {"Tường": True, "Đường điện": False}
    return d, None


def gom_luong():
    d = Pdf("Tệp có bảng tra dạng luồng", version="1.5")
    p = d.page()
    heading(p, "TỆP GOM ĐỐI TƯỢNG")
    p.text(60, 120, "Đối tượng nằm trong luồng, bảng tra cũng là luồng, như tệp do Word và Acrobat tạo.")
    make = d.bytes
    d.bytes = lambda: make(packed=True)
    return d, type_at(1, 60, 200, "Đã xem")


def hong_bang_tra():
    d = Pdf("Tệp hỏng bảng tra")
    p = d.page()
    heading(p, "TỆP TẢI DỞ, BẢNG TRA SAI")
    p.text(60, 120, "Trình đọc phải tự dò lại vị trí đối tượng và vẫn mở được.")
    make = d.bytes
    d.bytes = lambda: make(broken=True)
    d.keep["damaged"] = True
    return d, type_at(1, 60, 200, "Đã mở được")


def phong_cu():
    d = Pdf("Tệp in từ văn bản phông TCVN3")
    p = d.page()
    lines = ["Cộng hòa xã hội chủ nghĩa Việt Nam", "Độc lập - Tự do - Hạnh phúc", "Giấy ủy quyền nhận lương hưu"]
    for i, t in enumerate(lines):
        p.text(60, 90 + 30 * i, t, 14)
    p.lines = [tcvn3(t) for t in lines]
    d.keep["unicode"] = lines
    make = d.bytes
    d.bytes = lambda: make(legacy=True)
    return d, None


def dai():
    d = Pdf("Danh mục một trăm năm mươi trang")
    rows = []
    for n in range(1, 151):
        p = d.page()
        p.text(60, 60, f"Danh mục hàng hóa, trang {n}", 14, font="Bold")
        for i in range(30):
            k = (n - 1) * 30 + i + 1
            p.text(60, 90 + 23 * i, f"{k:05}   Hàng hóa số {k}   {1000 + k * 37 % 90000:,} ₫".replace(",", "."), 11)
        if n % 25 == 1:
            rows.append((0, f"Từ trang {n}", n))
    outline(d, rows)
    return d, type_at(75, 60, 800, "Đã đối chiếu tới đây")


def ban_ve():
    d = Pdf("Bản vẽ khổ A1")
    p = d.page(2384, 1684)
    shade = d.add("<< /ShadingType 2 /ColorSpace /DeviceRGB /Coords [100 0 2284 0] /Function << /FunctionType 2 /Domain [0 1] /C0 [0.9 0.96 0.94] /C1 [1 0.9 0.7] /N 1 >> /Extend [true true] >>")
    p.more = f"/Shading << /S1 {shade} 0 R >> /ExtGState << /G1 << /ca 0.4 >> >>"
    p.op("q", 100, 100, 2184, 1484, "re W n /S1 sh Q")
    for i in range(110):
        p.line(100 + 20 * i, 100, 100 + 20 * i, 1584, 0.25 if i % 5 else 0.9, (0.6, 0.6, 0.6))
    for i in range(75):
        p.line(100, 100 + 20 * i, 2284, 100 + 20 * i, 0.25 if i % 5 else 0.9, (0.6, 0.6, 0.6))
    p.op("q /G1 gs")
    p.rect(500, 400, 900, 600, fill=GREEN, line=BLACK, width=4)
    p.rect(1000, 700, 700, 500, fill=(1, 0.7, 0.3), line=BLACK, width=4)
    p.op("Q")
    p.text(150, 180, "MẶT BẰNG TẦNG 1, TỶ LỆ 1:100", 48, font="Bold")
    photo = d.stream("/Type /XObject /Subtype /Image /Width 48 /Height 32 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode", JPEG)
    p.image(photo, 1900, 1200, 300, 200)
    d.keep["images"] = 1
    return d, None


def phu(title, note, how=None, pages=1, after=lambda b: b):
    """Tệp phụ: cùng nội dung, khác cách đóng gói."""
    d = Pdf(title)
    for n in range(1, pages + 1):
        p = d.page()
        heading(p, title.upper())
        p.text(60, 120, f"Trang {n}. {note}", tag="P" if (how or {}).get("hybrid") else "")
    if (how or {}).get("hybrid"):
        root, leaf = d.add(""), d.add("")
        d.objs[root - 1] = f"<< /Type /StructTreeRoot /K [{leaf} 0 R] >>"
        d.later = [lambda refs: d.objs.__setitem__(leaf - 1, f"<< /Type /StructElem /S /P /P {root} 0 R /Pg {refs[0]} 0 R /K 0 >>")]
        d.hidden, d.catalog, d.keep["tags"] = [root, leaf], f"/MarkInfo << /Marked true >> /StructTreeRoot {root} 0 R", ["P"]
    make = d.bytes
    d.bytes = lambda: after(make(**(how or {})))
    return d, type_at(1, 60, 200, "Đã thêm dòng này")


# Ngoài 120 tệp chính: những kiểu PDF dễ mất nội dung khi sửa rồi lưu
EXTRA = [
    ("PHU-PDF-01", "sai-dia-chi", lambda: phu("Tệp sai địa chỉ bảng tra", "Đối tượng nằm trong luồng, địa chỉ bảng tra bị lệch.", dict(packed=True), after=lambda b: re.sub(rb"startxref\n\d+", b"startxref\n11", b)), 0, "đối tượng trong luồng, địa chỉ bảng tra sai"),
    ("PHU-PDF-02", "kieu-word", lambda: phu("Tệp kiểu Word", "Vừa có bảng tra thường vừa có bảng tra dạng luồng.", dict(hybrid=True)), 0, "bảng tra lai như Word xuất ra"),
    ("PHU-PDF-03", "rac-o-dau", lambda: phu("Tệp có rác ở đầu", "Vài byte lạ đứng trước phần đầu tệp.", after=lambda b: b"HTTP/1.1 200 OK\r\n\r\n" + b), 0, "byte lạ trước %PDF"),
    ("PHU-PDF-04", "cay-trang-long", lambda: phu("Tệp có cây trang lồng", "Khổ giấy và phông thừa hưởng từ nút cha.", dict(nested=True), pages=5), 0, "cây trang hai tầng, thuộc tính thừa hưởng"),
]
FILES = [
    ("PDF-01", "phieu-thu", phieu_thu, 1, "chữ và bảng, hai trang"), ("PDF-02", "hop-dong", hop_dong, 1, "15 điều, tự ngắt trang"), ("PDF-03", "smlouva-cz", tieng_sec, 0, "tiếng Séc"), ("PDF-04", "trang-xoay-nhieu-kho", xoay_trang, 1, "sáu trang xoay và khác khổ"), ("PDF-05", "giay-quet", anh_quet, 1, "ảnh quét, cần nhận dạng chữ"),
    ("PDF-06", "giay-quet-co-chu", quet_co_chu, 0, "ảnh quét kèm lớp chữ ẩn"), ("PDF-07", "don-dang-ky", bieu_mau, 1, "biểu mẫu: chữ, danh sách, hộp chọn, nút tròn"), ("PDF-08", "ban-nhap-chu-thich", chu_thich, 1, "tám loại chú thích"), ("PDF-09", "sach-dau-trang", dau_trang, 0, "dấu trang hai cấp"), ("PDF-10", "ho-so-dinh-kem", dinh_kem, 0, "tệp đính kèm"),
    ("PDF-11", "guide-links-en", lien_ket, 0, "liên kết trong và ngoài, khổ Letter"), ("PDF-12", "bang-luong-mat-khau", mat_khau, 1, "mật khẩu mở, AES-256"), ("PDF-13", "chi-doc", han_che, 0, "hạn chế in và sửa, RC4"), ("PDF-14", "bien-ban-da-ky", chu_ky, 1, "chữ ký số"), ("PDF-15", "luu-tru-pdfa", luu_tru, 0, "PDF/A-2a, gắn thẻ"),
    ("PDF-16", "ban-ve-co-lop", nhieu_lop, 0, "hai lớp, một lớp tắt"), ("PDF-17", "bang-tra-dang-luong", gom_luong, 0, "đối tượng nén theo luồng"), ("PDF-18", "hong-bang-tra", hong_bang_tra, 1, "bảng tra sai, phải tự dò"), ("PDF-19", "phong-tcvn3", phong_cu, 0, "chữ sao chép ra mã TCVN3"), ("PDF-20", "danh-muc-150-trang", dai, 0, "150 trang, dấu trang"), ("PDF-21", "ban-ve-a1", ban_ve, 0, "khổ A1, chuyển màu, trong suốt"),
]
