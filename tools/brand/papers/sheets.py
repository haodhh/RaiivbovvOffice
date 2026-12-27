# SPDX-License-Identifier: AGPL-3.0-only
"""Trình dựng XLSX. Giá trị của công thức do Python tính riêng rồi ghi vào tệp và vào đáp án."""
import datetime
import re

from .ooxml import A, HEAD, O, OFFICE, PIC, Package, chart, chart_answer, esc, theme

SML = OFFICE + "spreadsheetml."
NS = f'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="{O}"'
X14 = 'xmlns:x14="http://schemas.microsoft.com/office/spreadsheetml/2009/9/main" xmlns:xm="http://schemas.microsoft.com/office/excel/2006/main"'
XDR = "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing"
MONEY, WHOLE, PERCENT, DAY = '#,##0\\ "₫"', "#,##0", "0%", "dd/mm/yyyy"
BUILTIN = {"General": 0, "0": 1, "0.00": 2, "#,##0": 3, "#,##0.00": 4, "0%": 9, "0.00%": 10, "0.00E+00": 11, "@": 49}


def col(n):
    out = ""
    while n:
        n, r = divmod(n - 1, 26)
        out = chr(65 + r) + out
    return out


def at(ref):
    letters, row = re.fullmatch(r"([A-Z]+)(\d+)", ref).groups()
    n = 0
    for c in letters:
        n = n * 26 + ord(c) - 64
    return n, int(row)


EPOCH, EPOCH_1904 = datetime.datetime(1899, 12, 30), datetime.datetime(1904, 1, 1)


def serial(d, base=EPOCH):
    if not isinstance(d, datetime.datetime):
        d = datetime.datetime(d.year, d.month, d.day)
    return (d - base).total_seconds() / 86400


class F:
    """Công thức và giá trị phải ra. area: vùng của công thức mảng; dynamic: mảng tự tràn. Không có công thức: ô do mảng ở ô khác tràn tới."""

    def __init__(self, text, value, area="", dynamic=False):
        self.text, self.value, self.area, self.dynamic = text, value, area, dynamic


class E(str):
    """Giá trị lỗi như #N/A."""


class Rich:
    def __init__(self, *runs):
        self.runs = [r if isinstance(r, tuple) else (r, {}) for r in runs]
        self.text = "".join(t for t, _ in self.runs)


def plain(v):
    """Giá trị trong đáp án: số, chữ, đúng/sai, hoặc lỗi."""
    return {"error": str(v)} if isinstance(v, E) else v.text if isinstance(v, Rich) else round(v, 9) if isinstance(v, float) else v


class Sheet:
    def __init__(self, book, name, state):
        self.book, self.name, self.state = book, name, state
        self.rows, self.widths, self.hidden_cols, self.outline_cols, self.heights, self.hidden_rows, self.outline_rows = {}, {}, set(), {}, {}, set(), {}
        self.merged, self.freeze, self.cf, self.dv, self.links, self.notes, self.threads, self.pictures, self.charts, self.tables, self.sparks, self.pivots = [], "", [], [], [], [], [], [], [], [], [], []
        self.filter, self.filter_xml, self.protect, self.page, self.tab, self.big, self.breaks, self.grid = "", "", None, {}, "", False, [], True

    def put(self, ref, value, **how):
        c, r = at(ref)
        self.rows.setdefault(r, {})[c] = (value, self.book.xf(how))
        keep = self.book.keep
        if self.big:
            return
        shown = value.value if isinstance(value, F) else value
        if isinstance(shown, (datetime.date, datetime.datetime)):
            shown = serial(shown, self.book.base)
        if value is not None:
            keep["cells"].setdefault(self.name, {})[ref] = plain(shown)
        if isinstance(value, F) and value.text:
            keep["formulas"].setdefault(self.name, {})[ref] = value.text
        if how.get("fmt", "General") != "General" and value is not None:
            keep["formats"].setdefault(self.name, {})[ref] = how["fmt"]

    def row(self, r, values, start=1, each=(), **how):
        for i, v in enumerate(values):
            if v is not None:
                self.put(f"{col(start + i)}{r}", v, **{**how, **(each[i] if i < len(each) and each[i] else {})})

    def merge(self, *refs):
        self.merged += refs

    def note(self, key, value):
        self.book.keep.setdefault(key, {}).setdefault(self.name, []).append(value)

    def rule(self, area, xml, kind, dxf=None):
        """xml: phần trong thẻ cfRule; %s là số thứ tự kiểu và mức ưu tiên."""
        style = f' dxfId="{self.book.dxf(dxf)}"' if dxf else ""
        self.book.priority += 1
        self.cf.append((area, xml.replace("@", f'{style} priority="{self.book.priority}"', 1)))
        self.note("rules", [area, kind])

    def allow(self, area, kind, one, two="", op="", title="", text="", error=""):
        more = (f' operator="{op}"' if op else "") + (f' showInputMessage="1" promptTitle="{esc(title)}" prompt="{esc(text)}"' if text else "") + (f' showErrorMessage="1" error="{esc(error)}"' if error else "")
        self.dv.append(f'<dataValidation type="{kind}"{more} allowBlank="1" sqref="{area}"><formula1>{esc(one)}</formula1>{f"<formula2>{esc(two)}</formula2>" if two else ""}</dataValidation>')
        self.note("limits", [area, kind, one])

    def link(self, ref, target, inside=False):
        self.links.append((ref, target, inside))
        self.note("links", [ref, target])

    def comment(self, ref, author, text):
        self.notes.append((ref, author, text, ""))
        self.note("comments", [ref, author, text])

    def thread(self, ref, *said):
        """Trao đổi nhiều lượt như Excel đời mới: ghi trong threadedComments, kèm một ghi chú thường cho chương trình đời cũ."""
        first = ""
        for author, text in said:
            key = f"{{A0000001-0000-4000-8000-{len(self.threads) + 1:012}}}"
            who = next((g for n, g in self.book.people if n == author), None)
            if who is None:
                who = f"{{B0000001-0000-4000-8000-{len(self.book.people) + 1:012}}}"
                self.book.people.append((author, who))
            self.threads.append((ref, who, key, first, text))
            self.note("comments", [ref, author, text])
            first = first or key
        old = "[Threaded comment]\n\nYour version of Excel allows you to read this threaded comment; however, any edits to it will get removed if the file is opened in a newer version of Excel.\n\nComment:\n    " + "\nReply:\n    ".join(t for _, t in said)
        self.notes.append((ref, f"tc={first}", old, first))

    def picture(self, data, ext, cell, w, h):
        self.pictures.append((data, ext, cell, w, h))
        self.note("images", [cell, w, h])

    def chart(self, cell, w, h, kind, title, cats, series, refs, **how):
        self.charts.append((cell, w, h, chart(kind, title, cats, series, refs, **how) % ""))
        self.note("charts", chart_answer(kind, title, cats, series, refs, how.get("second", ())))


class Book:
    def __init__(self, title, lang="vi-VN", font="Times New Roman", size=12, plain=False, base1904=False, stale=False, manual=False):
        self.manual = manual                                            # người lập sổ đặt chế độ tính thủ công (F9)
        self.stale = stale                                              # giá trị ghi sẵn của mọi công thức đều sai, ứng dụng phải tự tính lại
        self.pkg = Package("xl/workbook.xml", SML + "sheet.main+xml", title, lang, "Microsoft Excel")
        self.sheets, self.names, self.fonts, self.fills, self.borders, self.formats, self.xfs, self.dxfs, self.strings, self.priority = [], [], [], ["<fill><patternFill patternType=\"none\"/></fill>", "<fill><patternFill patternType=\"gray125\"/></fill>"], [], {}, [], [], {}, 0
        self.base = EPOCH_1904 if base1904 else EPOCH
        self.font, self.size, self.base1904, self.outside, self.lock, self.people = font, size, base1904, [], False, []
        self.keep = {"sheets": [], "cells": {}, "formulas": {}, "formats": {}, "base_row": {}, "hollow": 0}
        if stale:
            self.keep["stale"] = True
        self.xf({})

    def sheet(self, name, state="visible"):
        self.sheets.append(Sheet(self, name, state))
        self.keep["sheets"].append([name, state])
        self.keep["base_row"][name] = 15.75                            # dòng trống cao như Excel tính cho Times New Roman 12
        return self.sheets[-1]

    def name(self, name, ref, only=None, hidden=False):
        self.names.append((name, ref, only, hidden))
        if not name.startswith("_xlnm"):
            self.keep.setdefault("names", {})[name] = ref

    @staticmethod
    def _add(rows, xml):
        if xml not in rows:
            rows.append(xml)
        return rows.index(xml)

    def _font(self, h):
        return ("<font>" + "<b/>" * h.get("b", 0) + "<i/>" * h.get("i", 0) + "<strike/>" * h.get("strike", 0) + "<u/>" * h.get("u", 0) + f'<sz val="{h.get("size", self.size)}"/><color rgb="FF{h.get("color", "000000")}"/><name val="{h.get("font", self.font)}"/></font>')

    def xf(self, h):
        font, border = self._add(self.fonts, self._font(h)), ""
        fill = self._add(self.fills, f'<fill><patternFill patternType="solid"><fgColor rgb="FF{h["fill"]}"/><bgColor indexed="64"/></patternFill></fill>') if h.get("fill") else 0
        edge = h.get("border", "")
        sides = "".join(f'<{s} style="{edge}"><color auto="1"/></{s}>' if edge else f"<{s}/>" for s in ("left", "right", "top", "bottom")) + "<diagonal/>"
        border = self._add(self.borders, f"<border>{sides}</border>")
        fmt = h.get("fmt", "General")
        number = BUILTIN.get(fmt, 0) if fmt in BUILTIN else self.formats.setdefault(fmt, 164 + len(self.formats))
        how = (f' horizontal="{h["align"]}"' if h.get("align") else "") + (f' vertical="{h["valign"]}"' if h.get("valign") else "") + (' wrapText="1"' if h.get("wrap") else "") + (f' textRotation="{h["turn"]}"' if h.get("turn") else "") + (f' indent="{h["indent"]}"' if h.get("indent") else "")
        guard = (' locked="0"' if h.get("open") else "") + (' hidden="1"' if h.get("secret") else "")
        inner = (f"<alignment{how}/>" if how else "") + (f"<protection{guard}/>" if guard else "")
        flags = (' applyNumberFormat="1"' if number else "") + (' applyFont="1"' if font else "") + (' applyFill="1"' if fill else "") + (' applyBorder="1"' if border else "") + (' applyAlignment="1"' if how else "") + (' applyProtection="1"' if guard else "")
        return self._add(self.xfs, f'<xf numFmtId="{number}" fontId="{font}" fillId="{fill}" borderId="{border}" xfId="0"{flags}' + (f">{inner}</xf>" if inner else "/>"))

    def dxf(self, h):
        return self._add(self.dxfs, "<dxf>" + (f'<font>{"<b/>" * h.get("b", 0)}<color rgb="FF{h["color"]}"/></font>' if h.get("color") else "") + (f'<fill><patternFill><bgColor rgb="FF{h["fill"]}"/></patternFill></fill>' if h.get("fill") else "") + "</dxf>")

    def _string(self, v):
        xml = "".join(f"<r><rPr>{'<b/>' * h.get('b', 0)}{'<i/>' * h.get('i', 0)}<sz val=\"{h.get('size', self.size)}\"/><color rgb=\"FF{h.get('color', '000000')}\"/><rFont val=\"{self.font}\"/></rPr><t xml:space=\"preserve\">{esc(t)}</t></r>" for t, h in v.runs) if isinstance(v, Rich) else f'<t xml:space="preserve">{esc(v)}</t>'
        return self.strings.setdefault(xml, len(self.strings))

    def _cell(self, ref, value, style):
        s = f' s="{style}"' if style else ""
        formula, more = "", ""
        if isinstance(value, F):
            more = ' cm="1"' if value.dynamic else ""
            formula = "" if not value.text else f'<f t="array" ref="{value.area}">{esc(value.text)}</f>' if value.area else f"<f>{esc(value.text)}</f>"
            value = value.value if not self.stale else None if value.value is None else "giá trị cũ" if isinstance(value.value, str) else -987654321
        if isinstance(value, (datetime.date, datetime.datetime)):
            value = serial(value, self.base)
        if value is None:
            return f'<c r="{ref}"{s}{more}>{formula}</c>' if formula else f'<c r="{ref}"{s}/>'
        if isinstance(value, E):
            return f'<c r="{ref}"{s} t="e"{more}>{formula}<v>{value}</v></c>'
        if isinstance(value, bool):
            return f'<c r="{ref}"{s} t="b"{more}>{formula}<v>{int(value)}</v></c>'
        if isinstance(value, (int, float)):
            return f'<c r="{ref}"{s}{more}>{formula}<v>{value!r}</v></c>'
        if formula:
            return f'<c r="{ref}"{s} t="str"{more}>{formula}<v>{esc(value)}</v></c>'
        return f'<c r="{ref}"{s} t="s"><v>{self._string(value)}</v></c>'

    def bytes(self):
        put, link, home = self.pkg.put, self.pkg.link, "xl/workbook.xml"
        ids = [link(home, "worksheet", f"xl/worksheets/sheet{i}.xml") for i in range(1, len(self.sheets) + 1)]
        tables = 0
        for i, s in enumerate(self.sheets, 1):
            tables = self._sheet(i, s, tables)
        outside = [link(home, "externalLink", part) for part in self._outside()]
        numbers = "".join(f'<numFmt numFmtId="{i}" formatCode="{esc(f)}"/>' for f, i in self.formats.items())
        put("xl/styles.xml", f'{HEAD}<styleSheet {NS}>{f"<numFmts count={chr(34)}{len(self.formats)}{chr(34)}>{numbers}</numFmts>" if numbers else ""}<fonts count="{len(self.fonts)}">{"".join(self.fonts)}</fonts><fills count="{len(self.fills)}">{"".join(self.fills)}</fills><borders count="{len(self.borders)}">{"".join(self.borders)}</borders>'
            f'<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="{len(self.xfs)}">{"".join(self.xfs)}</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles><dxfs count="{len(self.dxfs)}">{"".join(self.dxfs)}</dxfs></styleSheet>', SML + "styles+xml")
        link(home, "styles", "xl/styles.xml")
        link(home, "theme", put("xl/theme/theme1.xml", theme(minor=self.font, major=self.font), OFFICE + "theme+xml"))
        if self.strings:
            link(home, "sharedStrings", put("xl/sharedStrings.xml", f'{HEAD}<sst {NS} uniqueCount="{len(self.strings)}">{"".join(f"<si>{x}</si>" for x in self.strings)}</sst>', SML + "sharedStrings+xml"))
        if any(isinstance(v, F) and v.dynamic for s in self.sheets for r in s.rows.values() for v, _ in r.values()):
            link(home, "sheetMetadata", put("xl/metadata.xml", f'{HEAD}<metadata xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:xda="http://schemas.microsoft.com/office/spreadsheetml/2017/dynamicarray"><metadataTypes count="1"><metadataType name="XLDAPR" minSupportedVersion="120000" copy="1" pasteAll="1" pasteValues="1" merge="1" splitFirst="1" rowColShift="1" clearFormats="1" clearComments="1" assign="1" coerce="1" cellMeta="1"/></metadataTypes>'
                 '<futureMetadata name="XLDAPR" count="1"><bk><extLst><ext uri="{bdbb8cdc-fa1e-496e-a857-3c3f30c029c3}"><xda:dynamicArrayProperties fDynamic="1" fCollapsed="0"/></ext></extLst></bk></futureMetadata><cellMetadata count="1"><bk><rc t="1" v="0"/></bk></cellMetadata></metadata>', SML + "sheetMetadata+xml"))
        if self.people:
            link(home, "http://schemas.microsoft.com/office/2017/10/relationships/person", put("xl/persons/person.xml", f'{HEAD}<personList xmlns="http://schemas.microsoft.com/office/spreadsheetml/2018/threadedcomments">{"".join(f"<person displayName={chr(34)}{n}{chr(34)} id={chr(34)}{g}{chr(34)} userId={chr(34)}{n}{chr(34)} providerId={chr(34)}None{chr(34)}/>" for n, g in self.people)}</personList>', "application/vnd.ms-excel.person+xml"))
        caches = "".join(f'<pivotCache cacheId="{n}" r:id="{link(home, "pivotCacheDefinition", part)}"/>' for n, part in getattr(self, "caches", ()))
        names = []
        for name, ref, only, hidden in self.names:
            where = f' localSheetId="{[s.name for s in self.sheets].index(only)}"' if only else ""
            names.append(f'<definedName name="{name}"{where}{" hidden=%s1%s" % (chr(34), chr(34)) if hidden else ""}>{esc(ref)}</definedName>')
        sheets = "".join(f'<sheet name="{esc(s.name)}" sheetId="{i}"{"" if s.state == "visible" else f" state={chr(34)}{s.state}{chr(34)}"} r:id="{r}"/>' for i, (s, r) in enumerate(zip(self.sheets, ids), 1))
        put(home, f'{HEAD}<workbook {NS}><workbookPr{" date1904=%s1%s" % (chr(34), chr(34)) if self.base1904 else ""} defaultThemeVersion="124226"/>{"<workbookProtection lockStructure=%s1%s/>" % (chr(34), chr(34)) if self.lock else ""}<bookViews><workbookView activeTab="0"/></bookViews><sheets>{sheets}</sheets>'
            f'{"<externalReferences>" + "".join(f"<externalReference r:id={chr(34)}{i}{chr(34)}/>" for i in outside) + "</externalReferences>" if outside else ""}{"<definedNames>" + "".join(names) + "</definedNames>" if names else ""}<calcPr calcId="191029"{" calcMode=%smanual%s" % (chr(34), chr(34)) if self.manual else " fullCalcOnLoad=%s1%s" % (chr(34), chr(34)) if self.stale else ""}/>{f"<pivotCaches>{caches}</pivotCaches>" if caches else ""}</workbook>')
        return self.pkg.bytes()

    def _outside(self):
        for i, (target, sheet, cells) in enumerate(self.outside, 1):
            name = f"xl/externalLinks/externalLink{i}.xml"
            rows = {}
            for ref, v in cells.items():
                rows.setdefault(at(ref)[1], []).append(f'<cell r="{ref}"{"" if isinstance(v, (int, float)) else " t=%sstr%s" % (chr(34), chr(34))}><v>{esc(v)}</v></cell>')
            lines = "".join(f'<row r="{r}">' + "".join(c) + "</row>" for r, c in sorted(rows.items()))
            self.pkg.put(name, f'{HEAD}<externalLink {NS}><externalBook r:id="rId1"><sheetNames><sheetName val="{esc(sheet)}"/></sheetNames><sheetDataSet><sheetData sheetId="0">{lines}</sheetData></sheetDataSet></externalBook></externalLink>', SML + "externalLink+xml")
            self.pkg.link(name, "externalLinkPath", target, external=True)
            yield name

    def _sheet(self, i, s, tables):
        put, link, me, keep = self.pkg.put, self.pkg.link, f"xl/worksheets/sheet{i}.xml", self.keep
        rows = []
        for r in sorted(set(s.rows) | set(s.heights) | s.hidden_rows | set(s.outline_rows)):
            how = (f' ht="{s.heights[r]}" customHeight="1"' if r in s.heights else "") + (' hidden="1"' if r in s.hidden_rows else "") + (f' outlineLevel="{s.outline_rows[r]}"' if r in s.outline_rows else "")
            rows.append(f'<row r="{r}"{how}>' + "".join(self._cell(f"{col(c)}{r}", v, x) for c, (v, x) in sorted(s.rows.get(r, {}).items())) + "</row>")
        cols = "".join(f'<col min="{c}" max="{c}" width="{s.widths.get(c, 9.140625)}" customWidth="1"{" hidden=%s1%s" % (chr(34), chr(34)) if c in s.hidden_cols else ""}{f" outlineLevel={chr(34)}{s.outline_cols[c]}{chr(34)}" if c in s.outline_cols else ""}/>' for c in sorted(set(s.widths) | s.hidden_cols | set(s.outline_cols)))
        pane = ""
        if s.freeze:
            x, y = at(s.freeze)
            pane = f'<pane{f" xSplit={chr(34)}{x - 1}{chr(34)}" if x > 1 else ""}{f" ySplit={chr(34)}{y - 1}{chr(34)}" if y > 1 else ""} topLeftCell="{s.freeze}" activePane="{"bottomRight" if x > 1 and y > 1 else "bottomLeft" if y > 1 else "topRight"}" state="frozen"/>'
        p, setup = s.page, (f'<tabColor rgb="FF{s.tab}"/>' if s.tab else "") + ('<outlinePr summaryBelow="1"/>' if s.outline_rows else "") + ('<pageSetUpPr fitToPage="1"/>' if s.page.get("fit") else "")
        out = [f"<sheetPr>{setup}</sheetPr>" if setup else "", f'<sheetViews><sheetView workbookViewId="0"{" tabSelected=%s1%s" % (chr(34), chr(34)) if i == 1 else ""}{"" if s.grid else " showGridLines=%s0%s" % (chr(34), chr(34))}>{pane}</sheetView></sheetViews>', '<sheetFormatPr defaultRowHeight="15.75"/>', f"<cols>{cols}</cols>" if cols else "", f'<sheetData>{"".join(rows)}</sheetData>']
        if s.protect is not None:
            out.append(f'<sheetProtection sheet="1" objects="1" scenarios="1"{s.protect}/>')
            keep.setdefault("protected", []).append(s.name)
        if s.filter:
            out.append(f'<autoFilter ref="{s.filter}">{s.filter_xml}</autoFilter>')
            self.name("_xlnm._FilterDatabase", f"'{s.name}'!" + re.sub(r"([A-Z]+)(\d+)", r"$\1$\2", s.filter), s.name, True)
            keep.setdefault("filters", {})[s.name] = s.filter
        if s.merged:
            out.append(f'<mergeCells count="{len(s.merged)}">{"".join(f"<mergeCell ref={chr(34)}{m}{chr(34)}/>" for m in s.merged)}</mergeCells>')
            keep.setdefault("merged", {})[s.name] = sorted(s.merged)
        out += [f'<conditionalFormatting sqref="{a}">{x}</conditionalFormatting>' for a, x in s.cf]
        if s.dv:
            out.append(f'<dataValidations count="{len(s.dv)}">{"".join(s.dv)}</dataValidations>')
        if s.links:
            out.append("<hyperlinks>" + "".join(f'<hyperlink ref="{r}" location="{esc(t)}" display="{esc(t)}"/>' if inside else f'<hyperlink ref="{r}" r:id="{link(me, "hyperlink", t, external=True)}"/>' for r, t, inside in s.links) + "</hyperlinks>")
        for key, value in (("freeze", s.freeze), ("hidden_rows", sorted(s.hidden_rows)), ("hidden_cols", [col(c) for c in sorted(s.hidden_cols)]), ("outline", {str(k): v for k, v in s.outline_rows.items()})):
            if value:
                keep.setdefault(key, {})[s.name] = value
        if p:
            out.append('<printOptions horizontalCentered="1"/>' if p.get("center") else "")
            m = p.get("margins", (0.7, 0.7, 0.75, 0.75))
            fit = 'fitToWidth="%d" fitToHeight="%d" ' % tuple(p["fit"]) if p.get("fit") else ""
            paper, turn, edges = p.get("paper", 9), p.get("turn", "portrait"), "".join(f"<{tag}>{esc(p[k])}</{tag}>" for k, tag in (("head", "oddHeader"), ("foot", "oddFooter")) if p.get(k))
            out.append(f'<pageMargins left="{m[0]}" right="{m[1]}" top="{m[2]}" bottom="{m[3]}" header="0.3" footer="0.3"/><pageSetup paperSize="{paper}" {fit}orientation="{turn}"/>')
            out.append(f"<headerFooter>{edges}</headerFooter>" if edges else "")
            answer = {k: p[k] for k in ("paper", "turn", "fit", "head", "foot", "area", "titles") if k in p}
            keep.setdefault("print", {})[s.name] = {**answer, **({"fit": list(p["fit"])} if p.get("fit") else {})}
            for key, name in (("area", "_xlnm.Print_Area"), ("titles", "_xlnm.Print_Titles")):
                if p.get(key):
                    self.name(name, f"'{s.name}'!{p[key]}", s.name)
        if s.breaks:
            out.append(f'<rowBreaks count="{len(s.breaks)}" manualBreakCount="{len(s.breaks)}">{"".join(f"<brk id={chr(34)}{b}{chr(34)} max={chr(34)}16383{chr(34)} man={chr(34)}1{chr(34)}/>" for b in s.breaks)}</rowBreaks>')
            keep.setdefault("breaks", {})[s.name] = s.breaks
        if s.pictures or s.charts:
            out.append(f'<drawing r:id="{link(me, "drawing", self._drawing(i, s))}"/>')
        if s.notes:
            out.append(f'<legacyDrawing r:id="{self._notes(i, s, me)}"/>')
        if s.tables:
            parts = ""
            for t in s.tables:
                tables += 1
                parts += f'<tablePart r:id="{link(me, "table", put(f"xl/tables/table{tables}.xml", t.replace("@", str(tables)), SML + "table+xml"))}"/>'
            out.append(f'<tableParts count="{len(s.tables)}">{parts}</tableParts>')
        for n, (definition, target) in enumerate(s.pivots):
            link(me, "pivotTable", definition)
        if s.sparks:
            groups = "".join(f'<x14:sparklineGroup type="{kind}" displayEmptyCellsAs="gap" xmlns:x14="http://schemas.microsoft.com/office/spreadsheetml/2009/9/main"><x14:colorSeries rgb="FF0B7A66"/><x14:sparklines>{"".join(f"<x14:sparkline><xm:f>{esc(src)}</xm:f><xm:sqref>{dst}</xm:sqref></x14:sparkline>" for src, dst in pairs)}</x14:sparklines></x14:sparklineGroup>'.replace(' xmlns:x14="http://schemas.microsoft.com/office/spreadsheetml/2009/9/main"', "") for kind, pairs in s.sparks)
            out.append(f'<extLst><ext uri="{{05C60535-1F16-4fd2-B633-F4F36F0B64E0}}" {X14.split(" xmlns:xm")[0]}><x14:sparklineGroups xmlns:xm="http://schemas.microsoft.com/office/excel/2006/main">{groups}</x14:sparklineGroups></ext></extLst>')
            keep.setdefault("sparklines", {})[s.name] = [[kind, dst, src] for kind, pairs in s.sparks for src, dst in pairs]
        put(me, f'{HEAD}<worksheet {NS}>{"".join(out)}</worksheet>', SML + "worksheet+xml")
        return tables

    def _drawing(self, i, s):
        name, body, n = f"xl/drawings/drawing{i}.xml", "", 0

        def anchor(cell, w, h, inner):
            c, r = at(cell)
            return f'<xdr:oneCellAnchor><xdr:from><xdr:col>{c - 1}</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>{r - 1}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:from><xdr:ext cx="{w * 36000}" cy="{h * 36000}"/>{inner}<xdr:clientData/></xdr:oneCellAnchor>'
        for data, ext, cell, w, h in s.pictures:
            n += 1
            image = self.pkg.link(name, "image", self.pkg.put(f"xl/media/image{i}_{n}.{ext}", data))
            body += anchor(cell, w, h, f'<xdr:pic><xdr:nvPicPr><xdr:cNvPr id="{n + 1}" name="Ảnh {n}"/><xdr:cNvPicPr/></xdr:nvPicPr><xdr:blipFill><a:blip r:embed="{image}"/><a:stretch><a:fillRect/></a:stretch></xdr:blipFill><xdr:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{w * 36000}" cy="{h * 36000}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></xdr:spPr></xdr:pic>')
        for cell, w, h, xml in s.charts:
            n += 1
            part = self.pkg.link(name, "chart", self.pkg.put(f"xl/charts/chart{i}_{n}.xml", xml, OFFICE + "drawingml.chart+xml"))
            body += anchor(cell, w, h, f'<xdr:graphicFrame macro=""><xdr:nvGraphicFramePr><xdr:cNvPr id="{n + 1}" name="Biểu đồ {n}"/><xdr:cNvGraphicFramePr/></xdr:nvGraphicFramePr><xdr:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/></xdr:xfrm><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart"><c:chart xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" r:id="{part}"/></a:graphicData></a:graphic></xdr:graphicFrame>')
        return self.pkg.put(name, f'{HEAD}<xdr:wsDr xmlns:xdr="{XDR}" xmlns:a="{A}" xmlns:r="{O}" xmlns:pic="{PIC}">{body}</xdr:wsDr>', OFFICE + "drawing+xml")

    def _notes(self, i, s, me):
        authors, mine = list(dict.fromkeys(a for _, a, _, _ in s.notes)), 'xmlns:xr="http://schemas.microsoft.com/office/spreadsheetml/2014/revision"'
        body = "".join(f'<comment ref="{r}" authorId="{authors.index(a)}"' + (f' xr:uid="{g}"' if g else "") + f'><text><r><rPr><sz val="10"/><rFont val="Tahoma"/></rPr><t xml:space="preserve">{esc(t)}</t></r></text></comment>' for r, a, t, g in s.notes)
        self.pkg.link(me, "comments", self.pkg.put(f"xl/comments{i}.xml", f'{HEAD}<comments {NS} {mine}><authors>{"".join(f"<author>{esc(a)}</author>" for a in authors)}</authors><commentList>{body}</commentList></comments>', SML + "comments+xml"))
        shapes = "".join(f'<v:shape id="_x0000_s{1025 + k}" type="#_x0000_t202" style="position:absolute;margin-left:80pt;margin-top:5pt;width:160pt;height:60pt;z-index:{k + 1};visibility:hidden" fillcolor="#ffffe1" o:insetmode="auto"><v:fill color2="#ffffe1"/><v:textbox/><x:ClientData ObjectType="Note"><x:MoveWithCells/><x:SizeWithCells/><x:AutoFill>False</x:AutoFill><x:Row>{at(r)[1] - 1}</x:Row><x:Column>{at(r)[0] - 1}</x:Column></x:ClientData></v:shape>' for k, (r, *_) in enumerate(s.notes))
        drawing = self.pkg.link(me, "vmlDrawing", self.pkg.put(f"xl/drawings/vmlDrawing{i}.vml", f'<xml xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:x="urn:schemas-microsoft-com:office:excel"><v:shapetype id="_x0000_t202" coordsize="21600,21600" o:spt="202" path="m,l,21600r21600,l21600,xe"><v:stroke joinstyle="miter"/><v:path gradientshapeok="t" o:connecttype="rect"/></v:shapetype>{shapes}</xml>'))
        if s.threads:
            rows = "".join(f'<threadedComment ref="{r}" dT="2026-12-27T02:00:00.00" personId="{p}" id="{g}"{f" parentId={chr(34)}{parent}{chr(34)}" if parent else ""}><text>{esc(t)}</text></threadedComment>' for r, p, g, parent, t in s.threads)
            self.pkg.link(me, "http://schemas.microsoft.com/office/2017/10/relationships/threadedComment", self.pkg.put(f"xl/threadedComments/threadedComment{i}.xml", f'{HEAD}<ThreadedComments xmlns="http://schemas.microsoft.com/office/spreadsheetml/2018/threadedcomments">{rows}</ThreadedComments>', "application/vnd.ms-excel.threadedcomments+xml"))
        return drawing


def small_book(name, head, rows):
    """Bảng nhỏ một trang, để nhúng làm số liệu của biểu đồ."""
    b = Book(name, plain=True)
    s = b.sheet("Sheet1")
    s.row(1, head)
    for i, r in enumerate(rows, 2):
        s.row(i, r)
    return b.bytes()
