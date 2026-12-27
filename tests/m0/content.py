#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Đọc nội dung tài liệu bằng mã riêng, không nhờ bộ chuyển của bản đang thử, rồi so hai tệp.

    python tests/m0/content.py <tệp>                 in nội dung đọc được
    python tests/m0/content.py <tệp gốc> <tệp đổi>   so, chỉ ra từng khác biệt; mã 1 khi có khác biệt

DOCX, ODT, RTF, XLSX, ODS, PPTX, ODP đọc thẳng từ tệp; PDF đọc bằng PDFium, ảnh trong PDF đếm bằng pypdf.
Chữ được so nguyên văn, kể cả khoảng trắng giữa các từ. Dấu cách và xuống dòng liền nhau được gộp làm một, vì
trang PDF tự ngắt dòng.
"""
import json
import posixpath
import re
import sys
import unicodedata
import zipfile
from pathlib import Path
from xml.etree import ElementTree

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
OFFICE = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
TEXT = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
TABLE = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
DRAW = "{urn:oasis:names:tc:opendocument:xmlns:drawing:1.0}"
STYLE = "{urn:oasis:names:tc:opendocument:xmlns:style:1.0}"
XLINK = "{http://www.w3.org/1999/xlink}"
CONFIG = "{urn:oasis:names:tc:opendocument:xmlns:config:1.0}"


class Unreadable(Exception):
    """Tệp hỏng hoặc không đúng định dạng: là lỗi của tệp, không phải của trình thử."""


def flat(text):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()


def column(n):
    out = ""
    while n:
        n, r = divmod(n - 1, 26)
        out = chr(65 + r) + out
    return out


class Package:
    def __init__(self, path):
        self.zip = zipfile.ZipFile(path)
        bad = self.zip.testzip()
        if bad:
            raise Unreadable(f"{bad} sai mã CRC")
        self.names = set(self.zip.namelist())

    def xml(self, name):
        if name not in self.names:
            raise Unreadable(f"thiếu {name}")
        return ElementTree.fromstring(self.zip.read(name))

    def rels(self, part):
        folder, base = posixpath.split(part)
        name = f"{folder}/_rels/{base}.rels" if folder else f"_rels/{base}.rels"
        if name not in self.names:
            return {}
        return {r.get("Id"): posixpath.normpath(posixpath.join(folder, r.get("Target"))) if not r.get("Target", "").startswith("/") else r.get("Target")[1:]
                for r in self.xml(name).iter(REL + "Relationship") if r.get("TargetMode") != "External"}

    def filled(self, name):
        return name in self.names and self.zip.getinfo(name).file_size > 0


def word_text(p):
    out = []
    for e in p.iter():
        if e.tag == W + "t":
            out.append(e.text or "")
        elif e.tag == W + "tab" and e.get(W + "val") is None:
            out.append("\t")
        elif e.tag in (W + "br", W + "cr"):
            out.append("\n")
    return "".join(out)


def read_docx(path):
    z = Package(path)
    rels, root = z.rels("word/document.xml"), z.xml("word/document.xml")
    body = root.find(W + "body")
    if body is None:
        raise Unreadable("không có thân văn bản")

    def blocks(parent):
        for e in parent:
            if e.tag == W + "p":
                yield ["p", word_text(e)]
            elif e.tag == W + "tbl":
                yield ["t", [[" ".join(filter(None, (word_text(p) for p in c.iter(W + "p")))) for c in r.findall(W + "tc")] for r in e.findall(W + "tr")]]
            elif e.tag in (W + "sdt", W + "sdtContent", W + "ins"):
                yield from blocks(e)

    def edge(tag):
        out = []
        for ref in body.iter(W + tag + "Reference"):
            part = rels.get(ref.get(R + "id"))
            if part in z.names:
                out += [t for t in (word_text(p) for p in z.xml(part).iter(W + "p")) if t.strip()]
        return out
    images = sum(z.filled(rels.get(b.get(R + "embed"), "")) for b in root.iter(A + "blip"))
    return {"kind": "text", "blocks": list(blocks(body)), "header": edge("header"), "footer": edge("footer"), "images": images}


def odf_text(e):
    out = [e.text or ""]
    for c in e:
        if c.tag == TEXT + "s":
            out.append(" " * int(c.get(TEXT + "c", 1)))
        elif c.tag == TEXT + "tab":
            out.append("\t")
        elif c.tag == TEXT + "line-break":
            out.append("\n")
        elif c.tag not in (DRAW + "frame", OFFICE + "annotation", TEXT + "note"):
            out.append(odf_text(c))
        out.append(c.tail or "")
    return "".join(out)


def odf_body(z, kind):
    root = z.xml("content.xml")
    body = root.find(f"{OFFICE}body/{OFFICE}{kind}")
    if body is None:
        raise Unreadable(f"content.xml không có phần {kind}")
    return body


def read_odt(path):
    z = Package(path)
    body = odf_body(z, "text")

    def blocks(parent):
        for e in parent:
            if e.tag in (TEXT + "p", TEXT + "h"):
                yield ["p", odf_text(e)]
            elif e.tag == TABLE + "table":
                yield ["t", [[" ".join(filter(None, (odf_text(p) for p in c.iter(TEXT + "p")))) for c in r if c.tag == TABLE + "table-cell"] for r in e.iter(TABLE + "table-row")]]
            elif e.tag in (TEXT + "section", TEXT + "list", TEXT + "list-item", TEXT + "soft-page-break"):
                yield from blocks(e)

    def edge(tag):
        if "styles.xml" not in z.names:
            return []
        # Mỗi kiểu trang mang một bản của cùng đầu trang, nên bỏ phần lặp
        return list(dict.fromkeys(t for h in z.xml("styles.xml").iter(STYLE + tag) for t in (odf_text(p) for p in h.iter(TEXT + "p")) if t.strip()))
    images = sum(z.filled(i.get(XLINK + "href", "")) for i in body.iter(DRAW + "image"))
    return {"kind": "text", "blocks": list(blocks(body)), "header": edge("header"), "footer": edge("footer"), "images": images}


SKIPPED = {"fonttbl", "colortbl", "stylesheet", "info", "listtable", "listoverridetable", "rsidtbl", "themedata", "colorschememapping",
           "latentstyles", "datastore", "generator", "xmlnstbl", "fldinst", "nonshppict", "userprops", "pgdsctbl", "sp", "bkmkstart", "bkmkend"}
EDGES = {"header": "header", "headerr": "header", "headerl": "header", "headerf": "header",
         "footer": "footer", "footerr": "footer", "footerl": "footer", "footerf": "footer"}
SIGNS = {"tab": "\t", "line": "\n", "emdash": "—", "endash": "–", "bullet": "•", "lquote": "‘", "rquote": "’", "ldblquote": "“", "rdblquote": "”"}


def read_rtf(path):
    """Bộ đọc RTF tối thiểu theo đặc tả 1.9: nhóm, từ khóa, chữ Unicode, bảng, đầu và chân trang, ảnh."""
    data = Path(path).read_bytes()
    if not data.startswith(b"{\\rtf"):
        raise Unreadable("không bắt đầu bằng {\\rtf")
    out = {"kind": "text", "blocks": [], "header": [], "footer": [], "images": 0}
    state, stack = {"uc": 1, "to": "body"}, []
    text, cells, rows, i, skip, star = [], [], [], 0, 0, False
    token = re.compile(rb"\\([a-zA-Z]+)(-?\d+)? ?|\\'([0-9a-fA-F]{2})|\\([^a-zA-Z])|([{}])|([^\\{}\r\n]+)|[\r\n]+")

    def put(s):
        if state["to"] in ("body", "header", "footer"):
            text.append(s)

    def end_paragraph():
        nonlocal text, rows
        line, text = "".join(text), []
        if state["to"] == "body":
            if rows:
                out["blocks"].append(["t", rows])
                rows = []
            out["blocks"].append(["p", line])
        elif state["to"] in ("header", "footer") and line.strip():
            out[state["to"]].append(line)
    while i < len(data):
        m = token.match(data, i)
        if not m:
            raise Unreadable(f"không hiểu byte thứ {i}")
        i = m.end()
        word, number, hexa, sign, brace, plain = m.groups()
        if brace == b"{":
            stack.append(dict(state))
            star, skip = False, 0
        elif brace == b"}":
            if not stack:
                raise Unreadable(f"thừa ngoặc đóng ở byte {i}")
            if state["to"] in ("header", "footer") and stack[-1]["to"] != state["to"] and text:
                end_paragraph()
            state, skip = stack.pop(), 0
            if not stack:
                break                                                 # hết nhóm ngoài cùng, phần sau chỉ là byte 0 đệm
        elif word:
            w, n = word.decode(), int(number) if number else None
            if w == "bin":
                i += n or 0
            elif w == "u" and n is not None:
                put(chr(n % 65536))
                skip = state["uc"]
            elif w == "uc":
                state["uc"] = n
            elif w == "pict":
                out["images"] += state["to"] != "skip"
                state["to"] = "skip"
            elif w in SKIPPED:
                state["to"] = "skip"
            elif w in EDGES and state["to"] != "skip":
                state["to"] = EDGES[w]
            elif star and w not in ("shppict", "shpinst"):
                state["to"] = "skip"
            elif w in SIGNS:
                put(SIGNS[w])
            elif w == "par":
                end_paragraph()
            elif w == "cell":
                cells.append("".join(text))
                text = []
            elif w == "row":
                rows.append(cells)
                cells = []
            star = False
        elif sign == b"*":
            star = True
        elif sign:
            if skip:
                skip -= 1
            else:
                put({b"~": "\u00a0", b"_": "\u2011", b"-": "", b"\n": "\n", b"\r": "\n"}.get(sign, sign.decode("latin-1")))
        elif hexa:
            if skip:
                skip -= 1
            else:
                put(bytes([int(hexa, 16)]).decode("cp1252", "replace"))
        elif plain:
            s = plain.decode("latin-1")
            put(s[skip:])
            skip = max(0, skip - len(s))
    if stack:
        raise Unreadable(f"tệp bị cắt: còn {len(stack)} ngoặc chưa đóng")
    if rows:
        out["blocks"].append(["t", rows])
    if "".join(text).strip():
        end_paragraph()
    return out


def number(v):
    return round(float(v), 9)


def read_xlsx(path):
    import datetime
    import openpyxl
    epoch = datetime.datetime(1899, 12, 30)

    def plain(v):
        if isinstance(v, bool):
            return ["bool", v]
        if isinstance(v, datetime.datetime):
            return ["number", number((v - epoch).total_seconds() / 86400)]
        if isinstance(v, datetime.date):
            return ["number", number((v - epoch.date()).days)]
        if isinstance(v, (int, float)):
            return ["number", number(v)]
        return ["text", str(v)]
    try:
        formulas, values = openpyxl.load_workbook(path), openpyxl.load_workbook(path, data_only=True)
    except (LookupError, ValueError, TypeError, zipfile.BadZipFile, ElementTree.ParseError) as e:
        raise Unreadable(f"{type(e).__name__}: {e}")
    out = []
    for ws in formulas:
        cells = {}
        for row in ws.iter_rows():
            for c in row:
                if c.value is None:
                    continue
                if c.data_type == "f":
                    v = values[ws.title][c.coordinate].value
                    text = c.value if isinstance(c.value, str) else getattr(c.value, "text", "")
                    cells[c.coordinate] = {"formula": text.lstrip("="), "value": None if v is None else plain(v)}
                else:
                    cells[c.coordinate] = {"value": plain(c.value)}
        out.append({"name": ws.title, "cells": cells, "merged": sorted(str(r) for r in ws.merged_cells.ranges),
                    "freeze": ws.freeze_panes, "charts": len(ws._charts)})
    return {"kind": "sheet", "sheets": out}


def of_formula(text):
    """Công thức OpenFormula viết lại theo kiểu Excel: [.C3] thành C3, dấu ; thành dấu phẩy."""
    text = re.sub(r"^(?:of|oooc|msoxl):=?|^=", "", text or "")
    text = re.sub(r"\[(?:\$?('[^']*'|[^.\[\]':]*))?\.([$A-Z0-9]+)(?::(?:[^.\]]*)\.([$A-Z0-9]+))?\]",
                  lambda m: (m[1] + "!" if m[1] else "") + m[2] + (":" + m[3] if m[3] else ""), text)
    parts = re.split(r'("[^"]*")', text)
    return "".join(p if i % 2 else p.replace(";", ",") for i, p in enumerate(parts))


def read_ods(path):
    z, out = Package(path), []
    body, frozen = odf_body(z, "spreadsheet"), {}
    if "settings.xml" in z.names:
        for table in z.xml("settings.xml").iter(CONFIG + "config-item-map-entry"):
            items = {i.get(CONFIG + "name"): (i.text or "") for i in table.findall(CONFIG + "config-item")}
            x, y = (int(items.get(k + "SplitPosition") or 0) if items.get(k + "SplitMode") == "2" else 0 for k in ("Horizontal", "Vertical"))
            if table.get(CONFIG + "name") and (x or y):
                frozen[table.get(CONFIG + "name")] = f"{column(x + 1)}{y + 1}"
    for t in body.findall(TABLE + "table"):
        cells, merged, r = {}, [], 0
        for row in t.iter(TABLE + "table-row"):
            repeat_row, c = int(row.get(TABLE + "number-rows-repeated", 1)), 0
            for cell in row:
                if cell.tag not in (TABLE + "table-cell", TABLE + "covered-table-cell"):
                    continue
                repeat, kind = int(cell.get(TABLE + "number-columns-repeated", 1)), cell.get(OFFICE + "value-type")
                formula = cell.get(TABLE + "formula")
                across, down = int(cell.get(TABLE + "number-columns-spanned", 1)), int(cell.get(TABLE + "number-rows-spanned", 1))
                if across > 1 or down > 1:
                    merged.append(f"{column(c + 1)}{r + 1}:{column(c + across)}{r + down}")
                if kind or formula:
                    if kind in ("float", "currency", "percentage"):
                        v = cell.get(OFFICE + "value")
                        value = ["number", number(v)] if v else None
                    elif kind == "boolean":
                        value = ["bool", cell.get(OFFICE + "boolean-value") == "true"]
                    elif kind == "date":
                        value = ["date", cell.get(OFFICE + "date-value")]
                    else:
                        value = ["text", "\n".join(odf_text(p) for p in cell.findall(TEXT + "p"))]
                    if kind in (None, "string") and formula and not value[1]:
                        value = None
                    item = {"formula": of_formula(formula), "value": value} if formula else {"value": value}
                    for k in range(min(repeat, 64)):
                        for j in range(min(repeat_row, 64)):
                            cells[f"{column(c + k + 1)}{r + j + 1}"] = item
                c += repeat
            r += repeat_row
        name = t.get(TABLE + "name")
        charts = sum(1 for o in t.iter(DRAW + "object") if z.filled(posixpath.normpath(o.get(XLINK + "href", "")) + "/content.xml"))
        out.append({"name": name, "cells": cells, "merged": sorted(merged), "freeze": frozen.get(name), "charts": charts})
    return {"kind": "sheet", "sheets": out}


def read_pptx(path):
    z = Package(path)
    rels, root = z.rels("ppt/presentation.xml"), z.xml("ppt/presentation.xml")
    slides = [rels.get(s.get(R + "id")) for s in root.iter(P + "sldId")]
    if any(s not in z.names for s in slides):
        raise Unreadable("danh sách trang chiếu trỏ tới tệp không có")

    def text(p):
        return "".join("\n" if e.tag == A + "br" else e.text or "" for e in p.iter() if e.tag in (A + "t", A + "br"))
    out = [[t for t in (text(p) for p in z.xml(s).iter(A + "p")) if t.strip()] for s in slides]
    return {"kind": "slides", "slides": out}


def read_odp(path):
    body = odf_body(Package(path), "presentation")
    return {"kind": "slides", "slides": [[t for f in page.findall(DRAW + "frame") + page.findall(DRAW + "custom-shape")
                                          for t in (odf_text(p) for p in f.iter(TEXT + "p")) if t.strip()] for page in body.findall(DRAW + "page")]}


def read_pdf(path):
    import pypdf
    import pypdfium2
    try:
        doc = pypdfium2.PdfDocument(str(path))
    except pypdfium2.PdfiumError as e:
        raise Unreadable(f"PDFium: {e}")
    try:
        pages = []
        for page in doc:
            w, h = page.get_size()
            pages.append({"lines": page.get_textpage().get_text_bounded().splitlines(), "size": [round(w), round(h)], "objects": len(list(page.get_objects()))})
    finally:
        doc.close()
    images = 0
    try:
        reader = pypdf.PdfReader(str(path), strict=False)
        for n in range(1, len(reader.xref_objStm) + sum(map(len, reader.xref.values())) + 1):
            try:
                o = reader.get_object(n)
            except Exception:
                continue
            images += isinstance(o, pypdf.generic.StreamObject) and o.get("/Subtype") == "/Image"
    except pypdf.errors.PdfReadError as e:
        raise Unreadable(f"pypdf: {e}")
    return {"kind": "pages", "pages": pages, "images": images}


READERS = {".docx": read_docx, ".odt": read_odt, ".rtf": read_rtf, ".xlsx": read_xlsx, ".ods": read_ods, ".pptx": read_pptx, ".odp": read_odp, ".pdf": read_pdf}


def read(path):
    path = Path(path)
    reader = READERS.get(path.suffix.lower())
    if not reader:
        raise Unreadable(f"chưa có bộ đọc cho {path.suffix}")
    try:
        return reader(path)
    except (Unreadable, ImportError):
        raise
    except (zipfile.BadZipFile, ElementTree.ParseError, LookupError, OSError, ValueError) as e:
        raise Unreadable(f"{type(e).__name__}: {e}")


def package_faults(path):
    """Những chỗ mà gói OOXML không đúng quy cách. WPS và Word có thể lặng lẽ tự sửa, nên phải tự soát."""
    path, out = Path(path), []
    try:
        z = Package(path)
    except (Unreadable, zipfile.BadZipFile, OSError) as e:
        return [f"không mở được gói: {e}"]
    trees = {}
    for name in sorted(z.names):
        if name.endswith((".xml", ".rels")):
            try:
                trees[name] = ElementTree.fromstring(z.zip.read(name))
            except ElementTree.ParseError as e:
                out.append(f"{name}: XML hỏng, {e}")
    if len(z.names) != len(z.zip.namelist()):
        out.append("có tệp trùng tên trong gói")
    types = trees.get("[Content_Types].xml")
    if types is None:
        return out + ["thiếu [Content_Types].xml"]
    ct = "{http://schemas.openxmlformats.org/package/2006/content-types}"
    default = {e.get("Extension", "").lower() for e in types.iter(ct + "Default")}
    override = {e.get("PartName", "").lstrip("/") for e in types.iter(ct + "Override")}
    out += [f"{n}: không khai báo loại nội dung" for n in sorted(z.names) if n != "[Content_Types].xml" and not n.endswith("/") and n not in override and n.rsplit(".", 1)[-1].lower() not in default]
    out += [f"[Content_Types].xml trỏ tới {n} không có" for n in sorted(override - z.names)]
    for name, tree in trees.items():
        if name.endswith(".rels"):
            folder = posixpath.dirname(posixpath.dirname(name))
            seen = set()
            for r in tree.iter(REL + "Relationship"):
                if r.get("Id") in seen:
                    out.append(f"{name}: trùng mã {r.get('Id')}")
                seen.add(r.get("Id"))
                target = r.get("Target", "")
                if r.get("TargetMode") != "External" and not target.startswith("#"):
                    full = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join(folder, target))
                    if full.split("#")[0] not in z.names:
                        out.append(f"{name}: {r.get('Id')} trỏ tới {full} không có")
        else:
            folder, base = posixpath.split(name)
            rels = trees.get(posixpath.join(folder, "_rels", base + ".rels"))
            known = {r.get("Id") for r in rels.iter(REL + "Relationship")} if rels is not None else set()
            used = {v for e in tree.iter() for k, v in e.attrib.items() if k.startswith(R) and v}
            out += [f"{name}: dùng mã {i} không có trong danh sách liên kết" for i in sorted(used - known)]
    return out


def show(value):
    return "(không có)" if value is None else repr(value) if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def text_diff(a, b):
    """Khác biệt của hai văn bản, theo từng đoạn và từng ô bảng."""
    def clean(blocks):
        return [b if b[0] == "t" else ["p", b[1]] for b in blocks if b[0] == "t" or b[1].strip()]
    x, y, out = clean(a["blocks"]), clean(b["blocks"]), []
    for i in range(max(len(x), len(y))):
        p, q = (v[i] if i < len(v) else [None, None] for v in (x, y))
        if p[0] != q[0]:
            out.append((f"khối {i + 1}", {"p": "đoạn " + show(p[1]), "t": "bảng", None: None}[p[0]], {"p": "đoạn " + show(q[1]), "t": "bảng", None: None}[q[0]]))
            break                                                     # lệch từ đây trở đi, so tiếp chỉ thêm nhiễu
        if p[0] == "p" and flat(p[1]) != flat(q[1]):
            out.append((f"khối {i + 1}", p[1], q[1]))
        elif p[0] == "t":
            if len(p[1]) != len(q[1]):
                out.append((f"khối {i + 1} (bảng), số hàng", len(p[1]), len(q[1])))
            for r, (m, n) in enumerate(zip(p[1], q[1]), 1):
                if len(m) != len(n):
                    out.append((f"khối {i + 1} (bảng) hàng {r}, số ô", len(m), len(n)))
                out += [(f"khối {i + 1} (bảng) hàng {r} ô {c}", s, t) for c, (s, t) in enumerate(zip(m, n), 1) if flat(s) != flat(t)]
    for part, name in (("header", "đầu trang"), ("footer", "chân trang")):
        if [flat(t) for t in a[part]] != [flat(t) for t in b[part]]:
            out.append((name, a[part], b[part]))
    if b["images"] < a["images"]:
        out.append(("số ảnh", a["images"], b["images"]))
    return out


def same_formula(a, b):
    def tidy(t):
        parts = re.split(r'("[^"]*")', t or "")
        return "".join(p if i % 2 else re.sub(r"\s+", "", p) for i, p in enumerate(parts))
    return tidy(a) == tidy(b)


def sheet_diff(a, b, values=True):
    """Khác biệt của hai sổ tính. values: so cả giá trị đã tính, khi tệp gốc có ghi giá trị đó."""
    names = [s["name"] for s in a["sheets"]], [s["name"] for s in b["sheets"]]
    if names[0] != names[1]:
        return [("danh sách trang tính", names[0], names[1])]
    out = []
    for s, t in zip(a["sheets"], b["sheets"]):
        order = sorted(set(s["cells"]) | set(t["cells"]), key=lambda k: (int(re.sub(r"\D", "", k)), len(k), k))
        for ref in order:
            p, q, where = s["cells"].get(ref), t["cells"].get(ref), f"{s['name']}!{ref}"
            if p is None or q is None:
                out.append((where, p, q))
            elif p.get("formula") or q.get("formula"):
                if not same_formula(p.get("formula"), q.get("formula")):
                    out.append((where + " công thức", p.get("formula"), q.get("formula")))
                elif values and p["value"] is not None and p["value"] != q["value"]:
                    out.append((where + " giá trị", p["value"], q["value"]))
            elif p["value"] != q["value"]:
                out.append((where, p["value"], q["value"]))
        for part, name in (("merged", "ô gộp"), ("freeze", "vùng cố định"), ("charts", "số biểu đồ")):
            if s[part] != t[part]:
                out.append((f"{s['name']}: {name}", s[part], t[part]))
    return out


def slides_diff(a, b):
    if len(a["slides"]) != len(b["slides"]):
        return [("số trang chiếu", len(a["slides"]), len(b["slides"]))]
    out = []
    for n, (s, t) in enumerate(zip(a["slides"], b["slides"]), 1):
        for i in range(max(len(s), len(t))):
            p, q = s[i] if i < len(s) else None, t[i] if i < len(t) else None
            if p is None or q is None or flat(p) != flat(q):
                out.append((f"trang chiếu {n} đoạn {i + 1}", p, q))
    return out


def find_in_order(wanted, pages, where):
    """Từng đoạn chữ phải có mặt đúng thứ tự trong chữ của các trang. pages: danh sách (số trang, chữ đã gộp)."""
    out, page, at = [], 0, 0
    joined, starts = "", []
    for _, text in pages:
        starts.append(len(joined))
        joined += text + " "
    for i, w in enumerate(wanted, 1):
        w = flat(w)
        if not w:
            continue
        k = joined.find(w, at)
        if k < 0:
            loose = joined.replace(" ", "").find(w.replace(" ", "")) >= 0
            back = joined.find(w) >= 0
            out.append((f"{where} {i}", w, "có chữ nhưng sai khoảng trắng" if loose and not back else "có nhưng sai thứ tự" if back else None))
        else:
            at = k + len(w)
    return out


def displayed(sheet, ref, shown):
    """Chữ hiện của một ô trên trang in, theo đáp án đã biết."""
    return shown.get(f"{sheet['name']}!{ref}")


def pages_diff(a, b, shown=None):
    """So tệp gốc với bản PDF: đủ trang, đủ chữ đúng thứ tự, đủ ảnh. shown: chữ phải hiện của từng ô bảng tính."""
    pages, out = b["pages"], []
    if not pages:
        return [("số trang", "ít nhất 1", 0)]
    out += [(f"trang {n}", "có nội dung", "trống") for n, p in enumerate(pages, 1) if not p["objects"]]
    if a["kind"] == "slides":
        if len(pages) != len(a["slides"]):
            return out + [("số trang", len(a["slides"]), len(pages))]
        for n, (s, p) in enumerate(zip(a["slides"], pages), 1):
            out += find_in_order(s, [(n, flat(" ".join(p["lines"])))], f"trang {n} đoạn")
    elif a["kind"] == "text":
        edges = {flat(t) for t in a["header"]}
        lines = [(n, flat(" ".join(line for line in p["lines"] if flat(line) not in edges and not re.fullmatch(r"Trang \d+", flat(line))))) for n, p in enumerate(pages, 1)]
        wanted = []
        for block in a["blocks"]:
            wanted += [block[1]] if block[0] == "p" else [c for row in block[1] for c in row]
        out += find_in_order(wanted, lines, "đoạn")
        for n, p in enumerate(pages, 1):
            here = {flat(line) for line in p["lines"]}
            out += [(f"trang {n}, đầu trang", t, None) for t in edges if t not in here]
            if any("Trang" in flat(t) for t in a["footer"]) and f"Trang {n}" not in here:
                out.append((f"trang {n}, chân trang", f"Trang {n}", None))
        if b["images"] < a["images"]:
            out.append(("số ảnh", a["images"], b["images"]))
    else:
        rows = [flat(line) for p in pages for line in p["lines"]]
        for where, want in (shown or {}).items():
            if not any(want == r or want in r for r in rows):
                out.append((where, want, None))
    return out


def differences(source, output, shown=None):
    """Danh sách (chỗ, cần, thấy). Rỗng nghĩa là nội dung giống nhau."""
    if output["kind"] == "pages" and source["kind"] != "pages":
        return pages_diff(source, output, shown)
    if source["kind"] != output["kind"]:
        return [("loại tài liệu", source["kind"], output["kind"])]
    return {"text": text_diff, "sheet": sheet_diff, "slides": slides_diff}[source["kind"]](source, output)


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        if len(argv) == 1:
            print(json.dumps(read(argv[0]), ensure_ascii=False, indent=1))
            return 0
        if len(argv) == 2:
            found = differences(read(argv[0]), read(argv[1]))
            for where, want, got in found:
                print(f"{where}: cần {show(want)}, thấy {show(got)}")
            print(f"{len(found)} khác biệt")
            return 1 if found else 0
    except Unreadable as e:
        print(f"không đọc được: {e}")
        return 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
