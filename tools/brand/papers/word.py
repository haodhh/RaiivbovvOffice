# SPDX-License-Identifier: AGPL-3.0-only
"""Trình dựng DOCX. Mỗi lệnh thêm đối tượng cũng ghi luôn đáp án vào keep, theo điều nó định đưa vào."""
import re

from .ooxml import A, HEAD, MC, OFFICE, PIC, Package, chart, chart_answer, esc, theme

WML = OFFICE + "wordprocessingml."
NS = (f'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
      f'xmlns:a="{A}" xmlns:pic="{PIC}" xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:w10="urn:schemas-microsoft-com:office:word" '
      f'xmlns:mc="{MC}" xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" xmlns:w15="http://schemas.microsoft.com/office/word/2012/wordml" mc:Ignorable="w14 w15"')
DATE = 'w:date="2026-12-27T02:00:00Z"'
FORMATS = {"decimal": "decimal", "a": "lowerLetter", "I": "upperRoman", "i": "lowerRoman", "bullet": "bullet"}


def tw(mm):
    return round(mm * 1440 / 25.4)


def emu(mm):
    return round(mm * 36000)


def flat(text):
    return re.sub(r"\s+", " ", text).strip()


class R(str):
    """Đoạn XML đã viết sẵn, kèm chữ mà người đọc thấy."""
    text = ""

    def __new__(cls, xml, text=""):
        self = super().__new__(cls, xml)
        self.text = text
        return self


def props(b=0, i=0, u=0, strike=0, color="", size=0, font="", lang="", style="", pos="", mark="", caps=0, theme_font=""):
    out = f'<w:rStyle w:val="{style}"/>' if style else ""
    out += f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="{font}" w:cs="{font}"/>' if font else f'<w:rFonts w:asciiTheme="{theme_font}HAnsi" w:hAnsiTheme="{theme_font}HAnsi" w:cstheme="{theme_font}Bidi"/>' if theme_font else ""
    out += "<w:b/><w:bCs/>" * b + "<w:i/><w:iCs/>" * i + "<w:caps/>" * caps + "<w:strike/>" * strike
    out += (f'<w:color w:val="{color}"/>' if color else "") + (f'<w:sz w:val="{round(size * 2)}"/><w:szCs w:val="{round(size * 2)}"/>' if size else "")
    out += (f'<w:highlight w:val="{mark}"/>' if mark else "") + '<w:u w:val="single"/>' * u + (f'<w:vertAlign w:val="{pos}"/>' if pos else "") + (f'<w:lang w:val="{lang}"/>' if lang else "")
    return f"<w:rPr>{out}</w:rPr>" if out else ""


def words(text, tag="t"):
    return "".join("<w:tab/>" if t == "\t" else "<w:br/>" if t == "\n" else f'<w:{tag} xml:space="preserve">{esc(t)}</w:{tag}>' for t in re.split(r"([\t\n])", text) if t)


def run(text, **how):
    return R(f"<w:r>{props(**how)}{words(text)}</w:r>", text)


def bold(text, **how):
    return run(text, b=1, **how)


def as_run(part):
    return part if isinstance(part, R) else run(part)


def field(code, shown, **how):
    p = props(**how)
    return R(f'<w:r>{p}<w:fldChar w:fldCharType="begin"/></w:r><w:r>{p}<w:instrText xml:space="preserve"> {esc(code)} </w:instrText></w:r><w:r>{p}<w:fldChar w:fldCharType="separate"/></w:r><w:r>{p}{words(shown)}</w:r><w:r>{p}<w:fldChar w:fldCharType="end"/></w:r>', shown)


class Cell:
    def __init__(self, *runs, span=1, down=1, fill="", align="", b=0, turn="", valign="", nested=""):
        self.runs = [bold(r) if b and not isinstance(r, R) else as_run(r) for r in runs]
        self.span, self.down, self.fill, self.align, self.turn, self.valign, self.nested = span, down, fill, align, turn, valign, nested
        self.text = "".join(r.text for r in self.runs)


def para(*runs, style="", align="", num=None, left=0, right=0, first=0, tabs=(), before=None, after=None, line=None, keep=0, new_page=0, border="", shade="", frame="", level=None, sect="", edges=()):
    runs = [as_run(r) for r in runs]
    p = (f'<w:pStyle w:val="{style}"/>' if style else "") + "<w:keepNext/>" * keep + "<w:pageBreakBefore/>" * new_page + frame
    p += f'<w:numPr><w:ilvl w:val="{num[1]}"/><w:numId w:val="{num[0]}"/></w:numPr>' if num else ""
    p += "<w:pBdr>" + "".join(f'<w:{s} w:val="single" w:sz="8" w:space="4" w:color="{border}"/>' for s in ("top", "left", "bottom", "right")) + "</w:pBdr>" if border else ""
    p += "<w:pBdr>" + "".join(f'<w:{s} w:val="{kind}" w:sz="{size}" w:space="1" w:color="auto"/>' for s, kind, size in edges) + "</w:pBdr>" if edges else ""
    p += f'<w:shd w:val="clear" w:color="auto" w:fill="{shade}"/>' if shade else ""
    p += "<w:tabs>" + "".join(f'<w:tab w:val="{kind}"{f" w:leader={chr(34)}{lead}{chr(34)}" if lead else ""} w:pos="{tw(at)}"/>' for at, kind, lead in tabs) + "</w:tabs>" if tabs else ""
    if before is not None or after is not None or line is not None:
        p += "<w:spacing" + (f' w:before="{round(before * 20)}"' if before is not None else "") + (f' w:after="{round(after * 20)}"' if after is not None else "") + (f' w:line="{round(line * 240)}" w:lineRule="auto"' if line is not None else "") + "/>"
    if left or right or first:
        p += "<w:ind" + (f' w:left="{tw(left)}"' if left else "") + (f' w:right="{tw(right)}"' if right else "") + (f' w:firstLine="{tw(first)}"' if first > 0 else f' w:hanging="{tw(-first)}"' if first < 0 else "") + "/>"
    p += (f'<w:jc w:val="{align}"/>' if align else "") + (f'<w:outlineLvl w:val="{level}"/>' if level is not None else "") + sect
    return R(f'<w:p>{f"<w:pPr>{p}</w:pPr>" if p else ""}{"".join(runs)}</w:p>', "".join(r.text for r in runs))


class Doc:
    def __init__(self, title, lang="vi-VN", font="Times New Roman", size=13, after=6, line=1.0, first_line=0, minor=None):
        self.pkg = Package("word/document.xml", WML + "document.main+xml", title, lang, "Microsoft Office Word")
        self.lang, self.body, self.lists, self.notes, self.comments, self.replies, self.settings, self.n = lang, [], [], {"footnote": [], "endnote": []}, [], {}, [], 0
        self.keep = {"text": [], "sections": []}
        self.page = dict(w=210, h=297, margins=(20, 20, 20, 30), cols=1, heads={}, title=0, start=None, kind="", borders=0, fmt="")
        base = props(font=font, size=size) if not minor else props(theme_font="minor", size=size)
        base = base.replace("</w:rPr>", f'<w:lang w:val="{lang}" w:eastAsia="{lang}" w:bidi="ar-SA"/></w:rPr>')
        self.styles = [f'<w:docDefaults><w:rPrDefault>{base}</w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="{round(after * 20)}" w:line="{round(line * 240)}" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>',
                       '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style><w:style w:type="character" w:default="1" w:styleId="DefaultParagraphFont"><w:name w:val="Default Paragraph Font"/></w:style>'
                       '<w:style w:type="table" w:default="1" w:styleId="TableNormal"><w:name w:val="Normal Table"/><w:tblPr><w:tblInd w:w="0" w:type="dxa"/><w:tblCellMar><w:top w:w="0" w:type="dxa"/><w:left w:w="108" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/><w:right w:w="108" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style>']
        self.style("TableGrid", "Table Grid", "TableNormal", kind="table", more="<w:tblPr><w:tblBorders>" + "".join(f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="auto"/>' for s in ("top", "left", "bottom", "right", "insideH", "insideV")) + "</w:tblBorders></w:tblPr>")
        self.pkg.put("word/theme/theme1.xml", theme(minor=minor or font, major=minor or font), OFFICE + "theme+xml")
        self.pkg.link("word/document.xml", "theme", "word/theme/theme1.xml")

    def style(self, i, name, based="Normal", ppr="", rpr="", kind="paragraph", more="", following=""):
        self.styles.append(f'<w:style w:type="{kind}" w:styleId="{i}"><w:name w:val="{name}"/><w:basedOn w:val="{based}"/>{f"<w:next w:val={chr(34)}{following}{chr(34)}/>" if following else ""}<w:qFormat/>{f"<w:pPr>{ppr}</w:pPr>" if ppr else ""}{rpr}{more}</w:style>')

    def headings(self, sizes=(16, 14, 13), color=""):
        for k, size in enumerate(sizes, 1):
            self.style(f"Heading{k}", f"heading {k}", ppr=f'<w:keepNext/><w:spacing w:before="240" w:after="120"/><w:outlineLvl w:val="{k - 1}"/>', rpr=props(b=1, size=size, color=color), following="Normal")

    def add(self, item):
        self.body.append(item)
        self.keep["text"].append(flat(item.text))
        return item

    def p(self, *runs, **how):
        return self.add(para(*runs, **how))

    def h(self, level, text, **how):
        return self.p(text, style=f"Heading{level}", **how)

    def note(self, key, value):
        self.keep.setdefault(key, []).append(value)

    def next(self):
        self.n += 1
        return self.n

    # Bảng
    def table_xml(self, rows, widths, style="TableGrid", head=0, align=(), borders=True, height=0, place=""):
        """Trả về (xml, chữ từng hàng, ô gộp). Ô nằm dưới một ô gộp dọc viết là None."""
        texts, joined, out = [], [], ""
        for r, row in enumerate(rows):
            col, cells, line = 0, "", []
            for cell in row:
                above = None
                if cell is None:
                    above = next(c for q in range(r - 1, -1, -1) for c, at in self._at(rows[q]) if c is not None and at == col)
                    cell = Cell("", span=above.span)
                elif not isinstance(cell, Cell):
                    cell = Cell(cell, b=r < head)
                w = sum(widths[col:col + cell.span])
                tc = f'<w:tcW w:w="{tw(w)}" w:type="dxa"/>' + (f'<w:gridSpan w:val="{cell.span}"/>' if cell.span > 1 else "") + ("<w:vMerge/>" if above else '<w:vMerge w:val="restart"/>' if cell.down > 1 else "")
                tc += (f'<w:shd w:val="clear" w:color="auto" w:fill="{cell.fill}"/>' if cell.fill else "") + (f'<w:textDirection w:val="{cell.turn}"/>' if cell.turn else "") + (f'<w:vAlign w:val="{cell.valign}"/>' if cell.valign else "")
                how = cell.align or (align[col] if col < len(align) and r >= head else "center" if r < head else "")
                cells += f'<w:tc><w:tcPr>{tc}</w:tcPr>{cell.nested}{para(*cell.runs, align=how, after=0) if cell.runs else para("", after=0)}</w:tc>'
                line.append(flat(cell.text))
                if cell.span > 1 or cell.down > 1:
                    joined.append([r, col, cell.span, cell.down])
                col += cell.span
            tr = '<w:cantSplit/>' + (f'<w:trHeight w:val="{tw(height)}"/>' if height else "") + ("<w:tblHeader/>" if r < head else "")
            out += f"<w:tr><w:trPr>{tr}</w:trPr>{cells}</w:tr>"
            texts.append(line)
        sides = ("top", "left", "bottom", "right", "insideH", "insideV")      # borders: True theo kiểu bảng, False không viền, hoặc (kiểu viền ngoài, kiểu viền trong)
        kinds = borders if isinstance(borders, tuple) else ("nil", "nil")
        none = "" if borders is True else "<w:tblBorders>" + "".join(f'<w:{s} w:val="{k}"' + (' w:sz="6" w:space="0" w:color="auto"' if k != "nil" else "") + "/>" for s in sides for k in [kinds[s.startswith("inside")]]) + "</w:tblBorders>"
        xml = (f'<w:tbl><w:tblPr><w:tblStyle w:val="{style}"/>{place}<w:tblW w:w="{tw(sum(widths))}" w:type="dxa"/>{none}<w:tblLayout w:type="fixed"/><w:tblLook w:val="04A0" w:firstRow="1" w:lastRow="0" w:firstColumn="1" w:lastColumn="0" w:noHBand="0" w:noVBand="1"/></w:tblPr>'
               f'<w:tblGrid>{"".join(f"<w:gridCol w:w={chr(34)}{tw(w)}{chr(34)}/>" for w in widths)}</w:tblGrid>{out}</w:tbl>')
        return xml, texts, joined

    @staticmethod
    def _at(row):
        col = 0
        for cell in row:
            yield cell, col
            col += cell.span if isinstance(cell, Cell) else 1

    def table(self, rows, widths, **how):
        xml, texts, joined = self.table_xml(rows, widths, **how)
        self.body.append(xml)
        self.keep["text"].append(texts)
        if joined:
            self.note("merged", joined)
        return xml

    # Danh sách đánh số
    def list(self, *levels):
        """levels: (kiểu, mẫu chữ, lề trái mm, phần thụt mm). Trả về mã danh sách."""
        self.lists.append("".join(f'<w:lvl w:ilvl="{i}"><w:start w:val="1"/><w:numFmt w:val="{FORMATS[k]}"/><w:lvlText w:val="{esc(t)}"/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="{tw(left)}" w:hanging="{tw(hang)}"/></w:pPr>{props(font="Symbol") if k == "bullet" else ""}</w:lvl>' for i, (k, t, left, hang) in enumerate(levels)))
        return len(self.lists)

    # Nhận xét, sửa đổi, chú thích
    def comment(self, on, author, text, replies=()):
        i = len(self.comments)
        self.comments.append((author, text, None))
        self.note("comments", [author, text, on])
        ids = [i]
        for who, what in replies:
            self.comments.append((who, what, i))
            self.keep["comments"].append([who, what, on])
            ids.append(len(self.comments) - 1)
        marks = "".join(f'<w:commentRangeStart w:id="{k}"/>' for k in ids), "".join(f'<w:commentRangeEnd w:id="{k}"/><w:r><w:commentReference w:id="{k}"/></w:r>' for k in ids)
        return R(marks[0] + run(on) + marks[1], on)

    def ins(self, text, author="Trần Thị Bình", **how):
        self.note("inserted", [author, text])
        return R(f'<w:ins w:id="{900 + self.next()}" w:author="{author}" {DATE}>{run(text, **how)}</w:ins>', text)

    def gone(self, text, author="Trần Thị Bình"):
        self.note("deleted", [author, text])
        return R(f'<w:del w:id="{900 + self.next()}" w:author="{author}" {DATE}><w:r>{words(text, "delText")}</w:r></w:del>')

    def foot(self, text, kind="footnote"):
        self.notes[kind].append(text)
        self.note(kind + "s", text)
        return R(f'<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:{kind}Reference w:id="{len(self.notes[kind]) + 1}"/></w:r>')

    # Liên kết, dấu trang, trường
    def web(self, text, url):
        self.note("links", [text, url])
        return R(f'<w:hyperlink r:id="{self.pkg.link("word/document.xml", "hyperlink", url, external=True)}">{run(text, color="0563C1", u=1)}</w:hyperlink>', text)

    def jump(self, text, name):
        self.note("links", [text, "#" + name])
        return R(f'<w:hyperlink w:anchor="{name}">{run(text, color="0563C1", u=1)}</w:hyperlink>', text)

    def mark(self, name, text):
        self.note("bookmarks", name)
        i = 500 + self.next()
        return R(f'<w:bookmarkStart w:id="{i}" w:name="{name}"/>{as_run(text)}<w:bookmarkEnd w:id="{i}"/>', text)

    def field(self, code, shown, **how):
        self.note("fields", code)
        return field(code, shown, **how)

    # Hình
    def picture(self, data, ext, w, h, alt="", wrap="", at=(0, 0), crop=None, owner="word/document.xml", record=True):
        n = self.next()
        name = self.pkg.put(f"word/media/image{n}.{ext}", data)
        if record:
            self.note("images", [round(w), round(h), "anchor" if wrap else "inline", wrap])
            if alt:
                self.note("alts", alt)
        cut = f'<a:srcRect l="{crop[0] * 1000}" t="{crop[1] * 1000}" r="{crop[2] * 1000}" b="{crop[3] * 1000}"/>' if crop else ""
        pic = (f'<wp:docPr id="{n}" name="Ảnh {n}" descr="{esc(alt)}"/><wp:cNvGraphicFramePr/><a:graphic><a:graphicData uri="{PIC}"><pic:pic><pic:nvPicPr><pic:cNvPr id="{n}" name="image{n}.{ext}"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="{self.pkg.link(owner, "image", name)}"/>{cut}'
               f'<a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{emu(w)}" cy="{emu(h)}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>')
        return R(f'<w:r><w:drawing>{self.anchor(pic, w, h, wrap, at)}</w:drawing></w:r>')

    @staticmethod
    def anchor(inner, w, h, wrap, at):
        size = f'<wp:extent cx="{emu(w)}" cy="{emu(h)}"/><wp:effectExtent l="0" t="0" r="0" b="0"/>'
        if not wrap:
            return f'<wp:inline distT="0" distB="0" distL="0" distR="0">{size}{inner}</wp:inline>'
        around = {"square": '<wp:wrapSquare wrapText="bothSides"/>', "topAndBottom": "<wp:wrapTopAndBottom/>", "behind": "<wp:wrapNone/>", "front": "<wp:wrapNone/>"}[wrap]
        return (f'<wp:anchor distT="0" distB="0" distL="114300" distR="114300" simplePos="0" relativeHeight="251659264" behindDoc="{int(wrap == "behind")}" locked="0" layoutInCell="1" allowOverlap="1"><wp:simplePos x="0" y="0"/>'
                f'<wp:positionH relativeFrom="margin"><wp:posOffset>{emu(at[0])}</wp:posOffset></wp:positionH><wp:positionV relativeFrom="paragraph"><wp:posOffset>{emu(at[1])}</wp:posOffset></wp:positionV>{size}{around}{inner}</wp:anchor>')

    def textbox(self, text, w, h, at=(0, 0), fill="FFF4DD", shape="rect"):
        n = self.next()
        self.note("textboxes", text)
        inside = f'<w:txbxContent>{para(text, align="center", after=0)}</w:txbxContent>'
        box = (f'<wp:docPr id="{n}" name="Hộp chữ {n}"/><wp:cNvGraphicFramePr/><a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"><wps:wsp><wps:cNvSpPr/><wps:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{emu(w)}" cy="{emu(h)}"/></a:xfrm><a:prstGeom prst="{shape}"><a:avLst/></a:prstGeom>'
               f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill><a:ln w="12700"><a:solidFill><a:srgbClr val="0B5A4C"/></a:solidFill></a:ln></wps:spPr><wps:txbx>{inside}</wps:txbx><wps:bodyPr rot="0" vert="horz" wrap="square" anchor="ctr"/></wps:wsp></a:graphicData></a:graphic>')
        old = f'<w:pict><v:rect id="hop{n}" style="position:absolute;margin-left:{at[0] * 2.8346:.1f}pt;margin-top:{at[1] * 2.8346:.1f}pt;width:{w * 2.8346:.1f}pt;height:{h * 2.8346:.1f}pt" fillcolor="#{fill}"><v:textbox>{inside}</v:textbox></v:rect></w:pict>'
        return R(f'<w:r><mc:AlternateContent><mc:Choice Requires="wps"><w:drawing>{self.anchor(box, w, h, "front", at)}</w:drawing></mc:Choice><mc:Fallback>{old}</mc:Fallback></mc:AlternateContent></w:r>')

    def chart(self, w, h, kind, title, cats, series, book, **how):
        n = self.next()
        part = self.pkg.put(f"word/charts/chart{n}.xml", chart(kind, title, cats, series, **how) % '<c:externalData r:id="rId1"><c:autoUpdate val="0"/></c:externalData>', OFFICE + "drawingml.chart+xml")
        self.pkg.link(part, "package", self.pkg.put(f"word/embeddings/chart{n}.xlsx", book))
        self.note("charts", chart_answer(kind, title, cats, series, second=how.get("second", ())))
        inner = f'<wp:docPr id="{n}" name="Biểu đồ {n}"/><wp:cNvGraphicFramePr/><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart"><c:chart xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" r:id="{self.pkg.link("word/document.xml", "chart", part)}"/></a:graphicData></a:graphic>'
        return R(f'<w:r><w:drawing>{self.anchor(inner, w, h, "", (0, 0))}</w:drawing></w:r>')

    def object(self, book, icon, w, h):
        n = self.next()
        self.note("objects", "Excel.Sheet.12")
        picture = self.pkg.link("word/document.xml", "image", self.pkg.put(f"word/media/image{n}.png", icon))
        inside = self.pkg.link("word/document.xml", "package", self.pkg.put(f"word/embeddings/bang{n}.xlsx", book))
        return R(f'<w:r><w:object w:dxaOrig="{tw(w)}" w:dyaOrig="{tw(h)}"><v:shape id="_x0000_i{1025 + n}" style="width:{w * 2.8346:.1f}pt;height:{h * 2.8346:.1f}pt" o:ole=""><v:imagedata r:id="{picture}" o:title=""/></v:shape>'
                 f'<o:OLEObject Type="Embed" ProgID="Excel.Sheet.12" ShapeID="_x0000_i{1025 + n}" DrawAspect="Content" ObjectID="_17000000{n:02}" r:id="{inside}"/></w:object></w:r>')

    # Ô điền
    def control(self, kind, tag, shown, items=(), checked=0):
        self.note("controls", [kind, tag, shown])
        inner = {"text": "<w:text/>", "date": '<w:date w:fullDate="2026-12-27T00:00:00Z"><w:dateFormat w:val="dd/MM/yyyy"/><w:lid w:val="vi-VN"/><w:storeMappedDataAs w:val="dateTime"/><w:calendar w:val="gregorian"/></w:date>',
                 "list": "<w:dropDownList>" + "".join(f'<w:listItem w:displayText="{esc(i)}" w:value="{esc(i)}"/>' for i in items) + "</w:dropDownList>",
                 "check": f'<w14:checkbox><w14:checked w14:val="{checked}"/><w14:checkedState w14:val="2612" w14:font="MS Gothic"/><w14:uncheckedState w14:val="2610" w14:font="MS Gothic"/></w14:checkbox>'}[kind]
        how = dict(font="MS Gothic") if kind == "check" else {}
        return R(f'<w:sdt><w:sdtPr><w:alias w:val="{esc(tag)}"/><w:tag w:val="{esc(tag)}"/><w:id w:val="{7000 + self.next()}"/>{inner}</w:sdtPr><w:sdtContent>{run(shown, **how)}</w:sdtContent></w:sdt>', shown)

    def math(self, xml, text):
        self.note("math", text)
        return R(f"<m:oMath>{xml}</m:oMath>")

    # Đầu trang, chân trang, phần
    def head(self, where, kind, *paras, extra=None):
        """where: header hoặc footer; kind: default, first, even."""
        n = self.next()
        name = f"word/{where}{n}.xml"
        self.pkg.put(name, "", WML + where + "+xml")
        made = [q(name) if callable(q) else q for q in paras]
        tag = "hdr" if where == "header" else "ftr"
        self.pkg.files[name] = f'{HEAD}<w:{tag} {NS}>{"".join(made)}</w:{tag}>'.encode("utf-8")
        self.page["heads"] = {**self.page["heads"], (where, kind): self.pkg.link("word/document.xml", where, name)}
        self.note("heads", [where, kind, [flat(q.text) for q in made]])
        if kind == "even":
            self.settings.append("<w:evenAndOddHeaders/>")

    def watermark(self, text):
        self.note("watermarks", text)
        return R(f'<w:r><w:pict><v:shapetype id="_x0000_t136" coordsize="21600,21600" o:spt="136" adj="10800" path="m@7,l@8,m@5,21600l@6,21600e"><v:formulas><v:f eqn="sum #0 0 10800"/><v:f eqn="prod #0 2 1"/><v:f eqn="sum 21600 0 @1"/><v:f eqn="sum 0 0 @2"/><v:f eqn="sum 21600 0 @3"/><v:f eqn="if @0 @3 0"/><v:f eqn="if @0 21600 @1"/><v:f eqn="if @0 0 @2"/><v:f eqn="if @0 @4 21600"/></v:formulas>'
                 f'<v:path textpathok="t" o:connecttype="rect"/><v:textpath on="t" fitshape="t"/></v:shapetype><v:shape id="PowerPlusWaterMarkObject1" o:spid="_x0000_s2049" type="#_x0000_t136" style="position:absolute;margin-left:0;margin-top:0;width:430pt;height:110pt;rotation:315;z-index:-251658752;mso-position-horizontal:center;mso-position-horizontal-relative:margin;mso-position-vertical:center;mso-position-vertical-relative:margin" fillcolor="silver" stroked="f">'
                 f'<v:fill opacity=".5"/><v:textpath style="font-family:&quot;Times New Roman&quot;;font-size:1pt" string="{esc(text)}"/></v:shape></w:pict></w:r>')

    def section(self):
        """XML của phần hiện tại; ghi đáp án khổ giấy, lề, số cột."""
        g = self.page
        t, r, b, l = g["margins"]
        turned = g["w"] > g["h"]
        self.keep["sections"].append([round(g["w"]), round(g["h"]), "landscape" if turned else "portrait", [round(m) for m in g["margins"]], g["cols"]])
        refs = "".join(f'<w:{w}Reference w:type="{k}" r:id="{i}"/>' for (w, k), i in g["heads"].items())
        edge = '<w:pgBorders w:offsetFrom="page">' + "".join(f'<w:{s} w:val="double" w:sz="6" w:space="24" w:color="0B5A4C"/>' for s in ("top", "left", "bottom", "right")) + "</w:pgBorders>" if g["borders"] else ""
        number = (f' w:fmt="{g["fmt"]}"' if g["fmt"] else "") + (f' w:start="{g["start"]}"' if g["start"] is not None else "")
        number, kind = f"<w:pgNumType{number}/>" if number else "", f'<w:type w:val="{g["kind"]}"/>' if g["kind"] else ""
        return (f'<w:sectPr>{refs}{kind}<w:pgSz w:w="{tw(g["w"])}" w:h="{tw(g["h"])}"{" w:orient=%slandscape%s" % (chr(34), chr(34)) if turned else ""}/>'
                f'<w:pgMar w:top="{tw(t)}" w:right="{tw(r)}" w:bottom="{tw(b)}" w:left="{tw(l)}" w:header="{tw(10)}" w:footer="{tw(10)}" w:gutter="0"/>{edge}{number}<w:cols w:num="{g["cols"]}" w:space="{tw(10)}"/>{"<w:titlePg/>" * g["title"]}</w:sectPr>')

    def end_section(self, **following):
        """Đóng phần hiện tại, phần sau dùng thiết lập mới."""
        self.body.append(para("", after=0, sect=self.section()))
        self.keep["text"].append("")
        self.page = {**self.page, "title": 0, "start": None, "borders": 0, "kind": "", **following}

    def protect(self, kind):
        self.keep["protection"] = kind
        self.settings.append(f'<w:documentProtection w:edit="{kind}" w:enforcement="1"/>')

    def look(self, text, **want):
        """Cách trình bày phải giữ của đoạn bắt đầu bằng text."""
        self.keep.setdefault("look", {})[text] = want

    def bytes(self):
        last = self.section()
        put, link, main = self.pkg.put, self.pkg.link, "word/document.xml"
        put(main, f'{HEAD}<w:document {NS}><w:body>{"".join(self.body)}{last}</w:body></w:document>')
        link(main, "styles", put("word/styles.xml", f'{HEAD}<w:styles {NS}>{"".join(self.styles)}</w:styles>', WML + "styles+xml"))
        if self.lists:
            many = "".join(f'<w:abstractNum w:abstractNumId="{i}"><w:multiLevelType w:val="multilevel"/>{x}</w:abstractNum>' for i, x in enumerate(self.lists))
            link(main, "numbering", put("word/numbering.xml", f'{HEAD}<w:numbering {NS}>{many}{"".join(f"<w:num w:numId={chr(34)}{i + 1}{chr(34)}><w:abstractNumId w:val={chr(34)}{i}{chr(34)}/></w:num>" for i in range(len(self.lists)))}</w:numbering>', WML + "numbering+xml"))
        for kind, rows in self.notes.items():
            if rows:
                special = "".join(f'<w:{kind} w:type="{t}" w:id="{i}"><w:p><w:r><w:{m}/></w:r></w:p></w:{kind}>' for i, (t, m) in enumerate((("separator", "separator"), ("continuationSeparator", "continuationSeparator"))))
                body = "".join(f'<w:{kind} w:id="{i}"><w:p><w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:{kind}Ref/></w:r>{run(" " + t, size=10)}</w:p></w:{kind}>' for i, t in enumerate(rows, 2))
                link(main, kind + "s", put(f"word/{kind}s.xml", f"{HEAD}<w:{kind}s {NS}>{special}{body}</w:{kind}s>", WML + kind + "s+xml"))
                self.settings.append(f'<w:{kind}Pr><w:{kind} w:id="0"/><w:{kind} w:id="1"/></w:{kind}Pr>')
        if self.comments:
            one = "".join(f'<w:comment w:id="{i}" w:author="{a}" {DATE} w:initials="{"".join(w[0] for w in a.split())}"><w:p w14:paraId="{0x5000 + i:08X}">{run(t)}</w:p></w:comment>' for i, (a, t, _) in enumerate(self.comments))
            link(main, "comments", put("word/comments.xml", f"{HEAD}<w:comments {NS}>{one}</w:comments>", WML + "comments+xml"))
            tree = "".join(f'<w15:commentEx w15:paraId="{0x5000 + i:08X}"{"" if p is None else f" w15:paraIdParent={chr(34)}{0x5000 + p:08X}{chr(34)}"} w15:done="0"/>' for i, (_, _, p) in enumerate(self.comments))
            link(main, "http://schemas.microsoft.com/office/2011/relationships/commentsExtended", put("word/commentsExtended.xml", f"{HEAD}<w15:commentsEx {NS}>{tree}</w15:commentsEx>", WML + "commentsExtended+xml"))
        order = ["documentProtection", "defaultTabStop", "evenAndOddHeaders", "footnotePr", "endnotePr", "compat"]
        rows = self.settings + [f'<w:defaultTabStop w:val="{tw(12.7)}"/>', '<w:compat><w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat>']
        rows = sorted(dict.fromkeys(rows), key=lambda x: order.index(re.match(r"<w:(\w+)", x)[1]))
        link(main, "settings", put("word/settings.xml", f'{HEAD}<w:settings {NS}><w:zoom w:percent="100"/>{"".join(rows)}<w:themeFontLang w:val="{self.lang}"/></w:settings>', WML + "settings+xml"))
        return self.pkg.bytes()

