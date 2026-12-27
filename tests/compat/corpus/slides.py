# SPDX-License-Identifier: AGPL-3.0-only
"""Hai mươi bài trình chiếu mẫu có đáp án, dựng bằng papers.slides."""
from papers.ooxml import A, HEAD, JPEG, O, OFFICE, avi, chart, photo, png, stamp, theme, wav
from papers.slides import Deck, box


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
    from papers.sheets import small_book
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
