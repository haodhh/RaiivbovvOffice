# SPDX-License-Identifier: AGPL-3.0-only
"""Tạo các tệp nhỏ có nội dung của bộ mẫu M0 ở từng định dạng, để thử bộ đọc và bộ chấm mà không cần Office."""
import importlib.util
import os
import sys
import textwrap
import unittest
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent / "m0"))
import content  # noqa: E402
import make_samples  # noqa: E402
import report  # noqa: E402

ODF = " ".join(f'xmlns:{p}="{u[1:-1]}"' for p, u in (("office", content.OFFICE), ("text", content.TEXT), ("table", content.TABLE), ("draw", content.DRAW),
                                                      ("style", content.STYLE), ("xlink", content.XLINK), ("config", content.CONFIG)))
# Máy cá nhân chưa cài thư viện thì bỏ qua và nói rõ; máy CI thì phải có đủ
MISSING = [m for m in ("openpyxl", "pypdfium2", "pypdf") if not importlib.util.find_spec(m)]
needs_readers = unittest.skipIf(MISSING and not os.environ.get("CI"), f"thiếu {', '.join(MISSING)}: pip install -r tests/requirements.txt")
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 32


def samples(folder):
    """Ba tệp Office mẫu thật, cùng một tệp giả mang tên tệp PDF mẫu."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    names = report.CATALOG["samples"]
    make_samples.docx(folder / names["docx"])
    make_samples.xlsx(folder / names["xlsx"])
    make_samples.pptx(folder / names["pptx"])
    pdf(folder / names["pdf"], [["PHIẾU THU TIỀN MẶT"], ["Trang hai"]])
    return folder


def pack(path, parts):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in parts.items():
            z.writestr(name, data)


def odt(path, doc):
    def block(b):
        if b[0] == "p":
            return f"<text:p>{escape(b[1])}</text:p>"
        rows = "".join("<table:table-row>" + "".join(f"<table:table-cell><text:p>{escape(c)}</text:p></table:table-cell>" for c in r) + "</table:table-row>" for r in b[1])
        return f"<table:table>{rows}</table:table>"
    pictures = '<text:p><draw:frame><draw:image xlink:href="Pictures/a.png"/></draw:frame></text:p>' * doc["images"]
    edge = "".join(f"<style:{k}>" + "".join(f"<text:p>{escape(t)}</text:p>" for t in doc[k]) + f"</style:{k}>" for k in ("header", "footer"))
    pack(path, {"content.xml": f"<office:document-content {ODF}><office:body><office:text>{pictures}{''.join(map(block, doc['blocks']))}</office:text></office:body></office:document-content>",
                "styles.xml": f"<office:document-styles {ODF}><office:master-styles><style:master-page>{edge}</style:master-page></office:master-styles></office:document-styles>",
                "Pictures/a.png": PNG})


def rtf(path, doc):
    def text(t):
        return "".join(f"\\u{ord(c) if ord(c) < 32768 else ord(c) - 65536}*" for c in t)

    def block(b):
        if b[0] == "p":
            return f"\\pard\\plain {{\\f1 {text(b[1])}}}\\par\n"
        return "".join("\\trowd\\cellx700 " + "".join(f"\\pard\\intbl {text(c)}\\cell " for c in r) + "\\row\n" for r in b[1])
    pictures = "{\\*\\shppict {\\pict\\pngblip\\bin4 \x01}\\\x7b}}" * doc["images"]
    edges = "".join(f"{{\\{k}r\\pard {text(t)}\\par}}" for k in ("header", "footer") for t in doc[k])
    Path(path).write_bytes(("{\\rtf1\\ansi\\uc1{\\fonttbl{\\f1 Times New Roman;}}{\\info{\\title bo qua}}" + edges + pictures + "".join(map(block, doc["blocks"])) + "}\0").encode("latin-1"))


def ods(path, book):
    import re

    def cell(ref, c):
        f = c.get("formula")
        out = "<table:table-cell"
        if f:
            out += ' table:formula="of:=' + escape(re.sub(r"([A-Z]+\d+)(?::([A-Z]+\d+))?", lambda m: f"[.{m[1]}{':.' + m[2] if m[2] else ''}]", f).replace(",", ";"), {'"': "&quot;"}) + '"'
        v = c["value"]
        if v is None:
            return out + ' office:value-type="float" office:value=""/>'
        if v[0] == "number":
            return out + f' office:value-type="float" office:value="{v[1]!r}"><text:p>{v[1]}</text:p></table:table-cell>'
        return out + f' office:value-type="string"><text:p>{escape(v[1])}</text:p></table:table-cell>'

    def table(s):
        rows = {}
        for ref, c in s["cells"].items():
            m = re.match(r"([A-Z]+)(\d+)", ref)
            rows.setdefault(int(m[2]), {})[ord(m[1]) - 64] = (ref, c)
        body = ""
        for r in range(1, max(rows, default=0) + 1):
            cells = ""
            for k in range(1, 7):
                item = rows.get(r, {}).get(k)
                merged = next((m for m in s["merged"] if item and m.startswith(item[0] + ":")), None)
                one = cell(*item) if item else "<table:table-cell/>"
                cells += one.replace("<table:table-cell", '<table:table-cell table:number-columns-spanned="6"', 1) if merged else one
            body += f"<table:table-row>{cells}</table:table-row>"
        chart = '<table:shapes><draw:frame><draw:object xlink:href="./Object 1"/></draw:frame></table:shapes>' * s["charts"]
        return f'<table:table table:name="{escape(s["name"])}">{chart}{body}</table:table>'
    split = "".join(f'<config:config-item-map-entry config:name="{escape(s["name"])}"><config:config-item config:name="VerticalSplitMode">2</config:config-item>'
                    f'<config:config-item config:name="VerticalSplitPosition">{int(s["freeze"][1:]) - 1}</config:config-item></config:config-item-map-entry>' for s in book["sheets"] if s["freeze"])
    pack(path, {"content.xml": f"<office:document-content {ODF}><office:body><office:spreadsheet>{''.join(map(table, book['sheets']))}</office:spreadsheet></office:body></office:document-content>",
                "settings.xml": f"<office:document-settings {ODF}>{split}</office:document-settings>", "Object 1/content.xml": "<x/>"})


def odp(path, show):
    pages = "".join("<draw:page>" + "".join(f"<draw:frame><draw:text-box><text:p>{escape(t)}</text:p></draw:text-box></draw:frame>" for t in s) + "</draw:page>" for s in show["slides"])
    pack(path, {"content.xml": f"<office:document-content {ODF}><office:body><office:presentation>{pages}</office:presentation></office:body></office:document-content>"})


def pdf(path, pages, images=0):
    """PDF tối thiểu, chữ Unicode qua bảng ToUnicode, không nhúng phông. Dòng dài được ngắt, vì bộ đọc bỏ chữ nằm ngoài trang."""
    pages = [[part for line in p for part in textwrap.wrap(line, 105)] for p in pages]
    chars = sorted({c for p in pages for line in p for c in line})
    code = {c: i + 1 for i, c in enumerate(chars)}
    maps = "\n".join(f"<{i:04x}> <{c.encode('utf-16-be').hex()}>" for c, i in code.items())
    cmap = ("/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapType 2 def 1 begincodespacerange <0000> <ffff> endcodespacerange\n"
            + "".join(f"{len(part)} beginbfchar\n" + "\n".join(part) + "\nendbfchar\n" for part in [maps.split("\n")[i:i + 100] for i in range(0, len(chars), 100)])
            + "endcmap end end")
    objects = ["<</Type/Catalog/Pages 2 0 R>>", f"<</Type/Pages/Count {len(pages)}/Kids[{' '.join(f'{7 + 2 * i} 0 R' for i in range(len(pages)))}]>>",
               "<</Type/Font/Subtype/Type0/BaseFont/Thu/Encoding/Identity-H/DescendantFonts[4 0 R]/ToUnicode 6 0 R>>",
               "<</Type/Font/Subtype/CIDFontType2/BaseFont/Thu/CIDSystemInfo<</Registry(Adobe)/Ordering(Identity)/Supplement 0>>/DW 500/FontDescriptor 5 0 R>>",
               "<</Type/FontDescriptor/FontName/Thu/Flags 4/FontBBox[0 -200 1000 800]/ItalicAngle 0/Ascent 800/Descent -200/CapHeight 700/StemV 80>>",
               f"<</Length {len(cmap)}>>\nstream\n{cmap}\nendstream"]
    for i, lines in enumerate(pages):
        body = "BT /F1 9 Tf 12 TL 40 800 Td " + " ".join(f"<{''.join(f'{code[c]:04x}' for c in line)}> Tj T*" for line in lines) + " ET"
        objects += [f"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Resources<</Font<</F1 3 0 R>>>>/Contents {8 + 2 * i} 0 R>>", f"<</Length {len(body)}>>\nstream\n{body}\nendstream"]
    objects += ["<</Type/XObject/Subtype/Image/Width 1/Height 1/ColorSpace/DeviceGray/BitsPerComponent 8/Length 1>>\nstream\n0\nendstream"] * images
    out, places = b"%PDF-1.7\n", []
    for i, o in enumerate(objects, 1):
        places.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode("latin-1")
    start = len(out)
    out += (f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n" + "".join(f"{p:010d} 00000 n \n" for p in places)
            + f"trailer\n<</Size {len(objects) + 1}/Root 1 0 R>>\nstartxref\n{start}\n%%EOF\n").encode("latin-1")
    Path(path).write_bytes(out)
