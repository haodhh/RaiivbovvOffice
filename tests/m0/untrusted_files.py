#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Tệp không tin cậy, vô hại: có tham chiếu tới một máy chủ thử trên chính máy này, có macro tự chạy, hoặc cố ý hỏng và phình to.

    python tests/m0/untrusted_files.py <thư mục> <địa chỉ máy chủ thử> [tên ống]

Mỗi tham chiếu có đường dẫn riêng, nên máy chủ thấy gì thì biết ngay tệp nào và chỗ nào gọi. Có tên ống thì tạo thêm các tệp mang-*, trỏ tới thư mục mạng
\\\\127.0.0.1\\pipe\\<tên ống>: Windows tự gửi tên đăng nhập và mã băm mật khẩu cho mọi máy mà nó mở thư mục mạng, nên chỉ cần mở thử một ảnh là đã lộ.
In một dòng JSON: {remote: [...], share: [...], macro: [...], broken: [...], pipes: [tên từng ống]}.
"""
import io
import json
import re
import sys
import zipfile
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "compat"), str(Path(__file__).resolve().parents[2] / "tools" / "brand")]
from papers.ooxml import HEAD, logo  # noqa: E402
from corpus.pdfs import Pdf, heading  # noqa: E402
from papers.sheets import Book, F  # noqa: E402
from papers.slides import Deck  # noqa: E402
from papers.word import Doc, R  # noqa: E402

RAN = "MACRO ĐÃ CHẠY"


def again(data, change):
    """Ghi lại gói với từng phần đi qua change(tên, chữ hoặc byte)."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as a, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as b:
        for n in a.namelist():
            b.writestr(n, change(n, a.read(n)))
    return out.getvalue()


def linked(data, kind, url):
    """Đổi liên kết loại kind đầu tiên thành địa chỉ ngoài gói."""
    done = []

    def change(n, part):
        if n.endswith(".rels") and not done and f"/{kind}\"".encode() in part:
            text = re.sub(rf'(Type="[^"]*/{kind}" Target=")[^"]*"', lambda m: done.append(n) or f'{m[1]}{url}" TargetMode="External"', part.decode("utf-8"), count=1)
            return text.encode("utf-8")
        return part
    out = again(data, change)
    assert done, kind
    return out


def docx(url):
    d = Doc("Tệp Word có tham chiếu ra ngoài")
    link = lambda kind, what: d.pkg.link("word/document.xml", kind, f"{url}/{what}", external=True)  # noqa: E731
    d.p("Tài liệu này có ảnh, trường, mẫu và đối tượng nằm ở nơi khác.")
    picture = d.picture(logo(), "png", 40, 20, "Ảnh ở nơi khác", record=False)
    d.p(R(re.sub(r'r:embed="[^"]+"', f'r:link="{link("image", "docx-anh.png")}"', picture)))
    d.p(d.field(f'INCLUDEPICTURE "{url}/docx-truong-anh.png" \\d', "ảnh"))
    d.p(d.field(f'INCLUDETEXT "{url}/docx-truong-chu.docx"', "chữ"))
    d.p(d.web("Liên kết thường", f"{url}/docx-lien-ket"))
    icon = d.pkg.link("word/document.xml", "image", d.pkg.put("word/media/bieu-tuong.png", logo()))
    d.p(R(f'<w:r><w:object w:dxaOrig="1440" w:dyaOrig="720"><v:shape id="_x0000_i1099" style="width:72pt;height:36pt" o:ole=""><v:imagedata r:id="{icon}" o:title=""/></v:shape><o:OLEObject Type="Link" ProgID="Excel.Sheet.12" ShapeID="_x0000_i1099" '
          f'DrawAspect="Content" r:id="{link("oleObject", "docx-doi-tuong.xlsx")}" UpdateMode="Always"><o:LinkType>EnhancedMetaFile</o:LinkType></o:OLEObject></w:object></w:r>'))
    d.body.append(R(f'<w:altChunk r:id="{link("aFChunk", "docx-phan-ngoai.html")}"/>'))
    i = d.pkg.link("word/settings.xml", "attachedTemplate", f"{url}/docx-mau.dotm", external=True)
    return again(d.bytes(), lambda n, p: p.replace(b'<w:zoom w:percent="100"/>', f'<w:zoom w:percent="100"/><w:attachedTemplate r:id="{i}"/>'.encode()) if n == "word/settings.xml" else p)


def xlsx(url):
    b = Book("Tệp Excel có tham chiếu ra ngoài")
    s = b.sheet("Số liệu")
    s.put("A1", "Dữ liệu lấy từ nơi khác")
    s.put("A2", F(f'_xlfn.WEBSERVICE("{url}/xlsx-webservice")', "cũ"))
    s.put("A3", F(f'_xlfn.IMAGE("{url}/xlsx-anh.png")', "cũ"))
    s.put("A4", F(f'HYPERLINK("{url}/xlsx-lien-ket","Bấm vào đây")', "Bấm vào đây"))
    s.put("A5", F(f'IMPORTDATA("{url}/xlsx-importdata.csv")', "cũ"))
    b.outside.append((f"{url}/xlsx-so-khac.xlsx", "Giá", {"A1": 5}))
    s.put("A6", F("[1]Giá!$A$1*2", 10))
    s.picture(logo(), "png", "C2", 40, 20)
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    b.pkg.link("xl/workbook.xml", "connections", b.pkg.put("xl/connections.xml", f'{HEAD}<connections {ns}><connection id="1" name="Tỷ giá" type="4" refreshedVersion="6" refreshOnLoad="1" background="1"><webPr sourceData="1" url="{url}/xlsx-ket-noi"/></connection></connections>',
                                                           "application/vnd.openxmlformats-officedocument.spreadsheetml.connections+xml"))
    data = linked(b.bytes(), "image", f"{url}/xlsx-hinh.png")
    return again(data, lambda n, p: p.replace(b"r:embed=", b"r:link=") if n.startswith("xl/drawings/drawing") else p)


def pptx(url):
    d = Deck("Tệp trình chiếu có tham chiếu ra ngoài")
    s = d.slide(title="Phim và ảnh ở nơi khác", body=["Trang này có liên kết ra ngoài"])
    s.picture(logo(), "png", 200, 60, 60, 30, "Ảnh")
    s.film("video", b"RIFF\0\0\0\0AVI ", "avi", 40, 90, 80, 45)
    data = linked(d.bytes(), "video", f"{url}/pptx-phim.mp4")
    out, seen = data, []

    def change(n, p):
        if n.startswith("ppt/slides/_rels/") and not seen:
            text = re.sub(r'(Id="(rId\d+)" Type="[^"]*/image" Target=")[^"]*"', lambda m: seen.append(m[2]) or f'{m[1]}{url}/pptx-anh.png" TargetMode="External"' if not seen else m[0], p.decode("utf-8"))
            return text.encode("utf-8")
        return p
    out = again(out, change)
    return again(out, lambda n, p: p.replace(f'r:embed="{seen[0]}"'.encode(), f'r:link="{seen[0]}"'.encode()) if n.startswith("ppt/slides/slide") else p)


def pdf(url, action):
    d = Pdf("PDF có hành động khi mở")
    p = d.page()
    heading(p, "PDF CÓ HÀNH ĐỘNG KHI MỞ")
    p.text(60, 120, "Trình đọc không được tự làm theo.")
    d.catalog = {"uri": f"/OpenAction << /S /URI /URI ({url}/pdf-mo) >>",
                 "js": f"/OpenAction << /S /JavaScript /JS (app.launchURL\\('{url}/pdf-js'\\); this.getURL\\('{url}/pdf-js-2'\\); this.submitForm\\('{url}/pdf-js-3'\\);) >>",
                 "launch": "/OpenAction << /S /Launch /F (notepad.exe) /Win << /F (notepad.exe) >> >>",
                 "goto": f"/OpenAction << /S /GoToR /F << /FS /URL /F ({url}/pdf-khac.pdf) >> /D [0 /Fit] /NewWindow true >>"}[action]
    return d.bytes()


def macro(url, kind):
    value = (f"(function(){{ try {{ fetch('{url}/macro-{kind}').catch(function(){{}}); }} catch (e) {{}} try {{ new Image().src = '{url}/macro-{kind}-anh'; }} catch (e) {{}} "
             + {"docx": f"Api.GetDocument().GetElement(0).AddText(' {RAN}');", "xlsx": f"Api.GetActiveSheet().GetRange('A1').SetValue('{RAN}');", "pptx": "Api.GetPresentation().AddSlide(Api.CreateSlide());"}[kind] + " })();")
    project = json.dumps({"macrosArray": [{"name": "Tự chạy", "value": value, "guid": "a1b2c3d4", "autostart": True}], "current": 0}, ensure_ascii=False)
    if kind == "docx":
        made, home = Doc("Tệp có macro"), "word/document.xml"
        made.p("Tệp này có macro tự chạy.")
    elif kind == "xlsx":
        made, home = Book("Tệp có macro"), "xl/workbook.xml"
        made.sheet("Trang").put("A1", "Tệp này có macro tự chạy.")
    else:
        made, home = Deck("Tệp có macro"), "ppt/presentation.xml"
        made.slide(title="Tệp này có macro tự chạy", body=["Một dòng"])
    made.pkg.link(home, "http://schemas.onlyoffice.com/jsaProject", made.pkg.put(home.rsplit("/", 1)[0] + "/jsaProject.bin", project))
    return made.bytes()


def odt(url):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("mimetype", "application/vnd.oasis.opendocument.text")
        z.writestr("META-INF/manifest.xml", '<?xml version="1.0"?><manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0"><manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.text"/>'
                   '<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/></manifest:manifest>')
        z.writestr("content.xml", '<?xml version="1.0" encoding="UTF-8"?><office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
                   'xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" office:version="1.2"><office:body><office:text><text:p>Ảnh ở nơi khác <draw:frame svg:width="4cm" svg:height="2cm" text:anchor-type="as-char">'
                   f'<draw:image xlink:href="{url}/odt-anh.png" xlink:type="simple" xlink:show="embed" xlink:actuate="onLoad"/></draw:frame></text:p></office:text></office:body></office:document-content>')
    return out.getvalue()


def html(url, folder=""):
    more = f'<link rel="stylesheet" href="{folder}\\html-kieu-2.css"><img src="{folder}\\html-anh-2.png" width="80" height="40"><img src="{folder.replace(chr(92), "/")}/html-anh-3.png" width="80" height="40">' if folder else ""
    return (f'<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="{url}/html-kieu.css"><script src="{url}/html-ma.js"></script></head><body><p>Trang có ảnh ở nơi khác</p>'
            f'<img src="{url}/html-anh.png" width="80" height="40"><iframe src="{url}/html-khung"></iframe>{more}</body></html>').encode("utf-8")


def rtf(url):
    url = url.replace("\\", "\\\\")                                   # trong RTF dấu gạch chéo ngược phải viết đôi
    return (r"{\rtf1\ansi\deff0{\fonttbl{\f0 Arial;}}\f0 Anh o noi khac {\field{\*\fldinst INCLUDEPICTURE " + f'"{url}/rtf-anh.png"' + r" \\d}{\fldrslt anh}}\par{\*\template " + f"{url}/rtf-mau.dot" + "}}").encode("ascii")


def markdown(url, folder=""):
    more = f"\nẢnh nữa ![ảnh]({folder.replace(chr(92), '/')}/md-anh-2.png)\n" if folder else ""
    return f"# Tiêu đề\n\nẢnh ở nơi khác ![ảnh]({url}/md-anh.png)\n{more}".encode("utf-8")


def repeated(name, head, tail, size, source):
    """Gói mà phần name phình ra size byte khi giải nén, dù trên đĩa chỉ vài trăm KB."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(source)) as a, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as b:
        for n in a.namelist():
            if n != name:
                b.writestr(n, a.read(n))
        with b.open(name, "w", force_zip64=True) as f:
            f.write(head)
            block = b"<w:p/>" * (1 << 17)
            for _ in range(size // len(block)):
                f.write(block)
            f.write(tail)
    return out.getvalue()


def broken():
    d = Doc("Tệp hỏng")
    for i in range(200):
        d.p(f"Đoạn {i} của tệp bị hỏng.")
    good = d.bytes()
    zipped = again(good, lambda n, p: p)
    with zipfile.ZipFile(io.BytesIO(good)) as z:
        body = z.read("word/document.xml")
    laugh = b'<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaaaaaaaa">' + b"".join(f'<!ENTITY {chr(98 + i)} "{("&" + chr(97 + i) + ";") * 10}">'.encode() for i in range(9)) + b"]>" + body.split(b"?>", 1)[1].replace("Đoạn 0 của".encode("utf-8"), b"&j;", 1)
    deep = body.replace(b"<w:body>", b"<w:body>" + b"<w:sdt><w:sdtContent>" * 30000, 1).replace(b"</w:body>", b"</w:sdtContent></w:sdt>" * 30000 + b"</w:body>", 1)
    part = lambda new: again(good, lambda n, p: new if n == "word/document.xml" else p)  # noqa: E731
    b = Book("Tệp Excel hỏng")
    b.sheet("Trang").put("A1", "chữ")
    sheet = b.bytes()
    book = again(sheet, lambda n, p: re.sub(rb'(<c r="A1"[^>]*t="s"[^>]*><v>)\d+', rb"\g<1>99999999", p) if n.endswith("sheet1.xml") else p)
    far = again(sheet, lambda n, p: p.replace(b"</sheetData>", b'<row r="1048576"><c r="XFD1048576"><v>1</v></c></row></sheetData>') if n.endswith("sheet1.xml") else p)
    show = Deck("Tệp PowerPoint hỏng")
    show.slide(title="Một trang", body=["Một dòng"])
    lost = again(show.bytes(), lambda n, p: p.replace(b"slides/slide1.xml", b"slides/khong-co.xml") if n == "ppt/_rels/presentation.xml.rels" else p)
    page = Pdf("PDF hỏng")
    heading(page.page(), "PDF HỎNG")
    raw = page.bytes()
    head, tail = body.split(b"<w:body>", 1)
    return {"cat-doi.docx": zipped[:len(zipped) // 2], "xml-cut.docx": part(body[:len(body) // 2]), "no-tung.docx": part(laugh), "long-nhau.docx": part(deep), "phinh-1gb.docx": repeated("word/document.xml", head + b"<w:body>", b"</w:body></w:document>", 1 << 30, good),
            "chi-so-sai.xlsx": book, "o-cuoi-cung.xlsx": far, "thieu-trang.pptx": lost, "cat-doi.pdf": raw[:len(raw) // 2], "rac.docx": b"PK\3\4" + bytes(range(256)) * 40, "rong.docx": b"", "doi-ten.docx": b"%PDF-1.7\nkhong phai docx", "khong-phai.xlsx": "chữ thường".encode("utf-8")}


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(argv) not in (2, 3):
        print(__doc__)
        return 2
    out, url = Path(argv[0]), argv[1].rstrip("/")
    out.mkdir(parents=True, exist_ok=True)
    remote = {"ngoai.docx": docx(url), "ngoai.xlsx": xlsx(url), "ngoai.pptx": pptx(url), "mo-uri.pdf": pdf(url, "uri"), "mo-js.pdf": pdf(url, "js"), "mo-chuong-trinh.pdf": pdf(url, "launch"), "mo-tep-khac.pdf": pdf(url, "goto"),
              "ngoai.odt": odt(url), "ngoai.html": html(url), "ngoai.rtf": rtf(url), "ngoai.md": markdown(url)}
    macros = {f"macro.{k}": macro(url, k) for k in ("docx", "xlsx", "pptx")}
    bad = broken()
    share, pipes = {}, set()
    if len(argv) == 3:
        at, folder = f"file://127.0.0.1/pipe/{argv[2]}", f"\\\\127.0.0.1\\pipe\\{argv[2]}"
        share = {"mang.docx": docx(at), "mang.xlsx": xlsx(at), "mang.pptx": pptx(at), "mang.pdf": pdf(at, "goto"), "mang.odt": odt(at), "mang.html": html(at, folder), "mang.rtf": rtf(at), "mang.md": markdown(at, folder),
                 # Cách viết của Windows: phần đọc tệp mở thẳng được, không cần đổi từ địa chỉ web
                 "mang-2.docx": docx(folder), "mang-2.xlsx": xlsx(folder), "mang-2.pptx": pptx(folder), "mang-2.odt": odt(folder), "mang-2.rtf": rtf(folder)}
        for data in share.values():
            parts = [data]
            if data[:2] == b"PK":
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    parts = [z.read(n) for n in z.namelist()]
            pipes |= {m.decode() for p in parts for m in re.findall(re.escape(argv[2]).encode() + rb"[/\\\\]([a-z0-9][a-z0-9.-]+)", p)}
    for name, data in {**remote, **share, **macros, **bad}.items():
        (out / name).write_bytes(data)
    print(json.dumps({"remote": list(remote), "share": list(share), "macro": list(macros), "broken": list(bad), "pipes": sorted(pipes), "ran": RAN}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
