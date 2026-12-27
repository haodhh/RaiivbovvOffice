# SPDX-License-Identifier: AGPL-3.0-only
"""Gói OOXML viết tay, giống nhau từng byte trên mọi máy: không nén, giờ cố định, thứ tự cố định. Kèm ảnh, âm thanh, chủ đề, biểu đồ."""
import base64
import io
import posixpath
import struct
import zipfile
import zlib
from xml.sax.saxutils import escape

HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
O = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"
C = "http://schemas.openxmlformats.org/drawingml/2006/chart"
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
OFFICE = "application/vnd.openxmlformats-officedocument."
WHEN = "2026-12-27T02:00:00Z"
PLAIN = {"png": "image/png", "jpeg": "image/jpeg", "gif": "image/gif", "wav": "audio/wav", "avi": "video/avi", "vml": OFFICE + "vmlDrawing", "bin": OFFICE + "oleObject",
         "xlsx": OFFICE + "spreadsheetml.sheet", "rels": "application/vnd.openxmlformats-package.relationships+xml", "xml": "application/xml"}


def esc(text):
    return escape(str(text), {'"': "&quot;"})


class Package:
    def __init__(self, main, ctype, title, lang, app, author="Nguyễn Văn An"):
        self.files, self.types, self.rels = {}, {}, {}
        self.main, self.main_type = main, ctype
        self.link("", "officeDocument", main)
        core = "http://schemas.openxmlformats.org/package/2006/"
        self.put("docProps/core.xml", f'{HEAD}<cp:coreProperties xmlns:cp="{core}metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
                 f'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><dc:title>{esc(title)}</dc:title><dc:creator>{esc(author)}</dc:creator><cp:lastModifiedBy>{esc(author)}</cp:lastModifiedBy>'
                 f'<dcterms:created xsi:type="dcterms:W3CDTF">{WHEN}</dcterms:created><dcterms:modified xsi:type="dcterms:W3CDTF">{WHEN}</dcterms:modified><dc:language>{lang}</dc:language></cp:coreProperties>',
                 "application/vnd.openxmlformats-package.core-properties+xml")
        self.put("docProps/app.xml", f'{HEAD}<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"><Application>{app}</Application><AppVersion>16.0000</AppVersion></Properties>', OFFICE + "extended-properties+xml")
        self.link("", PKG + "/metadata/core-properties", "docProps/core.xml")
        self.link("", "extended-properties", "docProps/app.xml")

    def put(self, name, data, ctype=None):
        if name in self.files:
            raise ValueError(f"trùng tên {name}")
        self.files[name] = data.encode("utf-8") if isinstance(data, str) else data
        if ctype:
            self.types[name] = ctype
        return name

    def link(self, owner, kind, target, external=False, uri=False):
        """Thêm liên kết từ owner tới target, trả về mã rId. uri: target là địa chỉ, không phải tệp trong gói."""
        rows = self.rels.setdefault(owner, [])
        if not external and not uri:
            target = posixpath.relpath(target, posixpath.dirname(owner) or ".")
        rows.append((f"rId{len(rows) + 1}", kind if "://" in kind else f"{O}/{kind}", target, external))
        return rows[-1][0]

    def bytes(self):
        names = dict(self.files)
        if self.main not in self.types:
            self.types[self.main] = self.main_type
        for owner, rows in self.rels.items():
            folder, base = posixpath.split(owner)
            body = "".join(f'<Relationship Id="{i}" Type="{k}" Target="{esc(t)}"{" TargetMode=%sExternal%s" % (chr(34), chr(34)) if e else ""}/>' for i, k, t, e in rows)
            names[posixpath.join(folder, "_rels", base + ".rels")] = f'{HEAD}<Relationships xmlns="{PKG}">{body}</Relationships>'.encode("utf-8")
        used = {n.rsplit(".", 1)[-1] for n in names if n not in self.types} | {"rels", "xml"}
        types = "".join(f'<Default Extension="{e}" ContentType="{PLAIN[e]}"/>' for e in sorted(used)) + "".join(f'<Override PartName="/{n}" ContentType="{t}"/>' for n, t in sorted(self.types.items()))
        first = {"[Content_Types].xml": f'{HEAD}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">{types}</Types>'.encode("utf-8")}
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:
            for name, data in (first | dict(sorted(names.items()))).items():
                info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
                info.create_system, info.external_attr = 0, 0
                z.writestr(info, data)
        return out.getvalue()


def store(data):
    """Luồng zlib không nén: zlib của mỗi máy nén ra một kiểu, còn cách này thì luôn giống nhau."""
    out = bytearray(b"\x78\x01")
    for i in range(0, max(len(data), 1), 65535):
        part = data[i:i + 65535]
        out += bytes([i + 65535 >= len(data)]) + struct.pack("<HH", len(part), len(part) ^ 0xFFFF) + part
    return bytes(out + struct.pack(">I", zlib.adler32(data)))


def png(w, h, pixel):
    """pixel(x, y) trả về (đỏ, lục, lam)."""
    raw = b"".join(b"\0" + bytes(v for x in range(w) for v in pixel(x, y)) for y in range(h))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", store(raw)) + chunk(b"IEND", b"")


def logo():
    return png(120, 60, lambda x, y: (255, 185, 77) if (x - 30) ** 2 + (y - 30) ** 2 < 400 else (255, 255, 255) if 60 < x < 110 and y % 14 < 7 and 8 < y < 52 else (11, 122, 102))


def photo(tone=0):
    """Ảnh thẻ vẽ bằng công thức: nền xanh, mặt, vai."""
    def pixel(x, y):
        if (x - 45) ** 2 / 400 + (y - 48) ** 2 / 676 < 1:
            return (236 - tone, 196 - tone, 160)
        if (x - 45) ** 2 / 1600 + (y - 118) ** 2 / 1400 < 1:
            return (40, 60 + tone, 90)
        return (150, 190, 225)
    return png(90, 120, pixel)


def stamp():
    def pixel(x, y):
        d = (x - 50) ** 2 + (y - 50) ** 2
        return (200, 20, 30) if 1900 < d < 2304 or 1300 < d < 1420 or (d < 400 and (x + y) % 9 < 4) else (255, 255, 255)
    return png(100, 100, pixel)


# Ảnh JPEG 48x32, tạo một lần bằng Pillow rồi giữ nguyên
JPEG = base64.b64decode("/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAA0JCgsKCA0LCgsODg0PEyAVExISEyccHhcgLikxMC4pLSwzOko+MzZGNywtQFdBRkxOUlNSMj5aYVpQYEpRUk//2wBDAQ4ODhMREyYVFSZPNS01T09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT0//wAARCAAgADADASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwCmqVaVKlVKaqVo5/VvO551OdyJUq2qVIqUipWTn9W87ndTnciVKtqlSKlNVKyc/q3nc7qc7lJUq2qVIqU1Upuf1bzufMU53I1SrapUipTVSsnP6t53O2nO5GqVaVKlVKaqVk5/VvO53U53P//Z")


def wav(seconds=1):
    """Tiếng bíp vuông 440 Hz, 8 kHz, 8 bit."""
    data = bytes(160 if (i * 880 // 8000) % 2 else 96 for i in range(8000 * seconds))
    return b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, 8000, 8000, 1, 8) + b"data" + struct.pack("<I", len(data)) + data


def avi(w=64, h=48, frames=10):
    """Video không nén 5 hình một giây: một vạch chạy ngang."""
    step = (w * 3 + 3) & ~3
    size = step * h

    def chunk(kind, data):
        return kind + struct.pack("<I", len(data)) + data + b"\0" * (len(data) & 1)

    def group(kind, data):
        return chunk(b"LIST", kind + data)
    head = struct.pack("<14I", 200000, size * 5, 0, 0x10, frames, 0, 1, size, w, h, 0, 0, 0, 0)
    stream = b"vidsDIB " + struct.pack("<IHHIIIIIIIIhhhh", 0, 0, 0, 0, 1, 5, 0, frames, size, 0xFFFFFFFF, 0, 0, 0, w, h)
    form = struct.pack("<IiiHHIIiiII", 40, w, h, 1, 24, 0, size, 0, 0, 0, 0)
    pictures = [b"".join((b"\x66\x7a\x0b" if x // 6 != f else b"\x4d\xb9\xff") for x in range(w)).ljust(step, b"\0") * h for f in range(frames)]
    index = b"".join(b"00db" + struct.pack("<III", 0x10, 4 + i * (size + 8), size) for i in range(frames))
    body = b"AVI " + group(b"hdrl", chunk(b"avih", head) + group(b"strl", chunk(b"strh", stream) + chunk(b"strf", form))) + group(b"movi", b"".join(chunk(b"00db", p) for p in pictures)) + chunk(b"idx1", index)
    return b"RIFF" + struct.pack("<I", len(body)) + body


def theme(name="Raii", major="Arial", minor="Arial", colors=()):
    base = dict([("dk1", "12332D"), ("lt1", "FFFFFF"), ("dk2", "09483E"), ("lt2", "EAF6F2"), ("accent1", "0B7A66"), ("accent2", "FFB94D"), ("accent3", "2FA38C"), ("accent4", "446995"), ("accent5", "B75B44"), ("accent6", "444796"), ("hlink", "0563C1"), ("folHlink", "954F72")]) | dict(colors)
    scheme = "".join(f'<a:{k}><a:srgbClr val="{v}"/></a:{k}>' for k, v in base.items())
    fill, font = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>', lambda f: f'<a:latin typeface="{f}"/><a:ea typeface=""/><a:cs typeface=""/>'
    return (f'{HEAD}<a:theme xmlns:a="{A}" name="{name}"><a:themeElements><a:clrScheme name="{name}">{scheme}</a:clrScheme><a:fontScheme name="{name}"><a:majorFont>{font(major)}</a:majorFont><a:minorFont>{font(minor)}</a:minorFont></a:fontScheme>'
            f'<a:fmtScheme name="{name}"><a:fillStyleLst>{fill * 3}</a:fillStyleLst><a:lnStyleLst>{(f"<a:ln w={chr(34)}9525{chr(34)}>{fill}<a:prstDash val={chr(34)}solid{chr(34)}/></a:ln>") * 3}</a:lnStyleLst>'
            f'<a:effectStyleLst>{"<a:effectStyle><a:effectLst/></a:effectStyle>" * 3}</a:effectStyleLst><a:bgFillStyleLst>{fill * 3}</a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>')


def places(cats, series, refs=None):
    """(vùng nhãn, [vùng tên], [vùng giá trị]); mặc định là trang Sheet1 của bảng tính nhúng."""
    n = len(cats) + 1
    return refs or (f"Sheet1!$A$2:$A${n}", [f"Sheet1!${chr(66 + k)}$1" for k in range(len(series))], [f"Sheet1!${chr(66 + k)}$2:${chr(66 + k)}${n}" for k in range(len(series))])


def chart(kind, title, cats, series, refs=None, second=(), fmt="General"):
    """XML của một biểu đồ. kind: bar, line, pie, area. series: [(tên, [giá trị])]. refs: (vùng nhãn, [vùng tên], [vùng giá trị]). second: số thứ tự các chuỗi vẽ đường ở trục phụ."""
    def cache(tag, values, ref, number):
        inner = "".join(f'<c:pt idx="{i}"><c:v>{esc(v)}</c:v></c:pt>' for i, v in enumerate(values))
        kind_ref, kind_cache = ("numRef", "numCache") if number else ("strRef", "strCache")
        code = f"<c:formatCode>{esc(fmt)}</c:formatCode>" if number else ""
        return f'<c:{tag}><c:{kind_ref}><c:f>{esc(ref)}</c:f><c:{kind_cache}>{code}<c:ptCount val="{len(values)}"/>{inner}</c:{kind_cache}></c:{kind_ref}></c:{tag}>'

    def one(i):
        name, values = series[i]
        ref = places(cats, series, refs)
        text = f'<c:tx><c:strRef><c:f>{esc(ref[1][i])}</c:f><c:strCache><c:ptCount val="1"/><c:pt idx="0"><c:v>{esc(name)}</c:v></c:pt></c:strCache></c:strRef></c:tx>'
        return f'<c:ser><c:idx val="{i}"/><c:order val="{i}"/>{text}{cache("cat", cats, ref[0], False)}{cache("val", values, ref[2][i], True)}</c:ser>'
    first = [i for i in range(len(series)) if i not in second]
    axes = '<c:axId val="111"/><c:axId val="112"/>'
    vary = '<c:varyColors val="0"/>'
    body = {"bar": f'<c:barChart><c:barDir val="col"/><c:grouping val="clustered"/>{vary}{"".join(map(one, first))}<c:gapWidth val="80"/>{axes}</c:barChart>',
            "line": f'<c:lineChart><c:grouping val="standard"/>{vary}{"".join(map(one, first))}<c:marker val="1"/>{axes}</c:lineChart>',
            "area": f'<c:areaChart><c:grouping val="standard"/>{vary}{"".join(map(one, first))}{axes}</c:areaChart>',
            "pie": f'<c:pieChart><c:varyColors val="1"/>{"".join(map(one, first))}<c:firstSliceAng val="0"/></c:pieChart>'}[kind]

    def axis(tag, i, cross, pos, more="", delete=0):
        return f'<c:{tag}><c:axId val="{i}"/><c:scaling><c:orientation val="minMax"/></c:scaling><c:delete val="{delete}"/><c:axPos val="{pos}"/>{more}<c:crossAx val="{cross}"/></c:{tag}>'
    number = f'<c:numFmt formatCode="{esc(fmt)}" sourceLinked="0"/><c:majorTickMark val="out"/><c:minorTickMark val="none"/><c:tickLblPos val="nextTo"/>'
    sides = "" if kind == "pie" else axis("catAx", 111, 112, "b") + axis("valAx", 112, 111, "l", "<c:majorGridlines/>" + number)
    if second:
        body += f'<c:lineChart><c:grouping val="standard"/>{vary}{"".join(map(one, second))}<c:marker val="1"/><c:axId val="113"/><c:axId val="114"/></c:lineChart>'
        sides += axis("catAx", 113, 114, "b", delete=1) + axis("valAx", 114, 113, "r", number).replace('<c:crossAx val="113"/>', '<c:crossAx val="113"/><c:crosses val="max"/>')
    head = f'<c:title><c:tx><c:rich><a:bodyPr/><a:p><a:r><a:rPr lang="vi-VN"/><a:t>{esc(title)}</a:t></a:r></a:p></c:rich></c:tx><c:overlay val="0"/></c:title>'
    return (f'{HEAD}<c:chartSpace xmlns:c="{C}" xmlns:a="{A}" xmlns:r="{O}"><c:roundedCorners val="0"/><c:chart>{head}<c:autoTitleDeleted val="0"/><c:plotArea><c:layout/>{body}{sides}</c:plotArea>'
            '<c:legend><c:legendPos val="b"/><c:overlay val="0"/></c:legend><c:plotVisOnly val="1"/><c:dispBlanksAs val="gap"/></c:chart>%s</c:chartSpace>')


def chart_answer(kind, title, cats, series, refs=None, second=()):
    out = [[{"bar": "barChart", "line": "lineChart", "pie": "pieChart", "area": "areaChart"}[kind], [series[i][0] for i in range(len(series)) if i not in second]]]
    if second:
        out.append(["lineChart", [series[i][0] for i in second]])
    return {"title": title, "plots": out, "values": {name: [float(v) for v in values] for name, values in series}, "refs": {name: ref for (name, _), ref in zip(series, places(cats, series, refs)[2])}}
