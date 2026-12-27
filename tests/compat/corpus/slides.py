# SPDX-License-Identifier: AGPL-3.0-only
"""Trình dựng PPTX và 16 bản trình chiếu mẫu. Đơn vị vị trí là mm trên trang 338,67 x 190,5 (16:9)."""
from .ooxml import A, HEAD, JPEG, MC, O, OFFICE, Package, avi, chart, chart_answer, esc, logo, photo, png, stamp, theme, wav

P = "http://schemas.openxmlformats.org/presentationml/2006/main"
P14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"
NS = f'xmlns:a="{A}" xmlns:r="{O}" xmlns:p="{P}"'
PML = OFFICE + "presentationml."
TREE = '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
MAP = '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
SAME = "<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>"


def emu(mm):
    return round(mm * 36000)


def box(x, y, w, h, tag="a", more=""):
    return f'<{tag}:xfrm{more}><a:off x="{emu(x)}" y="{emu(y)}"/><a:ext cx="{emu(w)}" cy="{emu(h)}"/></{tag}:xfrm>'


class Slide:
    def __init__(self, deck, n, layout, hidden):
        self.deck, self.n, self.layout, self.hidden = deck, n, layout, hidden
        self.part, self.shapes, self.ids, self.texts, self.after, self.back = f"ppt/slides/slide{n}.xml", [], 1, [], "", ""
        deck.pkg.link(self.part, "slideLayout", deck.layout_part(layout))

    def next(self):
        self.ids += 1
        return self.ids

    def note(self, key, value):
        self.deck.keep.setdefault(key, {}).setdefault(str(self.n), []).append(value)

    def link(self, kind, target, **how):
        return self.deck.pkg.link(self.part, kind, target, **how)

    def run(self, text, b=0, i=0, size=0, color="", url="", to=None, lang=""):
        more = f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>' if color else ""
        if url:
            more += f'<a:hlinkClick r:id="{self.link("hyperlink", url, external=True)}"/>'
            self.note("links", [text, url])
        if to:
            more += f'<a:hlinkClick r:id="{self.link("slide", f"ppt/slides/slide{to}.xml")}" action="ppaction://hlinksldjump"/>'
            self.note("links", [text, f"slide {to}"])
        return f'<a:r><a:rPr lang="{lang or self.deck.lang}"{f" sz={chr(34)}{size * 100}{chr(34)}" if size else ""}{" b=%s1%s" % (chr(34), chr(34)) if b else ""}{" i=%s1%s" % (chr(34), chr(34)) if i else ""}>{more}</a:rPr><a:t>{esc(text)}</a:t></a:r>'

    def named(self, name, before):
        """Nhớ chữ cuối của hình có tên này: thao tác sửa gõ tiếp vào đó."""
        if len(self.texts) > before:
            self.deck.keep.setdefault("named", {}).setdefault(str(self.n), {})[name] = self.texts[-1]

    def paras(self, lines, **how):
        """Mỗi dòng là chữ, hoặc (cấp, chữ), hoặc (cấp, chữ, kiểu số), hoặc danh sách các đoạn chữ đã dựng [(chữ, thuộc tính)]."""
        out = ""
        for line in lines if isinstance(lines, (list, tuple)) else [lines]:
            level, number, parts = 0, "", line
            if isinstance(line, tuple):
                level, parts, number = line[0], line[1], line[2] if len(line) > 2 else ""
            parts = [(parts, {})] if isinstance(parts, str) else parts
            pr = f'<a:pPr{f" lvl={chr(34)}{level}{chr(34)}" if level else ""}{f" algn={chr(34)}{how[chr(97)]}{chr(34)}" if how.get("a") else ""}>{f"<a:buFont typeface={chr(34)}+mj-lt{chr(34)}/><a:buAutoNum type={chr(34)}{number}{chr(34)}/>" if number else ""}</a:pPr>'
            out += f'<a:p>{pr}{"".join(self.run(t, **{**{k: v for k, v in how.items() if k != "a"}, **h}) for t, h in parts)}</a:p>'
            text = "".join(t for t, _ in parts)
            if text.strip():
                self.texts.append(text)
        return out

    def holder(self, kind, lines, idx=None, name=""):
        """Chữ trong ô giữ chỗ của bố cục."""
        n = self.next()
        ph = f'<p:ph{f" type={chr(34)}{kind}{chr(34)}" if kind else ""}{f" idx={chr(34)}{idx}{chr(34)}" if idx is not None else ""}/>'
        name = name or {"title": "Tiêu đề", "ctrTitle": "Tiêu đề", "subTitle": "Phụ đề"}.get(kind, "Nội dung")
        before = len(self.texts)
        self.shapes.append(f'<p:sp><p:nvSpPr><p:cNvPr id="{n}" name="{name}"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr>{ph}</p:nvPr></p:nvSpPr><p:spPr/><p:txBody><a:bodyPr/><a:lstStyle/>{self.paras(lines)}</p:txBody></p:sp>')
        self.named(name, before)
        self.note("holders", kind or "body")
        return n

    def text(self, x, y, w, h, lines, shape="rect", fill="", line="", name="", rot=0, anchor="t", gradient=(), flip="", **how):
        n, before = self.next(), len(self.texts)
        paint = f'<a:gradFill><a:gsLst><a:gs pos="0"><a:srgbClr val="{gradient[0]}"/></a:gs><a:gs pos="100000"><a:srgbClr val="{gradient[1]}"/></a:gs></a:gsLst><a:lin ang="5400000" scaled="0"/></a:gradFill>' if gradient else f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>' if fill else "<a:noFill/>"
        edge = f'<a:ln w="12700"><a:solidFill><a:srgbClr val="{line}"/></a:solidFill></a:ln>' if line else ""
        more = (f' rot="{rot * 60000}"' if rot else "") + (f' {flip}="1"' if flip else "")
        xml = f'<p:sp><p:nvSpPr><p:cNvPr id="{n}" name="{name or f"Hình {n}"}"/><p:cNvSpPr{" txBox=%s1%s" % (chr(34), chr(34)) if not fill and not gradient and not line else ""}/><p:nvPr/></p:nvSpPr><p:spPr>{box(x, y, w, h, more=more)}<a:prstGeom prst="{shape}"><a:avLst/></a:prstGeom>{paint}{edge}</p:spPr><p:txBody><a:bodyPr wrap="square" anchor="{anchor}"/><a:lstStyle/>{self.paras(lines, **how) if lines else "<a:p><a:endParaRPr/></a:p>"}</p:txBody></p:sp>'
        self.shapes.append(xml)
        self.named(name or f"Hình {n}", before)
        return n

    def picture(self, data, ext, x, y, w, h, alt="", crop=None, extra="", record=True):
        n = self.next()
        image = self.link("image", self.deck.media(data, ext))
        cut = '<a:srcRect l="%d" t="%d" r="%d" b="%d"/>' % tuple(c * 1000 for c in crop) if crop else ""
        self.shapes.append(f'<p:pic><p:nvPicPr><p:cNvPr id="{n}" name="Ảnh {n}" descr="{esc(alt)}">{extra and chr(60) + "a:hlinkClick r:id=" + chr(34) * 2 + " action=" + chr(34) + "ppaction://media" + chr(34) + "/>"}</p:cNvPr><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr>{extra}</p:nvPr></p:nvPicPr><p:blipFill><a:blip r:embed="{image}"/>{cut}<a:stretch><a:fillRect/></a:stretch></p:blipFill><p:spPr>{box(x, y, w, h)}<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>')
        if record:
            self.note("images", [round(w), round(h), list(crop) if crop else None])
        return n

    def film(self, kind, data, ext, x, y, w, h):
        """kind: audio hoặc video."""
        target = self.deck.media(data, ext)
        a, b = self.link(kind, target), self.link("http://schemas.microsoft.com/office/2007/relationships/media", target)
        extra = f'<a:{kind}File r:link="{a}"/><p:extLst><p:ext uri="{{DAA4B4D4-6D71-4841-9C94-3DE7FCFB9230}}"><p14:media xmlns:p14="{P14}" r:embed="{b}"/></p:ext></p:extLst>'
        n = self.picture(logo(), "png", x, y, w, h, alt=f"Tệp {kind}", extra=extra, record=False)
        self.note("media", kind)
        return n

    def table(self, x, y, widths, height, rows):
        """Ô gộp: (chữ, số cột, số hàng); ô bị gộp viết là None."""
        n, body, texts = self.next(), "", []
        for row in rows:
            line, out = "", []
            for cell in row:
                text, across, down = cell if isinstance(cell, tuple) else (cell or "", 1, 1)
                more = (f' gridSpan="{across}"' if across > 1 else "") + (f' rowSpan="{down}"' if down > 1 else "")
                more += "" if cell is not None else ' hMerge="1"' if row.index(None) and isinstance(row[row.index(None) - 1], tuple) and row[row.index(None) - 1][1] > 1 else ' vMerge="1"'
                line += f'<a:tc{more}><a:txBody><a:bodyPr/><a:lstStyle/>{self.paras(text, size=14) if text else "<a:p><a:endParaRPr/></a:p>"}</a:txBody><a:tcPr/></a:tc>'
                out.append(text)
            body += f'<a:tr h="{emu(height)}">{line}</a:tr>'
            texts.append(out)
        self.shapes.append(f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{n}" name="Bảng {n}"/><p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>{box(x, y, sum(widths), height * len(rows), "p")}<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table">'
                           f'<a:tbl><a:tblPr firstRow="1" bandRow="1"><a:tableStyleId>{{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}}</a:tableStyleId></a:tblPr><a:tblGrid>{"".join(f"<a:gridCol w={chr(34)}{emu(w)}{chr(34)}/>" for w in widths)}</a:tblGrid>{body}</a:tbl></a:graphicData></a:graphic></p:graphicFrame>')
        self.note("tables", texts)
        return n

    def chart(self, x, y, w, h, kind, title, cats, series, book, **how):
        n, k = self.next(), self.deck.count("chart")
        part = self.deck.pkg.put(f"ppt/charts/chart{k}.xml", chart(kind, title, cats, series, **how) % '<c:externalData r:id="rId1"><c:autoUpdate val="0"/></c:externalData>', OFFICE + "drawingml.chart+xml")
        self.deck.pkg.link(part, "package", self.deck.pkg.put(f"ppt/embeddings/chart{k}.xlsx", book))
        self.shapes.append(f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{n}" name="Biểu đồ {n}"/><p:cNvGraphicFramePr/><p:nvPr/></p:nvGraphicFramePr>{box(x, y, w, h, "p")}<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart"><c:chart xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" r:id="{self.link("chart", part)}"/></a:graphicData></a:graphic></p:graphicFrame>')
        self.note("charts", chart_answer(kind, title, cats, series, second=how.get("second", ())))
        return n

    def group(self, x, y, w, h, first):
        """Gom các hình thêm từ vị trí first thành một nhóm."""
        n, inside = self.next(), "".join(self.shapes[first:])
        del self.shapes[first:]
        self.shapes.append(f'<p:grpSp><p:nvGrpSpPr><p:cNvPr id="{n}" name="Nhóm {n}"/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="{emu(x)}" y="{emu(y)}"/><a:ext cx="{emu(w)}" cy="{emu(h)}"/><a:chOff x="{emu(x)}" y="{emu(y)}"/><a:chExt cx="{emu(w)}" cy="{emu(h)}"/></a:xfrm></p:grpSpPr>{inside}</p:grpSp>')
        self.note("groups", 1)

    def join(self, x, y, w, h, a, b):
        n = self.next()
        self.shapes.append(f'<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="{n}" name="Đường nối {n}"/><p:cNvCxnSpPr><a:stCxn id="{a}" idx="3"/><a:endCxn id="{b}" idx="1"/></p:cNvCxnSpPr><p:nvPr/></p:nvCxnSpPr><p:spPr>{box(x, y, w, h)}<a:prstGeom prst="straightConnector1"><a:avLst/></a:prstGeom><a:ln w="19050"><a:solidFill><a:srgbClr val="0B5A4C"/></a:solidFill><a:tailEnd type="triangle"/></a:ln></p:spPr></p:cxnSp>')
        self.note("connectors", 1)

    def move(self, kind, seconds=0, by_click=True):
        """Hiệu ứng chuyển trang."""
        more = "" if by_click else ' advClick="0"'
        timed = f' advTm="{seconds * 1000}"' if seconds else ""
        if kind == "morph":
            inner = '<p159:morph xmlns:p159="http://schemas.microsoft.com/office/powerpoint/2015/09/main" option="byObject"/>'
            self.after = f'<mc:AlternateContent xmlns:mc="{MC}"><mc:Choice xmlns:p159="http://schemas.microsoft.com/office/powerpoint/2015/09/main" Requires="p159"><p:transition spd="slow"{more}{timed}>{inner}</p:transition></mc:Choice><mc:Fallback><p:transition spd="slow"{more}{timed}><p:fade/></p:transition></mc:Fallback></mc:AlternateContent>' + self.after
        else:
            self.after = f'<p:transition spd="med"{more}{timed}><p:{kind}/></p:transition>' + self.after
        self.note("transitions", [kind, seconds])

    def animate(self, *effects):
        """effects: (mã hình, kiểu, lúc bắt đầu) với kiểu appear hoặc fade, lúc bắt đầu click hoặc after."""
        rows, n = "", 3
        for shape, kind, when in effects:
            node = {"click": "clickEffect", "after": "afterEffect"}[when]
            show = f'<p:set><p:cBhvr><p:cTn id="{n + 3}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn><p:tgtEl><p:spTgt spid="{shape}"/></p:tgtEl><p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr><p:to><p:strVal val="visible"/></p:to></p:set>'
            fade = f'<p:animEffect transition="in" filter="fade"><p:cBhvr><p:cTn id="{n + 4}" dur="500"/><p:tgtEl><p:spTgt spid="{shape}"/></p:tgtEl></p:cBhvr></p:animEffect>' if kind == "fade" else ""
            rows += (f'<p:par><p:cTn id="{n}" fill="hold"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst><p:childTnLst><p:par><p:cTn id="{n + 1}" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst><p:par>'
                     f'<p:cTn id="{n + 2}" presetID="{10 if kind == "fade" else 1}" presetClass="entr" presetSubtype="0" fill="hold" grpId="0" nodeType="{node}"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>{show}{fade}</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>')
            self.note("animations", [kind, when])
            n += 5
        built = "".join(f'<p:bldP spid="{s}" grpId="0"/>' for s in dict.fromkeys(e[0] for e in effects))
        self.after += f'<p:timing><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst><p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>{rows}</p:childTnLst></p:cTn><p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst><p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq></p:childTnLst></p:cTn></p:par></p:tnLst><p:bldLst>{built}</p:bldLst></p:timing>'

    def say(self, text):
        """Ghi chú của người nói."""
        self.deck.notes.append((self, text))
        self.deck.keep.setdefault("notes", {})[str(self.n)] = text

    def comment(self, author, text, x=20, y=20):
        self.deck.comments.setdefault(self.n, []).append((author, text, x, y))
        self.note("comments", [author, text])


class Deck:
    def __init__(self, title, lang="vi-VN", font="Arial", colors=(), size=(338.667, 190.5), logo_in_master=False, back=None):
        self.pkg = Package("ppt/presentation.xml", PML + "presentation.main+xml", title, lang, "Microsoft Office PowerPoint")
        self.lang, self.font, self.colors, self.size, self.slides, self.notes, self.comments, self.sections, self.n = lang, font, colors, size, [], [], {}, [], {}
        self.master_logo, self.back, self.layouts, self.stored = logo_in_master, back, ["title", "content", "two", "only", "blank"], {}
        self.keep = {"slides": [], "size": [round(v) for v in size]}

    def count(self, what):
        self.n[what] = self.n.get(what, 0) + 1
        return self.n[what]

    def media(self, data, ext):
        if data not in self.stored:
            self.stored[data] = self.pkg.put(f"ppt/media/media{self.count('media')}.{ext}", data)
        return self.stored[data]

    def layout_part(self, name):
        return f"ppt/slideLayouts/slideLayout{self.layouts.index(name) + 1}.xml"

    def slide(self, layout="content", title=None, body=None, hidden=False):
        s = Slide(self, len(self.slides) + 1, layout, hidden)
        self.slides.append(s)
        if title is not None:
            s.holder("ctrTitle" if layout == "title" else "title", title)
        if body is not None:
            s.holder("subTitle" if layout == "title" else "", body, idx=1)
        if hidden:
            self.keep.setdefault("hidden", []).append(s.n)
        return s

    def _frame(self, kind, x, y, w, h, text, idx=None, size=0, align=""):
        self.holder_id += 1
        ph = f'<p:ph{f" type={chr(34)}{kind}{chr(34)}" if kind else ""}{f" idx={chr(34)}{idx}{chr(34)}" if idx is not None else ""}/>'
        style = f'<a:lstStyle><a:lvl1pPr{f" algn={chr(34)}{align}{chr(34)}" if align else ""}><a:defRPr sz="{size * 100}"/></a:lvl1pPr></a:lstStyle>' if size else "<a:lstStyle/>"
        inner = f'<a:p><a:fld id="{{B6F15528-21DE-4FAA-801E-634DDDAF4B2B}}" type="slidenum"><a:rPr lang="{self.lang}"/><a:t>‹#›</a:t></a:fld></a:p>' if kind == "sldNum" else f'<a:p><a:r><a:rPr lang="{self.lang}"/><a:t>{esc(text)}</a:t></a:r></a:p>'
        return f'<p:sp><p:nvSpPr><p:cNvPr id="{self.holder_id}" name="Ô {self.holder_id}"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr>{ph}</p:nvPr></p:nvSpPr><p:spPr>{box(x, y, w, h)}<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr><p:txBody><a:bodyPr/>{style}{inner}</p:txBody></p:sp>'

    def bytes(self):
        put, link, home = self.pkg.put, self.pkg.link, "ppt/presentation.xml"
        W, H = self.size
        self.holder_id = 1
        edges = lambda: self._frame("dt", 12, H - 14, 60, 9, "27/12/2026", 10, 12) + self._frame("ftr", W / 2 - 60, H - 14, 120, 9, "Chân trang", 11, 12, "ctr") + self._frame("sldNum", W - 52, H - 14, 40, 9, "", 12, 12, "r")  # noqa: E731
        title, body = lambda: self._frame("title", 15, 8, W - 30, 26, "Bấm để nhập tiêu đề"), lambda: self._frame("body", 15, 40, W - 30, H - 58, "Bấm để nhập nội dung", 1)  # noqa: E731
        master, mark = "ppt/slideMasters/slideMaster1.xml", ""
        kinds = {"title": ("title", "Trang bìa", lambda: self._frame("ctrTitle", 25, 45, W - 50, 45, "Tiêu đề", None, 44, "ctr") + self._frame("subTitle", 25, 98, W - 50, 30, "Phụ đề", 1, 24, "ctr")), "content": ("obj", "Tiêu đề và nội dung", lambda: title() + self._frame("", 15, 40, W - 30, H - 58, "Nội dung", 1)),
                 "two": ("twoObj", "Hai nội dung", lambda: title() + self._frame("", 15, 40, W / 2 - 18, H - 58, "Bên trái", 1) + self._frame("", W / 2 + 3, 40, W / 2 - 18, H - 58, "Bên phải", 2)), "only": ("titleOnly", "Chỉ tiêu đề", title), "blank": ("blank", "Trống", lambda: "")}
        ids = []
        for i, name in enumerate(self.layouts, 1):
            kind, label, make = kinds[name]
            part = f"ppt/slideLayouts/slideLayout{i}.xml"
            self.holder_id = 1
            put(part, f'{HEAD}<p:sldLayout {NS} type="{kind}" preserve="1"><p:cSld name="{label}"><p:spTree>{TREE}{make()}{edges()}</p:spTree></p:cSld>{SAME}</p:sldLayout>', PML + "slideLayout+xml")
            link(part, "slideMaster", master)
            ids.append(link(master, "slideLayout", part))
        if self.master_logo:
            mark = f'<p:pic><p:nvPicPr><p:cNvPr id="90" name="Biểu trưng"/><p:cNvPicPr/><p:nvPr userDrawn="1"/></p:nvPicPr><p:blipFill><a:blip r:embed="{link(master, "image", self.media(logo(), "png"))}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill><p:spPr>{box(W - 40, 4, 28, 14)}<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>'
            self.keep["master_images"] = 1
        ground = f'<p:bg><p:bgPr><a:blipFill><a:blip r:embed="{link(master, "image", self.media(self.back, "png"))}"/><a:stretch><a:fillRect/></a:stretch></a:blipFill><a:effectLst/></p:bgPr></p:bg>' if self.back else '<p:bg><p:bgRef idx="1001"><a:schemeClr val="bg1"/></p:bgRef></p:bg>'
        levels = "".join(f'<a:lvl{i}pPr marL="{(i - 1) * 457200 + 342900}" indent="-342900"><a:spcBef><a:spcPts val="600"/></a:spcBef><a:buFont typeface="Arial"/><a:buChar char="{c}"/><a:defRPr sz="{s}"><a:solidFill><a:schemeClr val="tx1"/></a:solidFill><a:latin typeface="+mn-lt"/></a:defRPr></a:lvl{i}pPr>' for i, (c, s) in enumerate((("•", 2400), ("–", 2000), ("•", 1800), ("–", 1600), ("»", 1600)), 1))
        self.holder_id = 1
        put(master, f'{HEAD}<p:sldMaster {NS}><p:cSld>{ground}<p:spTree>{TREE}{title()}{body()}{edges()}{mark}</p:spTree></p:cSld>{MAP}<p:sldLayoutIdLst>{"".join(f"<p:sldLayoutId id={chr(34)}{2147483649 + i}{chr(34)} r:id={chr(34)}{r}{chr(34)}/>" for i, r in enumerate(ids))}</p:sldLayoutIdLst>'
            f'<p:txStyles><p:titleStyle><a:lvl1pPr algn="l"><a:buNone/><a:defRPr sz="3200" b="1"><a:solidFill><a:schemeClr val="tx2"/></a:solidFill><a:latin typeface="+mj-lt"/></a:defRPr></a:lvl1pPr></p:titleStyle><p:bodyStyle>{levels}</p:bodyStyle><p:otherStyle><a:lvl1pPr><a:defRPr sz="1800"/></a:lvl1pPr></p:otherStyle></p:txStyles></p:sldMaster>', PML + "slideMaster+xml")
        look = OFFICE + "theme+xml"
        link(master, "theme", put("ppt/theme/theme1.xml", theme(major=self.font, minor=self.font, colors=self.colors), look))
        first = link(home, "slideMaster", master)
        link(home, "theme", "ppt/theme/theme1.xml")
        for s in self.slides:
            put(s.part, f'{HEAD}<p:sld {NS}{" show=%s0%s" % (chr(34), chr(34)) if s.hidden else ""}><p:cSld>{s.back}<p:spTree>{TREE}{"".join(s.shapes)}</p:spTree></p:cSld>{SAME}{s.after}</p:sld>', PML + "slide+xml")
            self.keep["slides"].append(s.texts)
        # Bài đã qua vài lần kéo trang thì số trang không còn theo thứ tự: PowerPoint cấp số một lần rồi giữ mãi
        number = (lambda n: 256 + n * 7 % 31) if self.sections else (lambda n: 255 + n)
        rows = "".join(f'<p:sldId id="{number(s.n)}" r:id="{link(home, "slide", s.part)}"/>' for s in self.slides)
        note = self._notes(home) if self.notes else ""
        self._comments(home)
        parts = ""
        if self.sections:
            k, body = 0, ""
            for i, (name, n) in enumerate(self.sections):
                body += f'<p14:section name="{esc(name)}" id="{{0000000{i + 1}-0000-4000-8000-000000000000}}"><p14:sldIdLst>{"".join(f"<p14:sldId id={chr(34)}{number(j + 1)}{chr(34)}/>" for j in range(k, k + n))}</p14:sldIdLst></p14:section>'
                k += n
            parts = f'<p:extLst><p:ext uri="{{521415D9-36F7-43E2-AB2F-B90AF26B5E84}}"><p14:sectionLst xmlns:p14="{P14}">{body}</p14:sectionLst></p:ext></p:extLst>'
            self.keep["sections"] = [list(x) for x in self.sections]
        put(home, f'{HEAD}<p:presentation {NS} saveSubsetFonts="1"><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="{first}"/></p:sldMasterIdLst>{note}<p:sldIdLst>{rows}</p:sldIdLst><p:sldSz cx="{emu(W)}" cy="{emu(H)}"/><p:notesSz cx="6858000" cy="9144000"/>{parts}</p:presentation>')
        return self.pkg.bytes()

    def _notes(self, home):
        put, link, master = self.pkg.put, self.pkg.link, "ppt/notesMasters/notesMaster1.xml"
        put(master, f'{HEAD}<p:notesMaster {NS}><p:cSld><p:bg><p:bgRef idx="1001"><a:schemeClr val="bg1"/></p:bgRef></p:bg><p:spTree>{TREE}<p:sp><p:nvSpPr><p:cNvPr id="2" name="Trang"/><p:cNvSpPr><a:spLocks noGrp="1" noRot="1" noChangeAspect="1"/></p:cNvSpPr><p:nvPr><p:ph type="sldImg" idx="2"/></p:nvPr></p:nvSpPr><p:spPr>{box(20, 20, 150, 85)}<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:sp>'
            f'<p:sp><p:nvSpPr><p:cNvPr id="3" name="Ghi chú"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="body" idx="3"/></p:nvPr></p:nvSpPr><p:spPr>{box(20, 115, 150, 110)}<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr><p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr lang="{self.lang}"/><a:t>Ghi chú</a:t></a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld>{MAP}</p:notesMaster>', PML + "notesMaster+xml")
        link(master, "theme", put("ppt/theme/theme2.xml", theme(major=self.font, minor=self.font), OFFICE + "theme+xml"))
        for s, text in self.notes:
            part = f"ppt/notesSlides/notesSlide{s.n}.xml"
            body = "".join(f'<a:p><a:r><a:rPr lang="{self.lang}"/><a:t>{esc(t)}</a:t></a:r></a:p>' for t in text.split("\n"))
            put(part, f'{HEAD}<p:notes {NS}><p:cSld><p:spTree>{TREE}<p:sp><p:nvSpPr><p:cNvPr id="2" name="Trang"/><p:cNvSpPr><a:spLocks noGrp="1" noRot="1" noChangeAspect="1"/></p:cNvSpPr><p:nvPr><p:ph type="sldImg"/></p:nvPr></p:nvSpPr><p:spPr/></p:sp><p:sp><p:nvSpPr><p:cNvPr id="3" name="Ghi chú"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr><p:spPr/><p:txBody><a:bodyPr/><a:lstStyle/>{body}</p:txBody></p:sp></p:spTree></p:cSld>{SAME}</p:notes>', PML + "notesSlide+xml")
            link(part, "notesMaster", master)
            link(part, "slide", s.part)
            link(s.part, "notesSlide", part)
        return f'<p:notesMasterIdLst><p:notesMasterId r:id="{link(home, "notesMaster", master)}"/></p:notesMasterIdLst>'

    def _comments(self, home):
        people = list(dict.fromkeys(a for rows in self.comments.values() for a, *_ in rows))
        if not people:
            return
        count = dict.fromkeys(people, 0)
        for n, rows in self.comments.items():
            body = ""
            for author, text, x, y in rows:
                count[author] += 1
                body += f'<p:cm authorId="{people.index(author)}" dt="2026-12-27T09:00:00.000" idx="{count[author]}"><p:pos x="{round(x * 22.7)}" y="{round(y * 22.7)}"/><p:text>{esc(text)}</p:text></p:cm>'
            self.pkg.link(f"ppt/slides/slide{n}.xml", "comments", self.pkg.put(f"ppt/comments/comment{n}.xml", f"{HEAD}<p:cmLst {NS}>{body}</p:cmLst>", PML + "comments+xml"))
        self.pkg.link(home, "commentAuthors", self.pkg.put("ppt/commentAuthors.xml", f'{HEAD}<p:cmAuthorLst {NS}>{"".join(f"<p:cmAuthor id={chr(34)}{i}{chr(34)} name={chr(34)}{a}{chr(34)} initials={chr(34)}{a[0]}{chr(34)} lastIdx={chr(34)}{count[a]}{chr(34)} clrIdx={chr(34)}{i}{chr(34)}/>" for i, a in enumerate(people))}</p:cmAuthorLst>', PML + "commentAuthors+xml"))


def add(slide, shape, typed, then=None):
    """Đặt con trỏ ở cuối chữ của hình này rồi gõ."""
    return {"slide": slide, "shape": shape, "type": typed, "then": then}


def bao_cao_quy():
    d = Deck("Báo cáo kinh doanh quý 4")
    d.slide("title", "BÁO CÁO KINH DOANH QUÝ 4", "Phòng Kinh doanh, tháng 12 năm 2026")
    d.slide("content", "Kết quả chính", ["Doanh thu tăng 12% so với cùng kỳ", (1, "Bán lẻ tăng 9%"), (1, "Bán buôn tăng 17%"), (2, "Riêng miền Trung tăng 21%"), "Mở thêm hai cửa hàng tại Hà Nội"])
    d.slide("content", "Việc cần làm", [(0, "Chốt kế hoạch nhập hàng Tết", "arabicPeriod"), (0, "Đào tạo nhân viên mới", "arabicPeriod"), (0, "Kiểm kê kho", "arabicPeriod")])
    d.slide("two", "So sánh", None).holder("", ["Năm 2025", "Hai cửa hàng"], idx=1, name="Bên trái")
    d.slides[-1].holder("", ["Năm 2026", "Bốn cửa hàng"], idx=2, name="Bên phải")
    d.keep["numbers"] = {"3": ["arabicPeriod"] * 3}
    return d, add(2, "Nội dung", " (đã sửa lần 1)", add(4, "Bên trái", " (đã sửa lần 2)"))


def bang_gia():
    d = Deck("Bảng giá dịch vụ")
    s = d.slide("only", "Bảng giá in ấn")
    s.table(20, 45, [90, 60, 60, 60], 16, [["Khổ giấy", ("Giá một trang", 2, 1), None, "Ghi chú"], ["A4", "500 đồng", "1.500 đồng", ("Giảm 10% khi in trên 100 trang", 1, 2)], ["A3", "1.200 đồng", "3.500 đồng", None], [("Áp dụng từ ngày 01/01/2027", 4, 1), None, None, None]])
    return d, add(1, "Tiêu đề", " năm 2027")


def bieu_do():
    from .docs import small_book
    d = Deck("Biểu đồ doanh thu")
    cats, series = ["Quý 1", "Quý 2", "Quý 3", "Quý 4"], [("Bán lẻ", [120, 135, 150, 178]), ("Bán buôn", [90, 88, 110, 125])]
    s = d.slide("only", "Doanh thu theo quý")
    s.chart(20, 40, 180, 120, "bar", "Triệu đồng", cats, series, small_book("Số liệu", ["", "Bán lẻ", "Bán buôn"], [[c, a, b] for c, a, b in zip(cats, series[0][1], series[1][1])]))
    s = d.slide("only", "Cơ cấu và xu hướng")
    s.chart(15, 40, 140, 115, "pie", "Quý 4", ["Đồ uống", "Bánh", "Khác"], [("Tỷ trọng", [55, 30, 15])], small_book("Tỷ trọng", ["", "Tỷ trọng"], [["Đồ uống", 55], ["Bánh", 30], ["Khác", 15]]))
    s.chart(170, 40, 140, 115, "line", "Lượt khách", cats, [("Lượt khách", [1500, 1720, 1690, 2100])], small_book("Lượt khách", ["", "Lượt khách"], [[c, v] for c, v in zip(cats, (1500, 1720, 1690, 2100))]))
    return d, add(1, "Tiêu đề", " năm 2026", add(2, "Tiêu đề", " (đã xem)"))


def so_do():
    """SmartArt: dữ liệu, bố cục, kiểu, màu và bản vẽ dự phòng."""
    d = Deck("Quy trình bán hàng")
    s, steps = d.slide("only", "Quy trình bán hàng"), ["Tiếp nhận", "Báo giá", "Giao hàng"]
    dgm, n = "http://schemas.openxmlformats.org/drawingml/2006/diagram", s.next()
    dns, base = f'xmlns:dgm="{dgm}" xmlns:a="{A}" xmlns:r="{O}"', OFFICE + "drawingml.diagram"
    points = '<dgm:pt modelId="0" type="doc"><dgm:prSet loTypeId="urn:microsoft.com/office/officeart/2005/8/layout/process1" loCatId="process" qsTypeId="urn:microsoft.com/office/officeart/2005/8/quickstyle/simple1" qsCatId="simple" csTypeId="urn:microsoft.com/office/officeart/2005/8/colors/accent1_2" csCatId="accent1"/><dgm:spPr/><dgm:t><a:bodyPr/><a:lstStyle/><a:p><a:endParaRPr lang="vi-VN"/></a:p></dgm:t></dgm:pt>'
    links = ""
    for i, t in enumerate(steps, 1):
        points += f'<dgm:pt modelId="{i}"><dgm:prSet phldrT="[Text]"/><dgm:spPr/><dgm:t><a:bodyPr/><a:lstStyle/><a:p><a:r><a:rPr lang="vi-VN"/><a:t>{t}</a:t></a:r></a:p></dgm:t></dgm:pt><dgm:pt modelId="{10 + i}" type="parTrans" cxnId="{20 + i}"><dgm:prSet/><dgm:spPr/><dgm:t><a:bodyPr/><a:lstStyle/><a:p><a:endParaRPr lang="vi-VN"/></a:p></dgm:t></dgm:pt><dgm:pt modelId="{30 + i}" type="sibTrans" cxnId="{20 + i}"><dgm:prSet/><dgm:spPr/><dgm:t><a:bodyPr/><a:lstStyle/><a:p><a:endParaRPr lang="vi-VN"/></a:p></dgm:t></dgm:pt>'
        links += f'<dgm:cxn modelId="{20 + i}" srcId="0" destId="{i}" srcOrd="{i - 1}" destOrd="0" parTransId="{10 + i}" sibTransId="{30 + i}"/>'
    shapes = "".join(f'<dsp:sp modelId="{{0000000{i}-0000-4000-8000-000000000000}}"><dsp:nvSpPr><dsp:cNvPr id="0" name=""/><dsp:cNvSpPr/></dsp:nvSpPr><dsp:spPr>{box((i - 1) * 95, 30, 80, 40)}<a:prstGeom prst="roundRect"><a:avLst/></a:prstGeom><a:solidFill><a:srgbClr val="0B7A66"/></a:solidFill></dsp:spPr><dsp:style><a:lnRef idx="2"><a:scrgbClr r="0" g="0" b="0"/></a:lnRef><a:fillRef idx="1"><a:scrgbClr r="0" g="0" b="0"/></a:fillRef><a:effectRef idx="0"><a:scrgbClr r="0" g="0" b="0"/></a:effectRef><a:fontRef idx="minor"><a:schemeClr val="lt1"/></a:fontRef></dsp:style>'
                     f'<dsp:txBody><a:bodyPr anchor="ctr"/><a:lstStyle/><a:p><a:pPr algn="ctr"/><a:r><a:rPr lang="vi-VN" sz="2000"/><a:t>{t}</a:t></a:r></a:p></dsp:txBody><dsp:txXfrm>{box((i - 1) * 95, 30, 80, 40)[8:-9]}</dsp:txXfrm></dsp:sp>' for i, t in enumerate(steps, 1))
    put, ms = d.pkg.put, "http://schemas.microsoft.com/office/2007/relationships/diagramDrawing"
    drawing = s.link(ms, put("ppt/diagrams/drawing1.xml", f'{HEAD}<dsp:drawing xmlns:dgm="{dgm}" xmlns:dsp="http://schemas.microsoft.com/office/drawing/2008/diagram" xmlns:a="{A}"><dsp:spTree><dsp:nvGrpSpPr><dsp:cNvPr id="0" name=""/><dsp:cNvGrpSpPr/></dsp:nvGrpSpPr><dsp:grpSpPr/>{shapes}</dsp:spTree></dsp:drawing>', "application/vnd.ms-office.drawingml.diagramDrawing+xml"))
    data = s.link("diagramData", put("ppt/diagrams/data1.xml", f'{HEAD}<dgm:dataModel {dns}><dgm:ptLst>{points}</dgm:ptLst><dgm:cxnLst>{links}</dgm:cxnLst><dgm:bg/><dgm:whole/><dgm:extLst><a:ext uri="http://schemas.microsoft.com/office/drawing/2008/diagram"><dsp:dataModelExt xmlns:dsp="http://schemas.microsoft.com/office/drawing/2008/diagram" relId="{drawing}" minVer="http://schemas.openxmlformats.org/drawingml/2006/diagram"/></a:ext></dgm:extLst></dgm:dataModel>', base + "Data+xml"))
    layout = s.link("diagramLayout", put("ppt/diagrams/layout1.xml", f'{HEAD}<dgm:layoutDef {dns} uniqueId="urn:microsoft.com/office/officeart/2005/8/layout/process1"><dgm:title val=""/><dgm:desc val=""/><dgm:catLst><dgm:cat type="process" pri="1000"/></dgm:catLst><dgm:layoutNode name="Name0"><dgm:varLst><dgm:dir/><dgm:resizeHandles val="exact"/></dgm:varLst><dgm:alg type="lin"/><dgm:shape><dgm:adjLst/></dgm:shape><dgm:presOf/><dgm:constrLst/><dgm:ruleLst/>'
                                     '<dgm:forEach name="Name1" axis="ch" ptType="node"><dgm:layoutNode name="node"><dgm:varLst><dgm:bulletEnabled val="1"/></dgm:varLst><dgm:alg type="tx"/><dgm:shape type="roundRect" r:blip=""><dgm:adjLst/></dgm:shape><dgm:presOf axis="desOrSelf" ptType="node"/><dgm:constrLst/><dgm:ruleLst/></dgm:layoutNode></dgm:forEach></dgm:layoutNode></dgm:layoutDef>', base + "Layout+xml"))
    style = s.link("diagramQuickStyle", put("ppt/diagrams/quickStyle1.xml", f'{HEAD}<dgm:styleDef {dns} uniqueId="urn:microsoft.com/office/officeart/2005/8/quickstyle/simple1"><dgm:title val=""/><dgm:desc val=""/><dgm:catLst><dgm:cat type="simple" pri="10100"/></dgm:catLst></dgm:styleDef>', base + "Style+xml"))
    colors = s.link("diagramColors", put("ppt/diagrams/colors1.xml", f'{HEAD}<dgm:colorsDef {dns} uniqueId="urn:microsoft.com/office/officeart/2005/8/colors/accent1_2"><dgm:title val=""/><dgm:desc val=""/><dgm:catLst><dgm:cat type="accent1" pri="11200"/></dgm:catLst></dgm:colorsDef>', base + "Colors+xml"))
    s.shapes.append(f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{n}" name="Sơ đồ {n}"/><p:cNvGraphicFramePr/><p:nvPr/></p:nvGraphicFramePr>{box(30, 45, 270, 100, "p")}<a:graphic><a:graphicData uri="{dgm}"><dgm:relIds xmlns:dgm="{dgm}" r:dm="{data}" r:lo="{layout}" r:qs="{style}" r:cs="{colors}"/></a:graphicData></a:graphic></p:graphicFrame>')
    s.note("diagrams", steps)
    return d, add(1, "Tiêu đề", " (đã sửa)")


def phim():
    d = Deck("Trang có âm thanh và video")
    s = d.slide("only", "Nghe và xem")
    s.film("audio", wav(), "wav", 30, 60, 40, 20)
    s.film("video", avi(), "avi", 120, 50, 128, 96)
    d.slide("content", "Trang tiếp theo", ["Nội dung sau phần phát"])
    return d, add(2, "Nội dung", " (đã sửa)")


def chuyen_canh():
    d = Deck("Hiệu ứng chuyển trang")
    for i, (kind, seconds) in enumerate((("fade", 0), ("push", 5), ("wipe", 0), ("split", 3), ("morph", 0), ("cover", 0)), 1):
        d.slide("content", f"Trang {i}", [f"Chuyển bằng kiểu số {i}"]).move(kind, seconds, by_click=seconds == 0)
    return d, add(3, "Nội dung", " (đã sửa)")


def hoat_hinh():
    d = Deck("Hoạt hình trên trang")
    s = d.slide("only", "Ba bước lần lượt hiện")
    ids = [s.text(25 + 95 * i, 60, 80, 40, [f"Bước {i + 1}"], shape="roundRect", fill="EAF6F2", line="0B7A66", name=f"Bước {i + 1}", anchor="ctr", a="ctr", size=24) for i in range(3)]
    s.animate((ids[0], "appear", "click"), (ids[1], "fade", "click"), (ids[2], "fade", "after"))
    return d, add(1, "Tiêu đề", " (đã sửa)", add(1, "Bước 2", " xong"))


def ghi_chu():
    d = Deck("Trình chiếu có ghi chú người nói")
    for t, b, n in (("Mở đầu", "Chào mừng khách mời", "Chào khách, giới thiệu tên và vai trò.\nNói chậm trong hai phút đầu."), ("Sản phẩm", "Ba dòng sản phẩm mới", "Cầm mẫu thật cho khách xem."), ("Kết thúc", "Cảm ơn quý vị", "Dành 10 phút hỏi đáp.")):
        d.slide("content", t, [b]).say(n)
    return d, add(1, "Nội dung", " (đã sửa)", add(3, "Nội dung", " (lần 2)"))


def trang_an():
    d = Deck("Trang ẩn và phần")
    for i in range(1, 9):
        d.slide("content", f"Trang số {i}", [f"Nội dung trang {i}"], hidden=i in (3, 6))
    d.sections = [("Giới thiệu", 2), ("Chi tiết", 4), ("Phụ lục", 2)]
    return d, add(4, "Nội dung", " (đã sửa)")


def lien_ket():
    d = Deck("Trang có liên kết")
    d.slide("content", "Mục lục", [[("Tới trang giới thiệu", dict(to=2))], [("Tới trang liên hệ", dict(to=3))], [("Mở trang web", dict(url="https://example.com/san-pham?ma=1&mau=2"))]])
    d.slide("content", "Giới thiệu", ["Công ty thành lập năm 2015"])
    d.slide("content", "Liên hệ", [[("Thư: ", {}), ("lienhe@example.com", dict(url="mailto:lienhe@example.com"))]])
    return d, add(2, "Nội dung", " (đã sửa)")


def tieng_anh():
    d = Deck("Quarterly review", lang="en-US", size=(254, 190.5))
    d.slide("title", "Quarterly review", "December 2026")
    d.slide("content", "Highlights", ["Revenue up 12% year over year", "Two new stores — both profitable"])
    return d, add(2, "Nội dung", " (edited)")


def hinh_nhom():
    d = Deck("Sơ đồ tổ chức bằng hình")
    s = d.slide("only", "Sơ đồ tổ chức")
    first = len(s.shapes)
    a = s.text(130, 45, 70, 20, ["Giám đốc"], shape="roundRect", gradient=("0B7A66", "2FA38C"), name="Giám đốc", anchor="ctr", a="ctr", color="FFFFFF", b=1)
    b = s.text(60, 95, 70, 20, ["Phòng Kế toán"], fill="FFB94D", name="Kế toán", anchor="ctr", a="ctr")
    c = s.text(200, 95, 70, 20, ["Phòng Kinh doanh"], fill="FFB94D", name="Kinh doanh", anchor="ctr", a="ctr")
    s.join(95, 65, 70, 30, a, b)
    s.join(165, 65, 70, 30, a, c)
    s.group(60, 45, 210, 70, first)
    s.text(280, 130, 45, 30, ["Mới"], shape="star5", fill="FFE08A", name="Ngôi sao", rot=15)
    s.picture(photo(), "png", 20, 130, 30, 40, "Ảnh giám đốc", crop=(5, 0, 5, 10))
    s.picture(JPEG, "jpeg", 60, 135, 45, 30, "Ảnh văn phòng")
    s.picture(stamp(), "png", 115, 130, 40, 40, "Con dấu")
    d.keep["images"]["1"] = [[30, 40, [5, 0, 5, 10]], [45, 30, None], [40, 40, None]]
    return d, add(1, "Tiêu đề", " (đã sửa)")


def nhan_xet():
    d = Deck("Bản nháp có nhận xét")
    d.slide("content", "Kế hoạch", ["Ra mắt vào tháng 3"]).comment("Trần Thị Bình", "Nên dời sang tháng 4 vì vướng Tết.")
    s = d.slide("content", "Ngân sách", ["Tổng 250 triệu đồng"])
    s.comment("Lê Văn Cường", "Thiếu chi phí vận chuyển.")
    s.comment("Trần Thị Bình", "Tôi sẽ bổ sung hôm nay.", 60, 40)
    return d, add(1, "Nội dung", " (đã sửa)")


def tieng_sec():
    d = Deck("Výroční zpráva", lang="cs-CZ", font="Calibri")
    d.slide("title", "Výroční zpráva 2026", "Zkušební společnost s.r.o.")
    d.slide("content", "Příliš žluťoučký kůň", ["Tržby vzrostly o 12 %", (1, "Maloobchod o 9 %"), "Děkujeme za spolupráci"])
    return d, add(2, "Nội dung", " (upraveno)")


def mau_cong_ty():
    back = png(160, 90, lambda x, y: (245 - y // 6, 250 - y // 8, 248) if y < 78 else (11, 90, 76))
    d = Deck("Mẫu trình chiếu của công ty", font="Times New Roman", colors=(("accent1", "8B1E3F"), ("accent2", "3C6E71"), ("dk2", "5B1229")), logo_in_master=True, back=back)
    for layout, t, b in (("title", "MẪU CÔNG TY", "Dùng cho mọi buổi giới thiệu"), ("content", "Trang nội dung", ["Tiêu đề dùng phông của chủ đề", "Màu nhấn lấy từ chủ đề"]), ("two", "Trang hai cột", None), ("only", "Trang chỉ có tiêu đề", None), ("blank", None, None)):
        s = d.slide(layout, t, b)
        if layout == "two":
            s.holder("", ["Cột trái"], idx=1, name="Bên trái")
            s.holder("", ["Cột phải"], idx=2, name="Bên phải")
        n = s.next()
        s.shapes.append(f'<p:sp><p:nvSpPr><p:cNvPr id="{n}" name="Chân trang"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="ftr" idx="11"/></p:nvPr></p:nvSpPr><p:spPr/><p:txBody><a:bodyPr/><a:lstStyle/>{s.paras("Công ty TNHH Thử Nghiệm")}</p:txBody></p:sp>')
        n = s.next()
        s.shapes.append(f'<p:sp><p:nvSpPr><p:cNvPr id="{n}" name="Số trang"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="sldNum" idx="12"/></p:nvPr></p:nvSpPr><p:spPr/><p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:fld id="{{B6F15528-21DE-4FAA-801E-634DDDAF4B2B}}" type="slidenum"><a:rPr lang="vi-VN"/><a:t>{s.n}</a:t></a:fld></a:p></p:txBody></p:sp>')
        s.note("holders", "ftr")
        s.note("holders", "sldNum")
    d.keep["layouts"] = ["Trang bìa", "Tiêu đề và nội dung", "Hai nội dung", "Chỉ tiêu đề", "Trống"]
    d.keep["theme"] = {"accent1": "8B1E3F", "font": "Times New Roman"}
    return d, add(2, "Nội dung", " (đã sửa)")


def dai():
    d = Deck("Giáo trình sáu mươi trang")
    d.slide("title", "GIÁO TRÌNH TIN HỌC VĂN PHÒNG", "Tài liệu bịa để thử")
    for i in range(2, 61):
        if i % 10 == 0:
            d.slide("only", f"Bài {i // 10}. Bảng tổng hợp").table(20, 45, [80, 80, 80], 12, [["Mục", "Số tiết", "Hệ số"]] + [[f"Mục {i}.{k}", str(k + 1), str(k % 3 + 1)] for k in range(1, 6)])
        else:
            d.slide("content", f"Bài {i // 10 + 1}, trang {i}", [f"Ý chính số {k} của trang {i}" if k % 2 else (1, f"Giải thích cho ý {k - 1}") for k in range(1, 7)])
    return d, add(37, "Nội dung", " (đã sửa)", add(58, "Nội dung", " (lần 2)"))


FILES = [
    ("PPTX-01", "bao-cao-quy", bao_cao_quy, 1, "ô giữ chỗ, danh sách ba cấp, đánh số"), ("PPTX-02", "bang-gia", bang_gia, 1, "bảng gộp ô"), ("PPTX-03", "bieu-do-doanh-thu", bieu_do, 1, "ba biểu đồ kèm số liệu"), ("PPTX-04", "quy-trinh-smartart", so_do, 0, "SmartArt"),
    ("PPTX-05", "am-thanh-video", phim, 0, "WAV và AVI nhúng"), ("PPTX-06", "chuyen-trang", chuyen_canh, 0, "sáu kiểu chuyển trang, có Morph"), ("PPTX-07", "hoat-hinh", hoat_hinh, 0, "ba hiệu ứng theo thứ tự"), ("PPTX-08", "ghi-chu-nguoi-noi", ghi_chu, 1, "ghi chú của người nói"),
    ("PPTX-09", "trang-an-va-phan", trang_an, 0, "trang ẩn, ba phần"), ("PPTX-10", "lien-ket", lien_ket, 0, "liên kết trong và ngoài"), ("PPTX-11", "review-en", tieng_anh, 0, "tiếng Anh, khổ 4:3"), ("PPTX-12", "so-do-to-chuc", hinh_nhom, 0, "nhóm hình, đường nối, ảnh cắt"),
    ("PPTX-13", "ban-nhap-nhan-xet", nhan_xet, 0, "nhận xét của hai người"), ("PPTX-14", "vyrocni-zprava-cz", tieng_sec, 0, "tiếng Séc"), ("PPTX-15", "mau-cong-ty", mau_cong_ty, 1, "chủ đề riêng, năm bố cục, chân trang"), ("PPTX-16", "giao-trinh-60-trang", dai, 1, "60 trang"),
]
