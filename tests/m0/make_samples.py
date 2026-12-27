#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Tạo bộ tệp mẫu cho mốc M0: python tests/m0/make_samples.py <thư mục>

Nội dung đều là dữ liệu bịa. Cần openpyxl cho bảng tính; PDF được in bằng Edge. Mỗi lần chạy tạo lại cả bốn tệp rồi đọc từng tệp để
chắc có đủ chữ và đủ trang. Mã thoát 0: đủ bốn mẫu; 1: thiếu hoặc hỏng, kèm lý do.
"""
import datetime
import hashlib
import json
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parents[2]
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
CT = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
      '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>%s</Types>')
RELS = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">%s</Relationships>'
OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml."


def pack(path, parts):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in parts.items():
            z.writestr(name, data)


def rel(i, kind, target):
    return f'<Relationship Id="rId{i}" Type="{OFFICE}/{kind}" Target="{target}"/>'


def docx(path):
    ns = (f'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="{OFFICE}" '
          'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
          'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')

    def run(t, bold=False, italic=False):
        return f'<w:r><w:rPr>{"<w:b/>" * bold}{"<w:i/>" * italic}</w:rPr><w:t xml:space="preserve">{t}</w:t></w:r>'

    def para(*runs, jc="both", style=""):
        s = f'<w:pStyle w:val="{style}"/>' if style else ""
        return f'<w:p><w:pPr>{s}<w:spacing w:after="120" w:line="312" w:lineRule="auto"/><w:jc w:val="{jc}"/></w:pPr>{"".join(runs)}</w:p>'

    def cell(t, w, bold=False, jc="left"):
        return f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/></w:tcPr><w:p><w:pPr><w:jc w:val="{jc}"/></w:pPr>{run(t, bold)}</w:p></w:tc>'

    edge = "".join(f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="auto"/>' for s in ("top", "left", "bottom", "right", "insideH", "insideV"))
    rows = [("TT", "Tên hàng", "Số lượng", "Thành tiền"), ("1", "Giấy A4 Double A", "20", "1.500.000"), ("2", "Bút bi Thiên Long", "100", "450.000"), ("", "Tổng cộng", "", "1.950.000")]
    widths = (700, 4300, 1700, 2300)
    table = (f'<w:tbl><w:tblPr><w:tblW w:w="9000" w:type="dxa"/><w:tblBorders>{edge}</w:tblBorders></w:tblPr><w:tblGrid>'
             + "".join(f'<w:gridCol w:w="{w}"/>' for w in widths) + "</w:tblGrid>"
             + "".join("<w:tr>" + "".join(cell(t, w, i in (0, 3), "right" if j > 1 else "left") for j, (t, w) in enumerate(zip(r, widths))) + "</w:tr>" for i, r in enumerate(rows)) + "</w:tbl>")
    picture = ('<w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="900000" cy="900000"/><wp:docPr id="1" name="Logo"/>'
               '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:nvPicPr><pic:cNvPr id="1" name="logo.png"/><pic:cNvPicPr/></pic:nvPicPr>'
               '<pic:blipFill><a:blip r:embed="rId4"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="900000" cy="900000"/></a:xfrm>'
               '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')
    body = (para(run("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", True), jc="center") + para(run("Độc lập - Tự do - Hạnh phúc", True), jc="center")
            + picture + para(run("GIẤY ĐỀ NGHỊ THANH TOÁN"), jc="center", style="Heading1")
            + para(run("Kính gửi: ", True), run("Ban Giám đốc Công ty TNHH Thử Nghiệm"))
            + para(run("Căn cứ hợp đồng số 01/2026/HĐ ngày 23 tháng 12 năm 2026, chúng tôi đề nghị quý công ty thanh toán số tiền dưới đây."))
            + table + para(run("Bằng chữ: ", True), run("Một triệu chín trăm năm mươi nghìn đồng chẵn.", italic=True))
            + "".join(para(run(f"Điều {i}. ", True), run("Hai bên cam kết thực hiện đúng các điều khoản đã thỏa thuận, mọi thay đổi phải được lập thành văn bản và có chữ ký của người đại diện hợp pháp. " * 3)) for i in range(1, 9)))
    sect = ('<w:sectPr><w:headerReference w:type="default" r:id="rId2"/><w:footerReference w:type="default" r:id="rId3"/>'
            '<w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="851" w:bottom="1134" w:left="1701" w:header="567" w:footer="567" w:gutter="0"/></w:sectPr>')
    font = '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman" w:eastAsia="Times New Roman"/>'
    pack(path, {
        "[Content_Types].xml": CT % (f'<Override PartName="/word/document.xml" ContentType="{WORD}document.main+xml"/><Override PartName="/word/styles.xml" ContentType="{WORD}styles+xml"/>'
                                     f'<Override PartName="/word/header1.xml" ContentType="{WORD}header+xml"/><Override PartName="/word/footer1.xml" ContentType="{WORD}footer+xml"/>'),
        "_rels/.rels": RELS % rel(1, "officeDocument", "word/document.xml"),
        "word/_rels/document.xml.rels": RELS % (rel(1, "styles", "styles.xml") + rel(2, "header", "header1.xml") + rel(3, "footer", "footer1.xml") + rel(4, "image", "media/logo.png")),
        "word/document.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {ns}><w:body>{body}{sect}</w:body></w:document>',
        "word/header1.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:hdr {ns}>{para(run("Công ty TNHH Thử Nghiệm", italic=True), jc="right")}</w:hdr>',
        "word/footer1.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:ftr {ns}><w:p><w:pPr><w:jc w:val="center"/></w:pPr>{run("Trang ")}<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText>PAGE</w:instrText></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>',
        "word/styles.xml": (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles {ns}><w:docDefaults><w:rPrDefault><w:rPr>{font}<w:sz w:val="26"/><w:lang w:val="vi-VN"/></w:rPr></w:rPrDefault></w:docDefaults>'
                            '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
                            '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:sz w:val="32"/></w:rPr></w:style></w:styles>'),
        "word/media/logo.png": (ROOT / "brand/files/desktop-apps/package/inno/res/WizSmallImage-Light-147x147.png").read_bytes(),
    })


def xlsx(path):
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, Reference
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = Workbook()
    ws = wb.active
    ws.title = "Bảng kê"
    ws.append(["BẢNG KÊ BÁN HÀNG THÁNG 12"])
    ws.merge_cells("A1:F1")
    ws["A1"].font = Font(name="Times New Roman", bold=True, size=16)
    ws["A1"].alignment = Alignment(horizontal="center")
    ws.append(["Ngày", "Tên hàng", "Số lượng", "Đơn giá", "Thuế", "Thành tiền"])
    for c in ws[2]:
        c.font = Font(name="Times New Roman", bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="0B5A4C")
    items = [("Cà phê sữa đá", 12, 35000), ("Phở bò", 8, 65000), ("Bánh cuốn", 15, 40000), ("Nước ép ổi", 6, 45000), ("Trà đào", 20, 38000)]
    for i, (name, qty, price) in enumerate(items):
        r = i + 3
        ws.append([datetime.date(2026, 12, 18 + i), name, qty, price, 0.08, f"=ROUND(C{r}*D{r}*(1+E{r}),0)"])
        ws[f"A{r}"].number_format = "dd/mm/yyyy"
        ws[f"D{r}"].number_format = ws[f"F{r}"].number_format = '#,##0" ₫"'
        ws[f"E{r}"].number_format = "0%"
    ws.append([None, "Tổng cộng", "=SUM(C3:C7)", None, None, "=SUM(F3:F7)"])
    ws["F8"].number_format = '#,##0" ₫"'
    ws.append([None, "Mặt hàng cao nhất", "=INDEX(B3:B7,MATCH(MAX(F3:F7),F3:F7,0))"])
    for col, w in zip("ABCDEF", (13, 22, 12, 14, 8, 18)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A3"
    chart = BarChart()
    chart.title = "Doanh thu theo món"
    chart.add_data(Reference(ws, min_col=6, min_row=2, max_row=7), titles_from_data=True)
    chart.set_categories(Reference(ws, min_col=2, min_row=3, max_row=7))
    ws.add_chart(chart, "H2")
    wb.create_sheet("Ghi chú")["A1"] = "Dữ liệu bịa để thử nghiệm"
    wb.save(path)


def pptx(path):
    p = "http://schemas.openxmlformats.org/presentationml/2006/main"
    a = "http://schemas.openxmlformats.org/drawingml/2006/main"
    ns = f'xmlns:p="{p}" xmlns:a="{a}" xmlns:r="{OFFICE}"'
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    tree = '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>'

    def box(i, name, x, y, w, h, lines, size, bold=False):
        ps = "".join(f'<a:p><a:r><a:rPr lang="vi-VN" sz="{size}" b="{int(bold)}"/><a:t>{t}</a:t></a:r></a:p>' for t in lines)
        return (f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="{name}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm>'
                f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr><p:txBody><a:bodyPr wrap="square"/><a:lstStyle/>{ps}</p:txBody></p:sp>')

    slides = [
        box(2, "Tieu de", 800000, 700000, 10500000, 1200000, ["Báo cáo kinh doanh quý 4"], 4000, True) + box(3, "Noi dung", 800000, 2200000, 10500000, 3000000, ["Doanh thu tăng trưởng ổn định", "Mở thêm hai cửa hàng tại Hà Nội", "Tập trung chăm sóc khách hàng cũ"], 2400),
        box(2, "Tieu de", 800000, 700000, 10500000, 1200000, ["Kế hoạch năm tới"], 4000, True) + box(3, "Noi dung", 800000, 2200000, 10500000, 3000000, ["Nâng cấp phần mềm quản lý", "Đào tạo nhân viên mới"], 2400),
    ]
    typ = "application/vnd.openxmlformats-officedocument.presentationml."
    over = "".join(f'<Override PartName="/ppt/{n}" ContentType="{typ}{t}+xml"/>' for n, t in [("presentation.xml", "presentation.main"), ("slideMasters/slideMaster1.xml", "slideMaster"), ("slideLayouts/slideLayout1.xml", "slideLayout"), *[(f"slides/slide{i + 1}.xml", "slide") for i in range(len(slides))]])
    over += '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>'
    color = "".join(f'<a:{n}><a:srgbClr val="{v}"/></a:{n}>' for n, v in [("dk1", "12332D"), ("lt1", "FFFFFF"), ("dk2", "09483E"), ("lt2", "EAF6F2"), ("accent1", "0B7A66"), ("accent2", "FFB94D"), ("accent3", "2FA38C"), ("accent4", "446995"), ("accent5", "B75B44"), ("accent6", "444796"), ("hlink", "0B7A66"), ("folHlink", "444796")])
    fill = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
    theme = (f'{head}<a:theme xmlns:a="{a}" name="Raii"><a:themeElements><a:clrScheme name="Raii">{color}</a:clrScheme><a:fontScheme name="Raii"><a:majorFont><a:latin typeface="Arial"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont>'
             '<a:minorFont><a:latin typeface="Arial"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont></a:fontScheme><a:fmtScheme name="Raii">'
             f'<a:fillStyleLst>{fill * 3}</a:fillStyleLst><a:lnStyleLst>{f"<a:ln w={chr(34)}9525{chr(34)}>{fill}</a:ln>" * 3}</a:lnStyleLst><a:effectStyleLst>{"<a:effectStyle><a:effectLst/></a:effectStyle>" * 3}</a:effectStyleLst><a:bgFillStyleLst>{fill * 3}</a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>')
    cmap = '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
    parts = {
        "[Content_Types].xml": CT % over,
        "_rels/.rels": RELS % rel(1, "officeDocument", "ppt/presentation.xml"),
        "ppt/presentation.xml": f'{head}<p:presentation {ns}><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst><p:sldIdLst>' + "".join(f'<p:sldId id="{256 + i}" r:id="rId{i + 3}"/>' for i in range(len(slides))) + '</p:sldIdLst><p:sldSz cx="12192000" cy="6858000"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>',
        "ppt/_rels/presentation.xml.rels": RELS % (rel(1, "slideMaster", "slideMasters/slideMaster1.xml") + rel(2, "theme", "theme/theme1.xml") + "".join(rel(i + 3, "slide", f"slides/slide{i + 1}.xml") for i in range(len(slides)))),
        "ppt/slideMasters/slideMaster1.xml": f'{head}<p:sldMaster {ns}><p:cSld><p:bg><p:bgRef idx="1001"><a:schemeClr val="bg1"/></p:bgRef></p:bg><p:spTree>{tree}</p:spTree></p:cSld>{cmap}<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst></p:sldMaster>',
        "ppt/slideMasters/_rels/slideMaster1.xml.rels": RELS % (rel(1, "slideLayout", "../slideLayouts/slideLayout1.xml") + rel(2, "theme", "../theme/theme1.xml")),
        "ppt/slideLayouts/slideLayout1.xml": f'{head}<p:sldLayout {ns} type="blank"><p:cSld name="Trống"><p:spTree>{tree}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>',
        "ppt/slideLayouts/_rels/slideLayout1.xml.rels": RELS % rel(1, "slideMaster", "../slideMasters/slideMaster1.xml"),
        "ppt/theme/theme1.xml": theme,
    }
    for i, s in enumerate(slides, 1):
        parts[f"ppt/slides/slide{i}.xml"] = f'{head}<p:sld {ns}><p:cSld><p:spTree>{tree}{s}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>'
        parts[f"ppt/slides/_rels/slide{i}.xml.rels"] = RELS % rel(1, "slideLayout", "../slideLayouts/slideLayout1.xml")
    pack(path, parts)


def pdf(path):
    page = ('<!doctype html><meta charset=utf-8><style>body{font:15pt "Times New Roman";margin:0}h1{font-size:20pt;text-align:center}td,th{border:1px solid #333;padding:5px 10px}table{border-collapse:collapse}</style>'
            "<h1>PHIẾU THU TIỀN MẶT</h1><p>Họ và tên người nộp: Nguyễn Thị Ngọc Huyền</p><p>Địa chỉ: số 15, ngõ 86, đường Trường Chinh, Hà Nội</p>"
            "<table><tr><th>Nội dung<th>Số tiền<tr><td>Tiền hàng tháng 12<td>1.950.000 ₫</table><p>Bằng chữ: Một triệu chín trăm năm mươi nghìn đồng chẵn.</p>"
            '<p style="page-break-before:always">Trang hai: các điều khoản kèm theo phiếu thu.</p>')
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        src = Path(d) / "p.html"
        src.write_text(page, encoding="utf-8")
        for turn in range(1, 4):
            r = subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-first-run", "--disable-sync", "--disable-features=msImplicitSignin", f"--user-data-dir={Path(d) / f'prof{turn}'}", "--no-pdf-header-footer", f"--print-to-pdf={path}", src.as_uri()], check=True, capture_output=True, timeout=60)
            # Có máy Edge trả về 0 trước khi ghi xong, có lần trả về 0 mà không ghi gì
            last = -1
            for _ in range(40):
                size = path.stat().st_size if path.is_file() else -1
                if size > 0 and size == last:
                    return
                last = size
                time.sleep(0.25)
        raise Missing(f"Edge trả về {r.returncode} ba lần mà không ghi {path.name}: {r.stderr.decode('utf-8', 'replace').strip()[-200:]}")


class Missing(Exception):
    pass


# Mỗi mẫu phải đọc được và có đúng những chữ này. Tệp có mặt chưa đủ: Edge có thể ghi ra một trang trắng hay trang báo lỗi
EXPECT = {"de-nghi-thanh-toan.docx": ["GIẤY ĐỀ NGHỊ THANH TOÁN", "1.950.000"], "bang-ke.xlsx": ["BẢNG KÊ BÁN HÀNG THÁNG 12", "=SUM(F3:F7)"], "bao-cao.pptx": ["Báo cáo kinh doanh quý 4", "Đào tạo nhân viên mới"],
          "phieu-thu.pdf": ["PHIẾU THU TIỀN MẶT", "Trang hai: các điều khoản kèm theo phiếu thu."]}


def faults(folder):
    """Mẫu nào thiếu, hỏng, sai số trang hay thiếu chữ. Rỗng là đủ."""
    import content
    out = []
    for name, texts in EXPECT.items():
        path = Path(folder) / name
        if not path.is_file():
            out.append(f"thiếu {name}")
            continue
        try:
            got = content.read(path)
        except content.Unreadable as e:
            out.append(f"{name} không đọc được: {e}")
            continue
        if got["kind"] == "pages":
            pages = [content.flat(" ".join(p["lines"])) for p in got["pages"]]
            if len(pages) != 2:
                out.append(f"{name}: {len(pages)} trang, phải là 2")
            # Chữ đầu ở trang 1, chữ sau ở trang 2
            out += [f"{name}: trang {i + 1} thiếu “{t}”" for i, t in enumerate(texts) if t not in (pages[i] if i < len(pages) else "")]
        else:
            whole = json.dumps(got, ensure_ascii=False)
            out += [f"{name}: thiếu “{t}”" for t in texts if t.lstrip("=") not in whole]
    return out


def main():
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    # Mẫu của lần trước không được đứng thay cho mẫu lần này làm không ra
    for name in EXPECT:
        (out / name).unlink(missing_ok=True)
    bad = []
    for name, make in (("de-nghi-thanh-toan.docx", docx), ("bang-ke.xlsx", xlsx), ("bao-cao.pptx", pptx), ("phieu-thu.pdf", pdf)):
        try:
            make(out / name)
        except (Missing, OSError, subprocess.SubprocessError) as e:
            bad.append(f"không tạo được {name}: {e}")
    bad = bad or faults(out)
    for name in EXPECT:
        p = out / name
        if p.is_file():
            print(f"{p.stat().st_size:8} {hashlib.sha256(p.read_bytes()).hexdigest()[:16]} {name}")
    for line in bad:
        print(line)
    return 1 if bad else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
