#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Đọc mọi đối tượng đáng giữ trong tài liệu bằng mã riêng, rồi so với đáp án.

    python tests/compat/features.py <tệp> [mật khẩu]           in những gì đọc được
    python tests/compat/features.py <tệp> --answer <đáp án> [--after 1|2] [--json]    so, nêu từng chỗ khác; mã 1 khi có khác

--after: tệp đã qua 1 hoặc 2 thao tác sửa ghi trong đáp án.

Không nhờ bộ chuyển của bản đang thử và không dùng chung mã với trình tạo mẫu trong corpus/.
"""
import copy
import datetime
import difflib
import hashlib
import json
import posixpath
import re
import sys
import unicodedata
import zipfile
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "m0"))
from content import A, P, R, W, Package, Unreadable, flat  # noqa: E402

MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
C = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"
S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
V = "{urn:schemas-microsoft-com:vml}"
OLE = "{urn:schemas-microsoft-com:office:office}"
W14 = "{http://schemas.microsoft.com/office/word/2010/wordml}"
P14 = "{http://schemas.microsoft.com/office/powerpoint/2010/main}"
XDR = "{http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing}"
X14 = "{http://schemas.microsoft.com/office/spreadsheetml/2009/9/main}"
XM = "{http://schemas.microsoft.com/office/excel/2006/main}"
TC = "{http://schemas.microsoft.com/office/spreadsheetml/2018/threadedcomments}"
REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
DGM = "{http://schemas.openxmlformats.org/drawingml/2006/diagram}"


class Zip(Package):
    def links(self, part):
        """{mã: (loại, đích, ngoài)}; đích trong gói là đường dẫn đầy đủ."""
        folder, base = posixpath.split(part)
        name = posixpath.join(folder, "_rels", base + ".rels")
        out = {}
        if name in self.names:
            for r in self.xml(name).iter(REL + "Relationship"):
                outside, target = r.get("TargetMode") == "External", r.get("Target", "")
                if not outside:
                    target = target[1:] if target.startswith("/") else posixpath.normpath(posixpath.join(folder, target))
                out[r.get("Id")] = (r.get("Type", "").rsplit("/", 1)[-1], target, outside)
        return out

    def of(self, part, kind):
        return [t for k, t, _ in self.links(part).values() if k == kind and t in self.names]

    def main(self):
        found = self.of("", "officeDocument")
        if not found:
            raise Unreadable("gói không có tài liệu chính")
        return found[0]


def on(e, tag, default="1"):
    """Thuộc tính bật tắt của Word: có thẻ là bật, val=0 là tắt."""
    x = e.find(W + tag) if e is not None else None
    return None if x is None else x.get(W + "val", default) not in ("0", "false", "none")


def mm(twips):
    return round(int(twips or 0) * 25.4 / 1440)


def chart(z, part):
    root = z.xml(part)
    title = root.find(f"{C}chart/{C}title")
    plots, values, refs = [], {}, {}
    for p in root.find(f"{C}chart/{C}plotArea"):
        kind, names = p.tag.replace(C, ""), []
        for s in p.findall(C + "ser"):
            name = "".join(t.text or "" for t in s.iterfind(f"{C}tx//{C}v"))
            names.append(name)
            points = {int(q.get("idx")): float(q.findtext(C + "v")) for q in s.iterfind(f"{C}val//{C}pt")}
            values[name] = [points[k] for k in sorted(points)]
            refs[name] = simple("".join(f.text or "" for f in s.iterfind(f"{C}val//{C}f")))
        if names:
            plots.append([kind, names])
    return {"title": "".join(t.text or "" for t in title.iter(A + "t")) if title is not None else "", "plots": plots, "values": values, "refs": refs}


# Văn bản
NO_DEFAULTS = {"font": "Times New Roman", "size": 10.0}               # Word dùng khi tệp không ghi mặc định


class Word:
    def __init__(self, path):
        z = self.z = Zip(path)
        self.home = z.main()
        self.links, self.root = z.links(self.home), z.xml(self.home)
        self.body = self.root.find(W + "body")
        if self.body is None:
            raise Unreadable("không có thân văn bản")
        self.styles, self.base = {}, dict(NO_DEFAULTS)
        for part in z.of(self.home, "styles"):
            tree = z.xml(part)
            default = tree.find(f"{W}docDefaults/{W}rPrDefault/{W}rPr")
            self.base = {**NO_DEFAULTS, **self.props(default)}
            for s in tree.iter(W + "style"):
                self.styles[s.get(W + "styleId")] = s
                if s.get(W + "default") in ("1", "true") and s.get(W + "type") == "paragraph":
                    self.normal = s.get(W + "styleId")
        self.fonts = {}
        for part in z.of(self.home, "theme"):
            for k in ("major", "minor"):
                x = z.xml(part).find(f".//{A}{k}Font/{A}latin")
                self.fonts[k] = x.get("typeface") if x is not None else ""
        self.lists = self.numbering()

    # Chữ
    def text(self, e, skip=()):
        """Chữ mà người đọc thấy trong một đoạn. Bỏ phần đã xóa, mã trường, hộp chữ, bản dự phòng."""
        out = []

        def walk(x):
            if x.tag in (W + "del", W + "moveFrom", W + "txbxContent", MC + "Fallback", W + "instrText", W + "rPr", W + "pPr", W + "object", M + "oMath", W + "footnoteRef", W + "endnoteRef", *skip):
                return
            if x.tag == W + "t":
                out.append(x.text or "")
            elif x.tag in (W + "tab", W + "br", W + "cr"):
                out.append(" ")
            elif x.tag == W + "noBreakHyphen":
                out.append("-")
            for c in x:
                walk(c)
        walk(e)
        return "".join(out)

    def blocks(self, parent):
        out = []
        for e in parent:
            if e.tag == W + "p":
                out.append(flat(self.text(e)))
            elif e.tag == W + "tbl":
                out.append([[flat(" ".join(self.text(p) for p in c.iter(W + "p"))) for c in self.cells(r)] for r in e.findall(W + "tr")])
            elif e.tag in (W + "sdt", W + "sdtContent", W + "ins", W + "moveTo", W + "customXml"):
                out += self.blocks(e)
        return out

    @staticmethod
    def cells(row):
        for e in row:
            if e.tag == W + "tc":
                yield e
            elif e.tag == W + "sdt":
                yield from Word.cells(e.find(W + "sdtContent"))

    # Kiểu
    def props(self, r):
        """Thuộc tính chữ ghi trực tiếp trong một rPr."""
        if r is None:
            return {}
        out = {k: v for k, v in (("bold", on(r, "b")), ("italic", on(r, "i")), ("strike", on(r, "strike"))) if v is not None}
        x = r.find(W + "sz")
        if x is not None:
            out["size"] = float(x.get(W + "val")) / 2
        x = r.find(W + "color")
        if x is not None:
            out["color"] = x.get(W + "val", "").upper()
        x = r.find(W + "rFonts")
        if x is not None:
            name = x.get(W + "ascii") or x.get(W + "hAnsi")
            tied = x.get(W + "asciiTheme") or x.get(W + "hAnsiTheme")
            if tied:
                out["font"] = self.fonts.get(tied[:5], "") if hasattr(self, "fonts") else tied
                out["theme_font"] = tied[:5]
            elif name:
                out["font"] = name
                out.pop("theme_font", None)
        x = r.find(W + "lang")
        if x is not None and x.get(W + "val"):
            out["lang"] = x.get(W + "val")
        return out

    def chain(self, style):
        seen = []
        while style in self.styles and style not in seen:
            seen.append(style)
            based = self.styles[style].find(W + "basedOn")
            style = based.get(W + "val") if based is not None else None
        return [self.styles[s] for s in reversed(seen)]

    def look(self, p, r):
        """Cách trình bày thật của đoạn chữ, sau khi cộng dồn mặc định, kiểu và thuộc tính riêng."""
        out, ppr = {"align": "left", "bold": False, "italic": False, "color": "", **self.base}, p.find(W + "pPr")
        style = ppr.find(W + "pStyle") if ppr is not None else None
        for s in self.chain(style.get(W + "val") if style is not None else getattr(self, "normal", None)):
            out.update(self.props(s.find(W + "rPr")))
            jc = s.find(f"{W}pPr/{W}jc")
            if jc is not None:
                out["align"] = jc.get(W + "val")
        own = r.find(W + "rPr")
        named = own.find(W + "rStyle") if own is not None else None
        for s in self.chain(named.get(W + "val")) if named is not None else ():
            out.update(self.props(s.find(W + "rPr")))
        out.update(self.props(own))
        if out.get("theme_font") and hasattr(self, "fonts"):
            out["font"] = self.fonts.get(out["theme_font"], out.get("font"))
        jc = ppr.find(W + "jc") if ppr is not None else None
        if jc is not None:
            out["align"] = jc.get(W + "val")
        out["align"] = {"start": "left", "end": "right"}.get(out["align"], out["align"])
        return out

    # Đánh số
    def numbering(self):
        out = {}
        for part in self.z.of(self.home, "numbering"):
            tree = self.z.xml(part)
            shapes = {a.get(W + "abstractNumId"): {int(v.get(W + "ilvl")): v for v in a.findall(W + "lvl")} for a in tree.findall(W + "abstractNum")}
            for n in tree.findall(W + "num"):
                levels = dict(shapes.get(n.find(W + "abstractNumId").get(W + "val"), {}))
                for o in n.findall(W + "lvlOverride"):
                    if o.find(W + "lvl") is not None:
                        levels[int(o.get(W + "ilvl"))] = o.find(W + "lvl")
                out[n.get(W + "numId")] = levels
        return out

    def labels(self):
        count, out = {}, []
        for p in self.body.iter(W + "p"):
            n = p.find(f"{W}pPr/{W}numPr")
            if n is None:
                style = p.find(f"{W}pPr/{W}pStyle")
                n = next((x for s in reversed(self.chain(style.get(W + "val"))) for x in [s.find(f"{W}pPr/{W}numPr")] if x is not None), None) if style is not None else None
            if n is None or n.find(W + "numId") is None:
                continue
            key, level = n.find(W + "numId").get(W + "val"), int((n.find(W + "ilvl").get(W + "val") if n.find(W + "ilvl") is not None else 0))
            shape = self.lists.get(key, {})
            if key == "0" or level not in shape:
                continue
            now = count.setdefault(key, {})
            start = shape[level].find(W + "start")
            now[level] = now.get(level, int(start.get(W + "val")) - 1 if start is not None else 0) + 1
            for deeper in [k for k in now if k > level]:
                del now[deeper]
            kind = lambda i: shape[i].find(W + "numFmt").get(W + "val") if shape[i].find(W + "numFmt") is not None else "decimal"  # noqa: E731, B023
            mark = shape[level].find(W + "lvlText").get(W + "val", "")
            out.append("•" if kind(level) == "bullet" else re.sub(r"%(\d)", lambda m: ordinal(now.get(int(m[1]) - 1, 1), kind(int(m[1]) - 1)), mark))  # noqa: B023
        return out

    # Trường
    def fields(self, root):
        out, stack = [], []
        for e in root.iter():
            if e.tag == W + "fldSimple":
                out.append(flat(e.get(W + "instr", "")))
            elif e.tag == W + "fldChar":
                kind = e.get(W + "fldCharType")
                if kind == "begin":
                    stack.append([])
                elif kind in ("separate", "end") and stack and stack[-1] is not None:
                    out.append(flat("".join(stack[-1])))
                    stack[-1] = None
                if kind == "end" and stack:
                    stack.pop()
            elif e.tag == W + "instrText" and stack and stack[-1] is not None:
                stack[-1].append(e.text or "")
        return [f for f in out if f]

    def read(self):
        z, body = self.z, self.body
        out = {"text": self.blocks(body), "sections": [], "heads": [], "fields": self.fields(self.root), "labels": self.labels()}
        # Phần, đầu trang, chân trang
        settings = [z.xml(p) for p in z.of(self.home, "settings")]
        for s in body.iter(W + "sectPr"):
            g, m, c = s.find(W + "pgSz"), s.find(W + "pgMar"), s.find(W + "cols")
            w, h = mm(g.get(W + "w")), mm(g.get(W + "h"))
            out["sections"].append([w, h, "landscape" if w > h else "portrait", [mm(m.get(W + k)) for k in ("top", "right", "bottom", "left")], int(c.get(W + "num", 1)) if c is not None else 1])
        seen, inside = [], lambda tree: [p for p in tree.iter(W + "p") if p not in {q for b in tree.iter(W + "txbxContent") for q in b.iter(W + "p")}]  # noqa: E731
        for s in body.iter(W + "sectPr"):
            for where in ("header", "footer"):
                for ref in s.findall(f"{W}{where}Reference"):
                    part = self.links.get(ref.get(R + "id"), ("", "", 0))[1]
                    if part in z.names and part not in seen:
                        seen.append(part)
                        tree = z.xml(part)
                        head = [where, ref.get(W + "type", "default"), [flat(self.text(p)) for p in inside(tree)]]
                        if head not in out["heads"]:                  # mỗi phần có thể mang bản riêng của cùng một đầu trang
                            out["heads"].append(head)
                        out["fields"] += self.fields(tree)
                        out.setdefault("watermarks", []).extend(t.get("string") for t in tree.iter(V + "textpath") if t.get("string"))
                        out["watermarks"] += [t for t in dict.fromkeys(flat("".join(x.text or "" for x in b.iter(W + "t"))) for b in tree.iter(W + "txbxContent")) if t not in out["watermarks"]]
        for tree in settings:
            x = tree.find(W + "documentProtection")
            if x is not None and x.get(W + "enforcement") in ("1", "true"):
                out["protection"] = x.get(W + "edit")
        # Kiểu viền khác nét đơn: kép, chấm, gạch, đậm mảnh... Nét đơn thì ứng dụng nào cũng giữ
        for place, tag in (("trang", "pgBorders"), ("đoạn", "pBdr"), ("bảng", "tblBorders"), ("ô", "tcBorders")):
            kinds = [e.get(W + "val") for b in body.iter(W + tag) for e in b if e.get(W + "val") not in (None, "none", "nil", "single")]
            if kinds:
                out.setdefault("borders", {})[place] = {k: kinds.count(k) for k in sorted(set(kinds))}
        # Bảng
        merged, nested = [], 0
        for t in body.iter(W + "tbl"):
            nested += any(t in list(c) for c in body.iter(W + "tc"))
            spans, joined = {}, []
            for r, row in enumerate(t.findall(W + "tr")):
                col = 0
                for c in self.cells(row):
                    pr = c.find(W + "tcPr")
                    g, v = (pr.find(W + k) if pr is not None else None for k in ("gridSpan", "vMerge"))
                    wide = int(g.get(W + "val")) if g is not None else 1
                    if v is not None and v.get(W + "val") != "restart" and col in spans:
                        spans[col][3] += 1
                    else:
                        spans.pop(col, None)
                        item = [r, col, wide, 1]
                        joined.append(item)
                        if v is not None:
                            spans[col] = item
                    col += wide
            joined = [j for j in joined if j[2] > 1 or j[3] > 1]
            if joined:
                merged.append(joined)
        out.update({"merged": merged, "nested": nested, "turned": sum(1 for x in body.iter(W + "tcPr") if x.find(W + "textDirection") is not None and x.find(W + "textDirection").get(W + "val") in ("btLr", "tbRl")), "dropcap": sum(1 for x in body.iter(W + "framePr") if x.get(W + "dropCap") in ("drop", "margin"))})
        self.marks(out)
        self.shapes(out)
        # Trình bày: đoạn chữ đầu tiên của mỗi đoạn, và ngôn ngữ của từng đoạn chữ
        out["look"], out["langs"], out["tabs"] = {}, {}, {}
        for p in body.iter(W + "p"):
            for r in p.iter(W + "r"):
                t = "".join(x.text or "" for x in r.iter(W + "t"))
                if t.strip():
                    look = self.look(p, r)
                    out["look"].setdefault(flat(t), look)
                    out["langs"].setdefault(flat(t), look.get("lang", ""))
            tabs = p.find(f"{W}pPr/{W}tabs")
            if tabs is not None:
                out["tabs"][flat(self.text(p))] = [[mm(t.get(W + "pos")), t.get(W + "val"), t.get(W + "leader", "") if t.get(W + "leader") != "none" else ""] for t in tabs if t.get(W + "val") != "clear"]
        return out

    def marks(self, out):
        """Nhận xét, sửa đổi, chú thích, dấu trang, liên kết, ô điền."""
        z, body = self.z, self.body
        anchored, open_ones = {}, {}
        for e in body.iter():
            if e.tag == W + "commentRangeStart":
                open_ones[e.get(W + "id")] = []
            elif e.tag == W + "commentRangeEnd" and e.get(W + "id") in open_ones:
                anchored[e.get(W + "id")] = flat("".join(open_ones.pop(e.get(W + "id"))))
            elif e.tag == W + "t":
                for v in open_ones.values():
                    v.append(e.text or "")
        out["comments"] = [[c.get(W + "author"), flat(" ".join(self.text(p) for p in c.iter(W + "p"))), anchored.get(c.get(W + "id"), "")] for part in z.of(self.home, "comments") for c in z.xml(part).findall(W + "comment")]
        for key, tag, leaf in (("inserted", "ins", "t"), ("deleted", "del", "delText")):
            found, last = [], None
            for p in body.iter(W + "p"):
                last = None
                for e in p:
                    text = "".join(x.text or "" for x in e.iter(W + leaf)) if e.tag == W + tag else ""
                    if text and last == e.get(W + "author"):
                        found[-1][1] += text
                    elif text:
                        found.append([e.get(W + "author"), text])
                    last = e.get(W + "author") if text else None if e.tag == W + "r" else last
            out[key] = found
        for kind in ("footnote", "endnote"):
            out[kind + "s"] = [flat(" ".join(self.text(p) for p in n.iter(W + "p"))) for part in z.of(self.home, kind + "s") for n in z.xml(part).findall(W + kind) if n.get(W + "type") in (None, "normal")]
        out["bookmarks"] = [b.get(W + "name") for b in body.iter(W + "bookmarkStart") if not b.get(W + "name", "").startswith(("_GoBack", "_Toc"))]
        out["links"] = [[flat("".join(x.text or "" for x in h.iter(W + "t"))), self.links[h.get(R + "id")][1] if h.get(R + "id") in self.links else "#" + h.get(W + "anchor", "")] for h in body.iter(W + "hyperlink")]
        controls = []
        for s in body.iter(W + "sdt"):
            pr = s.find(W + "sdtPr")
            kind = next((k for k, t in (("text", W + "text"), ("date", W + "date"), ("list", W + "dropDownList"), ("list", W + "comboBox"), ("check", W14 + "checkbox")) if pr.find(t) is not None), "")
            if kind:
                controls.append([kind, pr.find(W + "tag").get(W + "val") if pr.find(W + "tag") is not None else "", flat("".join(x.text or "" for x in s.find(W + "sdtContent").iter(W + "t")))])
        out["controls"] = controls

    def shapes(self, out):
        """Ảnh, hộp chữ, biểu đồ, đối tượng nhúng, công thức."""
        z, images, alts, boxes = self.z, [], [], []

        def walk(e):
            if e.tag == MC + "Fallback":
                return
            if e.tag in (WP + "inline", WP + "anchor"):
                size, data = e.find(WP + "extent"), e.find(f"{A}graphic/{A}graphicData")
                if data is not None and data.get("uri", "").endswith("/picture") and any(z.filled(self.links.get(b.get(R + "embed"), ("", "", 0))[1]) for b in data.iter(A + "blip")):
                    wrap = next((k for k, t in (("square", "wrapSquare"), ("topAndBottom", "wrapTopAndBottom"), ("tight", "wrapTight"), ("none", "wrapNone")) if e.find(WP + t) is not None), "")
                    wrap = ("behind" if e.get("behindDoc") in ("1", "true") else "front") if wrap == "none" else wrap
                    images.append([round(int(size.get("cx")) / 36000), round(int(size.get("cy")) / 36000), e.tag.replace(WP, ""), wrap])
                    about = e.find(WP + "docPr")
                    if about is not None and about.get("descr"):
                        alts.append(about.get("descr"))
            if e.tag == W + "txbxContent":
                boxes.append(flat("".join(x.text or "" for x in e.iter(W + "t"))))
            for c in e:
                walk(c)
        walk(self.body)
        out.update({"images": images, "alts": alts, "textboxes": boxes})
        out["charts"] = [chart(z, self.links[c.get(R + "id")][1]) for c in self.body.iter(C + "chart") if c.get(R + "id") in self.links]
        out["objects"] = [o.get("ProgID") for o in self.body.iter(OLE + "OLEObject") if z.filled(self.links.get(o.get(R + "id"), ("", "", 0))[1])]
        out["math"] = [re.sub(r"\s+", "", "".join((x.text or "") if x.tag == M + "t" else "" for x in m.iter())) for m in self.body.iter(M + "oMath")]


def ordinal(n, kind):
    if kind in ("lowerLetter", "upperLetter"):
        s = chr(97 + (n - 1) % 26) * ((n - 1) // 26 + 1)
    elif kind in ("lowerRoman", "upperRoman"):
        s, left = "", n
        for v, t in ((1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"), (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
            while left >= v:
                s, left = s + t, left - v
    else:
        return f"{n:02}" if kind == "decimalZero" else str(n)
    return s.upper() if kind.startswith("upper") else s


# Bảng tính
FORMATS = {0: "General", 1: "0", 2: "0.00", 3: "#,##0", 4: "#,##0.00", 9: "0%", 10: "0.00%", 11: "0.00E+00", 12: "# ?/?", 13: "# ??/??", 14: "dd/mm/yyyy", 18: "h:mm AM/PM", 20: "hh:mm", 22: "dd/mm/yyyy hh:mm", 46: "[h]:mm:ss", 49: "@"}


def simple(formula):
    """Bỏ tiền tố nội bộ, dấu cách ngoài chuỗi chữ và dấu nháy thừa quanh tên trang."""
    parts = re.split(r'("[^"]*")', formula or "")
    text = "".join(p if i % 2 else re.sub(r"_xlfn\.|_xlws\.|\s+(?![^\[]*\])", "", p) for i, p in enumerate(parts))
    return re.sub(r"'([^\W\d]\w*)'!", r"\1!", text.lstrip("="))


class Sheets:
    def __init__(self, path):
        z = self.z = Zip(path)
        self.home = z.main()
        self.links, self.root = z.links(self.home), z.xml(self.home)
        self.strings = []
        for part in z.of(self.home, "sharedStrings"):
            self.strings = [([t.text or "" for r in i.findall(S + "r") for t in r.findall(S + "t")] or [i.findtext(S + "t") or ""]) for i in z.xml(part).findall(S + "si")]
        self.styles()

    def styles(self):
        self.formats, self.xfs, self.looks = {}, [], []
        for part in self.z.of(self.home, "styles"):
            tree = self.z.xml(part)
            custom = {int(f.get("numFmtId")): f.get("formatCode") for f in tree.iter(S + "numFmt")}
            fills = [f.find(f"{S}patternFill/{S}fgColor") for f in tree.find(S + "fills")]
            borders = [next((x.get("style") for x in b if x.get("style")), "") for b in tree.find(S + "borders")]
            for x in tree.find(S + "cellXfs"):
                n = int(x.get("numFmtId", 0))
                self.xfs.append(custom.get(n) or FORMATS.get(n, f"#{n}"))
                a, fill = x.find(S + "alignment"), fills[int(x.get("fillId", 0))]
                look = {"wrap": a is not None and a.get("wrapText") in ("1", "true"), "turn": int(a.get("textRotation", 0)) if a is not None else 0, "indent": int(a.get("indent", 0)) if a is not None else 0, "align": a.get("horizontal", "") if a is not None else "",
                        "fill": (fill.get("rgb") or "")[-6:] if fill is not None else "", "border": borders[int(x.get("borderId", 0))]}
                self.looks.append(look)

    def value(self, c):
        kind, v = c.get("t", "n"), c.findtext(S + "v")
        if kind == "inlineStr":
            return "".join(t.text or "" for t in c.iter(S + "t"))
        if v is None:
            return None
        if kind == "s":
            return "".join(self.strings[int(v)])
        return v == "1" if kind == "b" else {"error": v} if kind == "e" else v if kind == "str" else float(v)

    def read(self):
        z, out = self.z, {k: {} for k in ("cells", "formulas", "formats", "merged", "freeze", "hidden_rows", "hidden_cols", "outline", "filters", "rules", "limits", "links", "comments", "images", "charts", "tables", "sparklines", "pivots", "print", "breaks", "rich", "looks", "arrays", "size")}
        out.update(sheets=[], protected=[], names={}, external=[], sums={}, base_row={}, hollow=0)
        wb = self.root
        out["date1904"] = (wb.find(S + "workbookPr") is not None and wb.find(S + "workbookPr").get("date1904") in ("1", "true"))
        out["locked_book"] = wb.find(S + "workbookProtection") is not None and wb.find(S + "workbookProtection").get("lockStructure") in ("1", "true")
        order = [s.get("name") for s in wb.iter(S + "sheet")]
        marks = {}
        for d in wb.iter(S + "definedName"):
            name, only = d.get("name"), d.get("localSheetId")
            if name.startswith("_xlnm"):
                marks.setdefault(order[int(only)] if only else "", {})[name[6:]] = d.text or ""
            else:
                out["names"][name] = d.text or ""
        for part in z.of(self.home, "externalLink"):
            out["external"] += [t for k, t, far in z.links(part).values() if far and k == "externalLinkPath"]
        for s in wb.iter(S + "sheet"):
            name = s.get("name")
            out["sheets"].append([name, s.get("state", "visible")])
            self.one(name, self.links[s.get(R + "id")][1], out, marks.get(name, {}))
        return out

    def one(self, name, part, out, marks):
        z, root, links = self.z, self.z.xml(part), self.z.links(part)
        cells, formulas, formats, looks, rich, arrays, shared = {}, {}, {}, {}, {}, [], {}
        hidden, outline, last = [], {}, 0
        for r in root.iter(S + "row"):
            n = int(r.get("r"))
            if r.get("hidden") in ("1", "true"):
                hidden.append(n)
            if r.get("outlineLevel") not in (None, "0"):
                outline[str(n)] = int(r.get("outlineLevel"))
            for c in r.findall(S + "c"):
                ref, style = c.get("r"), int(c.get("s", 0))
                v, f = self.value(c), c.find(S + "f")
                if v is not None:
                    cells[ref], last = v, max(last, n)
                if self.xfs and self.xfs[style] != "General":
                    formats[ref] = self.xfs[style]
                if self.looks:
                    looks[f"{name}!{ref}"] = self.looks[style]
                if c.get("t") == "s" and len(self.strings[int(c.findtext(S + "v"))]) > 1:
                    rich[ref] = self.strings[int(c.findtext(S + "v"))]
                if f is not None:
                    if not f.text and f.get("t") != "shared":
                        out["hollow"] += 1                            # thẻ công thức rỗng: Excel không bao giờ ghi như vậy
                        continue
                    if f.get("t") == "array":
                        arrays.append(f.get("ref"))
                    if f.get("t") == "shared" and f.text:
                        shared[f.get("si")] = (ref, f.text)
                    formulas[ref] = simple(f.text if f.text else moved(*shared[f.get("si")], ref) if f.get("t") == "shared" else "")
        put = lambda key, value: value and out[key].__setitem__(name, value)  # noqa: E731
        for key, value in (("cells", cells), ("formulas", formulas), ("formats", formats), ("rich", rich), ("arrays", sorted(arrays)), ("hidden_rows", hidden), ("outline", outline), ("size", last)):
            put(key, value)
        out["looks"].update(looks)
        put("hidden_cols", [letters(i) for c in root.iter(S + "col") if c.get("hidden") in ("1", "true") for i in range(int(c.get("min")), min(int(c.get("max")), 200) + 1)])
        put("merged", sorted(m.get("ref") for m in root.iter(S + "mergeCell")))
        base = root.find(S + "sheetFormatPr")
        put("base_row", float(base.get("defaultRowHeight", 0)) if base is not None else 0)
        pane = root.find(f"{S}sheetViews/{S}sheetView/{S}pane")
        put("freeze", pane.get("topLeftCell") if pane is not None and pane.get("state") in ("frozen", "frozenSplit") else "")
        lock = root.find(S + "sheetProtection")
        if lock is not None and lock.get("sheet") in ("1", "true"):
            out["protected"].append(name)
        f = root.find(S + "autoFilter")
        put("filters", f.get("ref") if f is not None else "")
        put("rules", [[c.get("sqref"), r.get("type")] for c in root.findall(S + "conditionalFormatting") for r in c.findall(S + "cfRule")] + [["".join(q.text or "" for q in c.iter(XM + "sqref")), r.get("type")] for c in root.iter(X14 + "conditionalFormatting") for r in c.findall(X14 + "cfRule")])
        put("limits", [[d.get("sqref"), d.get("type"), simple(d.findtext(S + "formula1"))] for d in root.iter(S + "dataValidation")] + [["".join(q.text or "" for q in d.iter(XM + "sqref")), d.get("type"), simple("".join(q.text or "" for q in d.iterfind(f"{X14}formula1/{XM}f")))] for d in root.iter(X14 + "dataValidation")])
        put("links", [[h.get("ref"), links[h.get(R + "id")][1] if h.get(R + "id") in links else simple(h.get("location"))] for h in root.iter(S + "hyperlink")])
        put("breaks", [int(b.get("id")) for b in root.iterfind(f"{S}rowBreaks/{S}brk")])
        setup, edge, fit = root.find(S + "pageSetup"), root.find(S + "headerFooter"), root.find(f"{S}sheetPr/{S}pageSetUpPr")
        info = {"area": marks.get("Print_Area", "").split("!")[-1], "titles": marks.get("Print_Titles", "").split("!")[-1]}
        if setup is not None:
            # usePrinterDefaults ghi rõ là 1 thì chương trình khác lấy khổ giấy của máy in, bỏ khổ giấy của tài liệu
            info.update(paper="của máy in" if setup.get("usePrinterDefaults") in ("1", "true") else int(setup.get("paperSize", 1)), turn=setup.get("orientation", "portrait"))
            if fit is not None and fit.get("fitToPage") in ("1", "true"):
                info["fit"] = [int(setup.get("fitToWidth", 1)), int(setup.get("fitToHeight", 1))]
        if edge is not None:
            info.update(head=edge.findtext(S + "oddHeader") or "", foot=edge.findtext(S + "oddFooter") or "")
        put("print", info)
        notes = []
        for p in z.of(part, "comments"):
            tree = z.xml(p)
            who = [a.text or "" for a in tree.iter(S + "author")]
            notes += [[c.get("ref"), who[int(c.get("authorId"))], "".join(t.text or "" for t in c.iter(S + "t"))] for c in tree.iter(S + "comment")]
        # Trao đổi đời mới kèm một ghi chú thường để chương trình đời cũ đọc; ô đã có trao đổi thì ghi chú đó chỉ là bản sao
        people = {p.get("id"): p.get("displayName") for q in z.of(self.home, "person") for p in z.xml(q).iter(TC + "person")}
        talks = [[c.get("ref"), people.get(c.get("personId"), "?"), (c.findtext(TC + "text") or "").strip()] for p in z.of(part, "threadedComment") for c in z.xml(p).iter(TC + "threadedComment")]
        put("comments", sorted(talks + [[r, a, t.strip()] for r, a, t in notes if r not in {k[0] for k in talks}], key=lambda k: k[0]))
        images, charts = [], []
        for p in z.of(part, "drawing"):
            inner = z.links(p)
            for a in z.xml(p):
                start, size = a.find(XDR + "from"), a.find(XDR + "ext")
                for b in a.iter(A + "blip"):
                    if z.filled(inner.get(b.get(R + "embed"), ("", "", 0))[1]):
                        own = a.find(f".//{XDR}spPr/{A}xfrm/{A}ext")
                        size = size if size is not None else own
                        images.append([letters(int(start.findtext(XDR + "col")) + 1) + str(int(start.findtext(XDR + "row")) + 1), round(int(size.get("cx")) / 36000), round(int(size.get("cy")) / 36000)])
                charts += [chart(z, inner[c.get(R + "id")][1]) for c in a.iter(C + "chart") if c.get(R + "id") in inner]
        put("images", images)
        put("charts", charts)
        tables = []
        for p in z.of(part, "table"):
            t = z.xml(p)
            style = t.find(S + "tableStyleInfo")
            tables.append({"name": t.get("displayName"), "ref": t.get("ref"), "columns": [c.get("name") for c in t.iter(S + "tableColumn")], "style": style.get("name") if style is not None else "", "totals": int(t.get("totalsRowCount", 0))})
        put("tables", tables)
        put("sparklines", [[g.get("type", "line"), k.findtext(XM + "sqref").replace("$", ""), simple(k.findtext(XM + "f"))] for g in root.iter(X14 + "sparklineGroup") for k in g.iter(X14 + "sparkline")])
        pivots = []
        for p in z.of(part, "pivotTable"):
            t = z.xml(p)
            cache = z.xml(z.of(p, "pivotCacheDefinition")[0])
            fields = [f.get("name") for f in cache.iter(S + "cacheField")]
            source = cache.find(f"{S}cacheSource/{S}worksheetSource")
            axis = lambda tag: [fields[int(f.get("x"))] for f in t.iterfind(f"{S}{tag}/{S}field") if f.get("x") != "-2"]  # noqa: E731, B023
            pivots.append({"name": t.get("name"), "at": t.find(S + "location").get("ref"), "rows": axis("rowFields"), "cols": axis("colFields"), "data": [d.get("name") for d in t.iter(S + "dataField")], "source": f"{source.get('sheet', '')}!{source.get('ref') or source.get('name')}"})
        put("pivots", pivots)


def letters(n):
    out = ""
    while n:
        n, r = divmod(n - 1, 26)
        out = chr(65 + r) + out
    return out


def moved(home, formula, ref):
    """Công thức dùng chung, dời từ ô gốc tới ô này."""
    def at(t):
        m = re.fullmatch(r"([A-Z]+)(\d+)", t)
        n = 0
        for ch in m[1]:
            n = n * 26 + ord(ch) - 64
        return n, int(m[2])
    (a, b), (c, d) = at(home), at(ref)

    def one(m):
        if m[0].endswith("(") or m[5]:
            return m[0]
        x = m[2] if m[1] else letters(at(m[2] + "1")[0] + c - a)
        y = m[4] if m[3] else str(int(m[4]) + d - b)
        return f"{m[1]}{x}{m[3]}{y}"
    return "".join(p if i % 2 else re.sub(r"(?<![A-Za-z_\d.])(\$?)([A-Z]{1,3})(\$?)(\d+)(?![\d(])([A-Za-z_(]?)", one, p) for i, p in enumerate(re.split(r"(\"[^\"]*\"|'[^']*'!)", formula)))


# Trình chiếu
class Slides:
    def __init__(self, path):
        self.z = Zip(path)
        self.home = self.z.main()
        self.links, self.root = self.z.links(self.home), self.z.xml(self.home)

    def paras(self, body):
        return [t for t in ("".join("\n" if e.tag == A + "br" else e.text or "" for e in p.iter() if e.tag in (A + "t", A + "br")) for p in body.iter(A + "p")) if t.strip()]

    def read(self):
        z, size = self.z, self.root.find(P + "sldSz")
        out = {"slides": [], "hidden": [], "size": [round(int(size.get(k)) / 36000) for k in ("cx", "cy")], "sections": [], "layouts": [], "theme": {}, "master_images": 0}
        for k in ("holders", "tables", "charts", "images", "media", "links", "notes", "comments", "transitions", "animations", "groups", "connectors", "numbers", "diagrams"):
            out[k] = {}
        parts = [self.links[s.get(R + "id")][1] for s in self.root.iter(P + "sldId")]
        self.people = {a.get("id"): a.get("name") for p in z.of(self.home, "commentAuthors") for a in z.xml(p).iter(P + "cmAuthor")}
        for n, part in enumerate(parts, 1):
            self.one(str(n), part, out, parts)
        ids = [s.get("id") for s in self.root.iter(P + "sldId")]
        for s in self.root.iter(P14 + "section"):
            out["sections"].append([s.get("name"), sum(1 for x in s.iter(P14 + "sldId") if x.get("id") in ids)])
        for master in z.of(self.home, "slideMaster")[:1]:
            out["layouts"] = [z.xml(p).find(P + "cSld").get("name") for p in z.of(master, "slideLayout")]
            inner = z.links(master)
            out["master_images"] = sum(1 for p in z.xml(master).iter(P + "pic") for b in p.iter(A + "blip") if z.filled(inner.get(b.get(R + "embed"), ("", "", 0))[1]))
            for t in z.of(master, "theme"):
                tree = z.xml(t)
                out["theme"] = {"accent1": tree.find(f".//{A}accent1/{A}srgbClr").get("val") if tree.find(f".//{A}accent1/{A}srgbClr") is not None else "", "font": tree.find(f".//{A}minorFont/{A}latin").get("typeface")}
        return out

    def one(self, n, part, out, parts):
        z, root, links = self.z, self.z.xml(part), self.z.links(part)
        if root.get("show") in ("0", "false"):
            out["hidden"].append(int(n))
        tree, texts = root.find(f"{P}cSld/{P}spTree"), []
        add = lambda key, value: out[key].setdefault(n, []).append(value)  # noqa: E731

        def walk(e):
            for s in e:
                if s.tag == MC + "AlternateContent":
                    choice = s.find(MC + "Choice")
                    walk(choice if choice is not None else s.find(MC + "Fallback"))
                elif s.tag == P + "grpSp":
                    add("groups", 1)
                    walk(s)
                elif s.tag == P + "cxnSp":
                    add("connectors", 1)
                elif s.tag == P + "sp":
                    holder = s.find(f"{P}nvSpPr/{P}nvPr/{P}ph")
                    if holder is not None:
                        add("holders", holder.get("type", "body"))
                    if s.find(P + "txBody") is not None and (holder is None or holder.get("type") != "sldNum"):
                        texts.extend(self.paras(s.find(P + "txBody")))
                        for b in s.iter(A + "buAutoNum"):
                            add("numbers", b.get("type"))
                elif s.tag == P + "pic":
                    about, xf, cut = s.find(f"{P}nvPicPr/{P}nvPr"), s.find(f"{P}spPr/{A}xfrm/{A}ext"), s.find(f"{P}blipFill/{A}srcRect")
                    played = next((k for k, t in (("audio", "audioFile"), ("video", "videoFile")) if about.find(A + t) is not None), "")
                    target = links.get(about.find(f"{A}{played}File").get(R + "link"), ("", "", 0))[1] if played else ""
                    if played and z.filled(target):
                        add("media", played)
                    elif not played:
                        crop = [round(int(cut.get(k, 0)) / 1000) for k in "ltrb"] if cut is not None else None
                        add("images", [round(int(xf.get("cx")) / 36000), round(int(xf.get("cy")) / 36000), crop if crop and any(crop) else None])
                elif s.tag == P + "graphicFrame":
                    for t in s.iter(A + "tbl"):
                        rows = [["\n".join(self.paras(c)) for c in r.findall(A + "tc")] for r in t.findall(A + "tr")]
                        add("tables", rows)
                        texts.extend(x for r in rows for c in r for x in c.split("\n") if x.strip())
                    for c in s.iter(C + "chart"):
                        add("charts", chart(z, links[c.get(R + "id")][1]))
                    for d in s.iter(DGM + "relIds"):
                        add("diagrams", [x for x in ("".join(q.text or "" for q in t.iter(A + "t")) for t in z.xml(links[d.get(R + "dm")][1]).iter(DGM + "pt")) if x.strip()])
        walk(tree)
        out["slides"].append(texts)
        for r in tree.iter(A + "r"):
            h = r.find(f"{A}rPr/{A}hlinkClick")
            if h is not None and h.get(R + "id") in links:
                target = links[h.get(R + "id")][1]
                add("links", [r.findtext(A + "t"), f"slide {parts.index(target) + 1}" if target in parts else target])
        for p in z.of(part, "notesSlide"):
            for s in z.xml(p).iter(P + "sp"):
                ph = s.find(f"{P}nvSpPr/{P}nvPr/{P}ph")
                if ph is not None and ph.get("type") == "body":
                    text = "\n".join(self.paras(s.find(P + "txBody")))
                    if text:
                        out["notes"][n] = text
        for p in z.of(part, "comments"):
            for c in z.xml(p).iter(P + "cm"):
                add("comments", [self.people.get(c.get("authorId"), "?"), c.findtext(P + "text")])
        move = root.find(f"{MC}AlternateContent/{MC}Choice/{P}transition")
        move = move if move is not None else root.find(P + "transition")
        if move is not None and len(move):
            add("transitions", [move[0].tag.rsplit("}", 1)[-1], round(int(move.get("advTm", 0)) / 1000)])
        for t in root.iter(P + "cTn"):
            if t.get("presetClass") == "entr":
                add("animations", [{"10": "fade", "1": "appear"}.get(t.get("presetID"), t.get("presetID")), {"clickEffect": "click", "afterEffect": "after", "withEffect": "with"}.get(t.get("nodeType"), "")])


# PDF
def read_pdf(path, password=""):
    import pypdf
    import pypdfium2
    out = {}
    try:
        doc = pypdfium2.PdfDocument(str(path), password=password or None)
    except pypdfium2.PdfiumError as e:
        raise Unreadable(f"PDFium: {e}")
    try:
        out["pages"], out["sizes"] = [], []
        for page in doc:
            out["pages"].append([x for x in (flat(t) for t in page.get_textpage().get_text_range().splitlines()) if x])
            out["sizes"].append([round(v) for v in page.get_size()])
        out["images"] = sum(1 for page in doc for o in page.get_objects(filter=[pypdfium2.raw.FPDF_PAGEOBJ_IMAGE]))
        out["turns"] = [page.get_rotation() for page in doc]
        rights = pypdfium2.raw.FPDF_GetDocPermissions(doc)
        out["allowed"] = {"print": bool(rights & 4), "modify": bool(rights & 8), "copy": bool(rights & 16)}
    finally:
        doc.close()
    raw = Path(path).read_bytes()
    if b"/AESV3" in raw or b"/AESV2" in raw:                          # pypdf cần thêm thư viện để giải mã; phần chữ đã đọc bằng PDFium
        out["cipher"] = "AES-256" if b"/AESV3" in raw else "AES-128"
        return out
    r = pypdf.PdfReader(str(path), strict=False)
    lock = r.trailer.get("/Encrypt")
    if lock is not None:
        lock = lock.get_object()
        out["cipher"] = f"RC4-{lock.get('/Length', 40)}"
        r.decrypt(password)
    root = r.trailer["/Root"]
    pages = {p.indirect_reference.idnum: i for i, p in enumerate(r.pages, 1)}
    text = lambda v: v if v is None else str(v)  # noqa: E731
    out["fields"], out["options"], out["signatures"] = {}, {}, []

    def field(f, name=""):
        name = ".".join(x for x in (name, text(f.get("/T"))) if x)
        kids = [k.get_object() for k in f.get("/Kids", [])]
        if any("/T" in k for k in kids):
            for k in kids:
                field(k, name)
            return
        kind, value = f.get("/FT"), f.get("/V")
        if kind == "/Sig":
            if value is not None:
                v = value.get_object()
                a, b, c, d = v["/ByteRange"]
                out["signatures"].append({"field": name, "name": text(v.get("/Name")), "covers": "whole" if a == 0 and c + d == len(raw) and raw[b:b + 1] == b"<" and raw[c - 1:c] == b">" else "part"})
            return
        out["fields"][name] = text(value.get_object() if hasattr(value, "get_object") else value).lstrip("/") if value is not None else "Off" if kind == "/Btn" else ""
        if "/Opt" in f:
            out["options"][name] = [text(o if isinstance(o, str) else o[1]) for o in f["/Opt"]]
    form = root.get("/AcroForm")
    for f in (form.get_object().get("/Fields", []) if form is not None else []):
        field(f.get_object())

    def named(kind):
        """Mọi mục trong cây tên của tệp."""
        stack = [root["/Names"][kind]] if "/Names" in root and kind in root["/Names"] else []
        while stack:
            t = stack.pop().get_object()
            stack += list(t.get("/Kids", []))
            yield from ((str(k), v.get_object()) for k, v in zip(t.get("/Names", [])[::2], t.get("/Names", [])[1::2]))
    names = {k: v["/D"] if isinstance(v, dict) else v for k, v in named("/Dests")}

    def place(dest):
        dest = names.get(str(dest), dest) if isinstance(dest, str) else dest
        return pages.get(dest[0].idnum) if dest else None
    out["notes"], out["links"] = [], []
    for i, page in enumerate(r.pages, 1):
        for a in page.get("/Annots", None) or []:
            a = a.get_object()
            kind = str(a["/Subtype"])[1:]
            if kind == "Link":
                act = a.get("/A", {}).get_object() if "/A" in a else {}
                out["links"].append(str(act["/URI"]) if "/URI" in act else f"page {place(a.get('/Dest') or act.get('/D'))}")
            elif kind not in ("Widget", "Popup"):
                out["notes"].append({"page": i, "kind": kind, "text": text(a.get("/Contents", ""))})
    out["outline"] = []

    def walk(items, level):
        for o in items:
            if isinstance(o, list):
                walk(o, level + 1)
            else:
                out["outline"].append([level, str(o.title), r.get_destination_page_number(o) + 1])
    walk(r.outline, 0)
    out["attached"] = {str(v.get("/UF") or v.get("/F") or k): hashlib.sha256(v["/EF"]["/F"].get_object().get_data()).hexdigest() for k, v in named("/EmbeddedFiles")}
    layers = root.get("/OCProperties")
    if layers is not None:
        off = {x.idnum for x in layers["/D"].get("/OFF", [])}
        out["layers"] = {str(g.get_object()["/Name"]): g.idnum not in off for g in layers["/OCGs"]}
    out["tags"] = []
    if "/StructTreeRoot" in root:
        def tags(e):
            e = e.get_object()
            for k in (e if isinstance(e, list) else [e]):
                k = k.get_object() if hasattr(k, "get_object") else k
                if isinstance(k, dict) and "/S" in k:
                    out["tags"].append(str(k["/S"])[1:])
                    if "/K" in k:
                        tags(k["/K"])
        tags(root["/StructTreeRoot"]["/K"])
    if "/Metadata" in root:
        xmp = root["/Metadata"].get_object().get_data().decode("utf-8", "replace")
        part, grade = (re.search(rf"pdfaid:{k}(?:>|=\")(\w+)", xmp) for k in ("part", "conformance"))
        out["pdfa"] = part[1] + grade[1] if part and grade else ""
    return out


def read(path, password=""):
    path = Path(path)
    reader = {".docx": lambda: Word(path).read(), ".xlsx": lambda: Sheets(path).read(), ".pptx": lambda: Slides(path).read(), ".pdf": lambda: read_pdf(path, password)}.get(path.suffix.lower())
    if not reader:
        raise Unreadable(f"chưa có bộ đọc cho {path.suffix}")
    try:
        return reader()
    except (zipfile.BadZipFile, ElementTree.ParseError, LookupError, ValueError, AttributeError, TypeError) as e:
        raise Unreadable(f"{type(e).__name__}: {e}")


# So với đáp án
SUBSET = {"look", "langs", "tabs", "looks", "names", "cells", "formulas", "formats", "print", "rich", "size", "sums", "theme", "fields_pdf"}
SKIP = {"unicode", "scanned", "password", "damaged", "shown", "named", "stale"}          # dành cho bài khác: đổi mã, nhận dạng chữ, hiển thị trong ứng dụng
ANY_ORDER = {"heads", "fields", "bookmarks", "alts", "protected", "options"}


def same(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        return abs(a - b) <= max(1e-9, abs(a) * 1e-9)
    if isinstance(a, str) and isinstance(b, str):
        return unicodedata.normalize("NFC", a) == unicodedata.normalize("NFC", b)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(v, b[k]) for k, v in a.items())
    return a == b


def compare(want, got):
    """Danh sách (chỗ, cần, thấy). Rỗng là giữ đủ."""
    out = []
    for key, a in want.items():
        if key in SKIP:
            continue
        b = got.get(key)
        if key == "formulas":
            a = {s: {r: simple(f) for r, f in rows.items()} for s, rows in a.items()}
        elif key == "names":
            a, b = ({k: simple(v) for k, v in x.items()} for x in (a, b))
        elif key == "limits":
            a = {s: [[r[0], r[1], simple(r[2])] for r in rows] for s, rows in a.items()}
        elif key == "links" and isinstance(a, dict):
            a = {s: [[r[0], simple(r[1]) if "!" in r[1] else r[1]] for r in rows] for s, rows in a.items()}
        elif key == "sparklines":
            a = {s: [[k, d, simple(f)] for k, d, f in rows] for s, rows in a.items()}
        elif key == "charts":
            tidy = lambda c: {**c, "refs": {n: simple(r) for n, r in c["refs"].items()}}  # noqa: E731
            a = {str(k): [tidy(c) for c in v] for k, v in a.items()} if isinstance(a, dict) else [tidy(c) for c in a]
        elif key == "sums":
            out += [(f"sums {k}", v, s) for k, v in a.items() for s in [total(got, k)] if not same(v, s)]
            continue
        if key == "pages":                                            # PDF: cùng một dòng có thể đọc ra thành nhiều mẩu, nên so chữ của cả trang
            x, y = ([flat(" ".join(p)) for p in v] for v in (a, b or []))
            out += [("số trang", len(x), len(y))] if len(x) != len(y) else [(f"trang {i}", p, q) for i, (p, q) in enumerate(zip(x, y), 1) if p != q]
        elif key == "look":
            for start, props in a.items():
                found = next((v for t, v in b.items() if t.startswith(flat(start)[:40]) or flat(start).startswith(t) and len(t) > 12), None)
                out += [(f"look “{start[:40]}” {k}", v, found.get(k) if found else None) for k, v in props.items() if not found or not same(v, found.get(k, ""))]
        elif key == "tabs":
            for start, stops in a.items():
                found = next((v for t, v in b.items() if t.startswith(start)), None)
                if found != stops:
                    out.append((f"tabs “{start}”", stops, found))
        elif key in SUBSET and isinstance(a, dict):
            deep(key, a, b or {}, out)
        elif key in ANY_ORDER and isinstance(a, list):
            left = list(b or [])
            for x in a:
                if x in left:
                    left.remove(x)
                else:
                    out.append((key, x, None))
            out += [(key, None, x) for x in left]
        elif isinstance(a, list) and isinstance(b, list):
            rows(key, a, b, out)
        elif isinstance(a, dict) and isinstance(b, dict):
            for k in sorted(a.keys() | b.keys()):
                if key == "rules":                                    # thứ tự ghi không quan trọng, mức ưu tiên nằm trong từng quy tắc
                    a, b = ({s: sorted(v) for s, v in x.items()} for x in (a, b))
                if isinstance(a.get(k), list) and isinstance(b.get(k), list):
                    rows(f"{key} {k}", a[k], b[k], out)
                elif not same(a.get(k), b.get(k)):
                    out.append((f"{key} {k}", a.get(k), b.get(k)))
        elif not same(a, b):
            out.append((key, a, b))
    return out


def typed(text):
    """Giá trị mà ô nhận khi gõ chuỗi này."""
    day = re.fullmatch(r"(\d\d)/(\d\d)/(\d{4})", text)
    if day:
        return (datetime.date(int(day[3]), int(day[2]), int(day[1])) - datetime.date(1899, 12, 30)).days
    try:
        return float(re.sub(r"^(-?\d+),(\d+)$", r"\1.\2", text))         # người Việt gõ dấu phẩy thập phân
    except ValueError:
        return text


def after(keep, step, kind, times):
    """Đáp án sau khi làm times thao tác sửa. Trả về (đáp án mới, chữ thêm vào trang PDF)."""
    keep, added = copy.deepcopy(keep), {}
    for _ in range(times):
        if not step:
            break
        if kind == "docx":
            i = next(i for i, t in enumerate(keep["text"]) if isinstance(t, str) and flat(t) == flat(step["after"]))
            keep["text"][i] = flat(keep["text"][i] + step["type"])
        elif kind == "pptx":
            last = keep["named"][str(step["slide"])][step["shape"]]
            rows = keep["slides"][step["slide"] - 1]
            rows[len(rows) - 1 - rows[::-1].index(last)] = last + step["type"]
            keep["named"][str(step["slide"])][step["shape"]] = last + step["type"]
        elif kind == "xlsx":
            expect = {k if "!" in k else f"{step['sheet']}!{k}": v for k, v in step["expect"].items() if k != "sums"}
            # Công thức khác có thể đổi theo mà đáp án không nêu: chỉ so công thức, không so giá trị
            for sheet, rows in keep["formulas"].items():
                for ref in rows:
                    if f"{sheet}!{ref}" not in expect:
                        keep["cells"][sheet].pop(ref, None)
            for k, v in {f"{step['sheet']}!{step['cell']}": typed(step["type"]), **expect}.items():
                sheet, ref = k.rsplit("!", 1)
                keep["cells"][sheet][ref] = v
            keep["sums"] = {**keep.get("sums", {}), **step["expect"].get("sums", {})}
            for charts in keep.get("charts", {}).values():
                for c in charts:
                    for name, ref in c["refs"].items():
                        sheet, area = ref.replace("'", "").replace("$", "").split("!")
                        col, first, end = re.fullmatch(r"([A-Z]+)(\d+):[A-Z]+(\d+)", area).groups()
                        c["values"][name] = [keep["cells"][sheet].get(f"{col}{r}", v) for r, v in zip(range(int(first), int(end) + 1), c["values"][name])]
        elif kind == "pdf" and "page" in step:
            added.setdefault(step["page"], []).append(step["type"])
        elif kind == "pdf":
            keep["fields"][step["field"]] = step["type"]
        step = step.get("then")
    return keep, added


def deep(where, a, b, out):
    """Mọi thứ trong a phải có trong b; b có thêm thì không sao."""
    for k, v in a.items():
        if isinstance(v, dict) and "error" not in v:
            deep(f"{where} {k}", v, b.get(k) or {}, out)
        elif not same(v, b.get(k)):
            out.append((f"{where} {k}", v, b.get(k)))


def rows(where, a, b, out):
    x, y = ([json.dumps(v, ensure_ascii=False, sort_keys=True) for v in t] for t in (a, b))
    if len(a) == len(b):
        out += [(f"{where} [{i + 1}]", p, q) for i, (p, q) in enumerate(zip(a, b)) if not same(p, q)]
        return
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
        if op != "equal":
            out.append((f"{where} [{i1 + 1}]", a[i1:i2], b[j1:j2]))


def take(pages, n, text):
    """Bỏ chữ vừa gõ ra khỏi trang, để phần còn lại so được với bản gốc. Trả về có thấy chữ đó không."""
    joined = flat(" ".join(pages[n - 1])) if n <= len(pages) else ""
    if text not in joined:
        return False
    pages[n - 1] = [joined.replace(text, "", 1)]
    return True


def total(got, area):
    sheet, ref = area.split("!")
    col, first, last = re.fullmatch(r"([A-Z]+)(\d+):[A-Z]+(\d+)", ref).groups()
    cells = got["cells"].get(sheet, {})
    return sum(cells.get(f"{col}{r}") or 0 for r in range(int(first), int(last) + 1))


def show(v, limit=160):
    t = json.dumps(v, ensure_ascii=False)
    return t if len(t) <= limit else t[:limit] + "…"


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if not argv:
        print(__doc__)
        return 2
    try:
        if len(argv) in (3, 5, 6) and argv[1] == "--answer" and argv[3:4] in ([], ["--after"]):
            want, times = json.loads(Path(argv[2]).read_text(encoding="utf-8")), int(argv[4]) if len(argv) > 4 else 0
            keep, added = after(want["keep"], want["edit"], Path(argv[0]).suffix[1:].lower(), times)
            got = read(argv[0], want["keep"].get("password", {}).get("open", ""))
            lost = [(f"trang {n}: chữ vừa gõ", t, None) for n, rows in added.items() for t in rows if not take(got["pages"], n, t)]
            found = lost + compare(keep, got)
            if argv[-1] == "--json":
                print(json.dumps([[w, a, b] for w, a, b in found], ensure_ascii=False))
                return 1 if found else 0
            for where, a, b in found:
                print(f"{where}: cần {show(a)}, thấy {show(b)}")
            print(f"{len(found)} chỗ khác")
            return 1 if found else 0
        print(json.dumps(read(argv[0], argv[1] if len(argv) > 1 else ""), ensure_ascii=False, indent=1))
        return 0
    except Unreadable as e:
        print(f"không đọc được: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
