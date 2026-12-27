# SPDX-License-Identifier: AGPL-3.0-only
"""29 tệp DOCX. Tên người, công ty, số tiền đều bịa. Mỗi hàm trả về (Doc, thao tác sửa)."""
from . import legacy
from .ooxml import JPEG, logo, photo, stamp
from .sheets import Book
from .word import Cell, Doc, R, bold, field, para, props, run

NATION, MOTTO = "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", "Độc lập - Tự do - Hạnh phúc"
CLAUSE = "Hai bên cam kết thực hiện đúng các điều khoản đã thỏa thuận; mọi thay đổi phải được lập thành văn bản và có chữ ký của người đại diện hợp pháp."
RIGHT = "right"


def after(text, typed=" (đã sửa lần 1)", again=None):
    """Đặt con trỏ ở cuối đoạn này rồi gõ. again: chỗ sửa của vòng thứ hai."""
    return {"after": text, "type": typed, "then": {"after": again, "type": " (đã sửa lần 2)"} if again else None}


def titles(d, name):
    d.p(bold(NATION), align="center", after=0)
    d.p(bold(MOTTO), align="center", after=12)
    d.p(bold(name, size=16), align="center", after=12)
    d.look(NATION, bold=True, align="center", font="Times New Roman", size=13)
    d.look(name, bold=True, size=16, align="center")


def cong_van():
    d = Doc("Công văn đề nghị phối hợp", size=14)
    d.table([[Cell("CÔNG TY TNHH THỬ NGHIỆM\n", bold("PHÒNG HÀNH CHÍNH")), Cell(bold(NATION + "\n"), bold(MOTTO))], ["Số: 125/CV-HC", Cell(run("Hà Nội, ngày 27 tháng 12 năm 2026", i=1))]], [70, 95], borders=False, align=("center", "center"))
    d.p("V/v phối hợp kiểm kê cuối năm", align="center", before=6, after=12)
    d.p(bold("Kính gửi: "), "Các phòng, ban và cửa hàng trực thuộc", first=10)
    for t in ("Căn cứ kế hoạch số 90/KH-HC ngày 15 tháng 11 năm 2026 về kiểm kê tài sản, hàng hóa cuối năm;", "Phòng Hành chính đề nghị các đơn vị cử người phối hợp, chốt số liệu trước 17 giờ ngày 31 tháng 12 năm 2026.",
              "Số liệu gửi về phòng Hành chính gồm bảng kê hàng tồn, biên bản kiểm quỹ và danh sách công cụ, dụng cụ hỏng."):
        d.p(t, align="both", first=10, line=1.15)
    d.table([[Cell(bold("Nơi nhận:\n", i=1, size=12), run("- Như trên;\n- Ban Giám đốc (để b/c);\n- Lưu: VT, HC.", size=11)), Cell(bold("TRƯỞNG PHÒNG\n"), run("(Ký, ghi rõ họ tên)\n\n\n\n", i=1), bold("Nguyễn Văn An"))]], [80, 85], borders=False, align=("left", "center"))
    d.look("Kính gửi: ", bold=True, size=14)
    return d, after("Số liệu gửi về phòng Hành chính gồm bảng kê hàng tồn, biên bản kiểm quỹ và danh sách công cụ, dụng cụ hỏng.", again="V/v phối hợp kiểm kê cuối năm")


def to_trinh():
    d = Doc("Tờ trình mua thiết bị")
    titles(d, "TỜ TRÌNH")
    n = d.list(("I", "%1.", 8, 8), ("decimal", "%2.", 15, 7), ("a", "%3)", 22, 7), ("bullet", "\uf0b7", 29, 5))
    rows = [(0, "Sự cần thiết"), (1, "Máy in cũ hỏng nhiều lần trong quý 4"), (1, "Chi phí sửa đã vượt nửa giá máy mới"), (2, "Tháng 10: 1.250.000 đồng"), (2, "Tháng 11: 2.400.000 đồng"), (0, "Đề xuất"), (1, "Mua hai máy in khổ A4"), (2, "In hai mặt tự động"), (3, "Có khay 250 tờ"), (3, "Có cổng mạng"), (2, "Bảo hành 24 tháng"), (1, "Thanh lý máy cũ"), (0, "Nguồn kinh phí")]
    for level, text in rows:
        d.p(text, num=(n, level), after=3)
    d.keep["labels"] = ["I.", "1.", "2.", "a)", "b)", "II.", "1.", "a)", "•", "•", "b)", "2.", "III."]
    d.p("Kính trình Ban Giám đốc xem xét, phê duyệt.", before=6)
    return d, after("Bảo hành 24 tháng", again="Kính trình Ban Giám đốc xem xét, phê duyệt.")


def hop_dong():
    d = Doc("Hợp đồng mua bán hàng hóa", after=6)
    d.headings()
    d.head("header", "default", para("Hợp đồng số 01/2026/HĐMB", align=RIGHT))
    d.note("fields", "PAGE")
    d.note("fields", "NUMPAGES")
    d.head("footer", "default", para("Trang ", field("PAGE", "1"), "/", field("NUMPAGES", "7"), align="center"))
    d.keep["heads"][-1][2] = ["Trang 1/7"]
    titles(d, "HỢP ĐỒNG MUA BÁN HÀNG HÓA")
    d.p(d.field('TOC \\o "1-2" \\h \\z \\u', "Mục lục được cập nhật khi mở tệp"))
    names = ["Đối tượng hợp đồng", "Giá cả và phương thức thanh toán", "Thời gian, địa điểm giao hàng", "Quyền và nghĩa vụ của bên bán", "Quyền và nghĩa vụ của bên mua", "Bảo hành", "Phạt vi phạm và bồi thường", "Bất khả kháng", "Giải quyết tranh chấp", "Hiệu lực hợp đồng"]
    for i, name in enumerate(names, 1):
        d.h(1, f"Điều {i}. {name}")
        for k in range(1, 5):
            d.p(f"{i}.{k}. {CLAUSE} Trường hợp phát sinh nội dung ngoài khoản {i}.{k}, hai bên thương lượng trong thời hạn {10 + i * k} ngày.", align="both")
    d.p(bold("Tổng giá trị hợp đồng: "), "1.250.000.000 đồng (Một tỷ hai trăm năm mươi triệu đồng chẵn).")
    d.table([[Cell("ĐẠI DIỆN BÊN BÁN", b=1), Cell("ĐẠI DIỆN BÊN MUA", b=1)], ["\n\n\nNguyễn Văn An", "\n\n\nTrần Thị Bình"]], [80, 80], borders=False, align=("center", "center"))
    d.look("Điều 1. Đối tượng hợp đồng", bold=True, size=16)
    d.look("Tổng giá trị hợp đồng: ", bold=True, size=13)
    return d, after("Tổng giá trị hợp đồng: 1.250.000.000 đồng (Một tỷ hai trăm năm mươi triệu đồng chẵn).", again="Điều 6. Bảo hành")


def bien_ban():
    d = Doc("Biên bản bàn giao tài sản")
    titles(d, "BIÊN BẢN BÀN GIAO TÀI SẢN")
    rows = [[Cell("TT", b=1, down=2, valign="center"), Cell("Tên tài sản", b=1, down=2, valign="center"), Cell("Số lượng", b=1, span=2), Cell("Tình trạng", b=1, down=2, valign="center")], [None, None, Cell("Sổ sách", b=1), Cell("Thực tế", b=1), None]]
    rows += [[str(i), f"Tài sản số {i}, mã TS-{i:04}", str(i % 7 + 1), str(i % 5 + 1), "Còn dùng tốt" if i % 3 else "Cần sửa chữa"] for i in range(1, 46)]
    rows.append([Cell("Cộng", b=1, span=2, fill="EAF6F2"), Cell(str(sum(i % 7 + 1 for i in range(1, 46))), b=1, fill="EAF6F2"), Cell(str(sum(i % 5 + 1 for i in range(1, 46))), b=1, fill="EAF6F2"), Cell("", fill="EAF6F2")])
    d.table(rows, [12, 68, 22, 22, 36], head=2, align=("center", "", RIGHT, RIGHT, ""))
    inner, _, _ = d.table_xml([["Người giao", "Người nhận"], ["Nguyễn Văn An", "Trần Thị Bình"]], [35, 35])
    d.p("")
    xml, _, _ = d.table_xml([[Cell("Xác nhận của hai bên", nested=inner), "Biên bản lập thành hai bản, mỗi bên giữ một bản."]], [80, 80])
    d.body.append(xml)
    d.keep["text"].append([["Người giao Người nhận Nguyễn Văn An Trần Thị Bình Xác nhận của hai bên", "Biên bản lập thành hai bản, mỗi bên giữ một bản."]])
    d.keep["nested"] = 1
    d.p("Kết thúc biên bản lúc 16 giờ 30 phút cùng ngày.", before=6)
    return d, after("Kết thúc biên bản lúc 16 giờ 30 phút cùng ngày.", again="BIÊN BẢN BÀN GIAO TÀI SẢN")


def bao_gia():
    d = Doc("Báo giá thiết bị")
    d.p(d.picture(logo(), "png", 30, 15, "Biểu trưng công ty"), after=6)
    titles(d, "BẢNG BÁO GIÁ")
    goods = [("Máy in A4 hai mặt", "Chiếc", 2, 4850000), ("Mực in chính hãng", "Hộp", 6, 1290000), ("Giấy A4 định lượng 80", "Thùng", 10, 365000), ("Cáp mạng Cat6 dài 5 m", "Sợi", 12, 78500)]
    money = lambda v: f"{v:,}".replace(",", ".")  # noqa: E731
    total = sum(q * p for _, _, q, p in goods)
    rows = [["TT", "Tên hàng", "ĐVT", "SL", "Đơn giá", "Thành tiền"]] + [[str(i), n, u, str(q), money(p), money(q * p)] for i, (n, u, q, p) in enumerate(goods, 1)]
    rows += [[Cell(t, b=1, span=5, align=RIGHT), Cell(money(v), b=1, align=RIGHT)] for t, v in (("Cộng tiền hàng", total), ("Thuế GTGT 8%", round(total * 0.08)), ("Tổng thanh toán", round(total * 1.08)))]
    d.table(rows, [10, 60, 16, 12, 30, 34], head=1, align=("center", "", "center", RIGHT, RIGHT, RIGHT))
    d.p("Giá đã gồm vận chuyển nội thành. Báo giá có hiệu lực 15 ngày.", before=6)
    return d, after("Giá đã gồm vận chuyển nội thành. Báo giá có hiệu lực 15 ngày.", again="BẢNG BÁO GIÁ")


def phieu_thu():
    d = Doc("Phiếu thu tiền mặt")
    d.page.update(w=210, h=148, margins=(12, 15, 12, 20))
    d.p(bold("PHIẾU THU", size=18), align="center")
    line = [(175, RIGHT, "dot")]
    for t in ("Họ và tên người nộp: Nguyễn Thị Ngọc Huyền\t", "Địa chỉ: số 15, ngõ 86, đường Trường Chinh, Hà Nội\t", "Lý do nộp: thanh toán tiền hàng tháng 12\t", "Số tiền: 1.950.000 đồng\t", "Bằng chữ: Một triệu chín trăm năm mươi nghìn đồng chẵn\t"):
        d.p(t, tabs=line)
    d.p("Tiền hàng\t1.805.555,6", tabs=[(100, "decimal", "")], after=0)
    d.p("Tiền thuế\t144.444,4", tabs=[(100, "decimal", "")])
    d.table([[Cell(t, b=1) for t in ("Giám đốc", "Kế toán trưởng", "Thủ quỹ", "Người nộp")]], [43, 43, 43, 43], borders=False, align=("center",) * 4)
    d.keep["tabs"] = {"Họ và tên người nộp": [[175, "right", "dot"]], "Tiền hàng": [[100, "decimal", ""]]}
    return d, after("Số tiền: 1.950.000 đồng", again="PHIẾU THU")


def ly_lich():
    d = Doc("Sơ yếu lý lịch")
    d.headings(sizes=(14, 13), color="0B5A4C")
    d.p(d.picture(photo(), "png", 30, 40, "Ảnh thẻ 3x4", wrap="square", at=(130, 0)), bold("NGUYỄN MINH ANH", size=20), after=2)
    for a, b in (("Ngày sinh", "12/05/1998"), ("Điện thoại", "0912 345 678"), ("Thư điện tử", "minhanh@example.com"), ("Địa chỉ", "Phường Hải Châu, thành phố Đà Nẵng")):
        d.p(bold(a + ": "), b, after=2)
    d.h(1, "Kinh nghiệm")
    n = d.list(("bullet", "\uf0b7", 8, 5))
    for t in ("2023 đến nay: Kế toán kho, Công ty TNHH Thử Nghiệm", "2020 - 2023: Nhân viên bán hàng, Cửa hàng số 3"):
        d.p(t, num=(n, 0), after=2)
    d.keep["labels"] = ["•", "•"]
    d.h(1, "Học vấn")
    d.p("Cử nhân Kế toán, tốt nghiệp loại giỏi năm 2020.")
    return d, after("Cử nhân Kế toán, tốt nghiệp loại giỏi năm 2020.", again="Điện thoại: 0912 345 678")


def tron_thu():
    d = Doc("Thư mời họp mặt khách hàng")
    titles(d, "THƯ MỜI")
    d.p("Kính gửi: ", d.field("MERGEFIELD DanhXung", "«DanhXung»"), " ", d.field("MERGEFIELD HoTen \\* Upper", "«HoTen»", b=1))
    d.p("Địa chỉ: ", d.field("MERGEFIELD DiaChi", "«DiaChi»"))
    d.p("Công ty trân trọng kính mời Quý khách tới dự buổi gặp mặt lúc 18 giờ ngày 10 tháng 01 năm 2027. Điểm tích lũy hiện có: ", d.field('MERGEFIELD Diem \\# "#.##0"', "«Diem»"), " điểm.", align="both")
    d.p("Ghế của Quý khách: ", d.field("MERGEFIELD Ghe", "«Ghe»"), ".")
    d.p("Rất hân hạnh được đón tiếp.")
    return d, after("Rất hân hạnh được đón tiếp.", again="THƯ MỜI")


def sua_doi():
    d = Doc("Dự thảo quy chế có theo dõi thay đổi")
    titles(d, "DỰ THẢO QUY CHẾ LÀM VIỆC")
    d.p("Thời giờ làm việc từ ", d.gone("8 giờ"), d.ins("7 giờ 30 phút"), " đến 17 giờ, từ thứ Hai đến thứ Sáu.")
    d.p("Nhân viên nghỉ phép phải báo trước ", d.gone("một ngày", author="Lê Văn Cường"), d.ins("ba ngày làm việc", author="Lê Văn Cường"), " cho người phụ trách.")
    d.p(d.ins("Trường hợp ốm đau đột xuất thì báo ngay trong buổi."), " Đơn nghỉ phép lưu tại phòng Hành chính.")
    d.p("Quy chế này có hiệu lực từ ngày 01 tháng 01 năm 2027.")
    return d, after("Quy chế này có hiệu lực từ ngày 01 tháng 01 năm 2027.", again="DỰ THẢO QUY CHẾ LÀM VIỆC")


def nhan_xet():
    d = Doc("Báo cáo có nhận xét")
    titles(d, "BÁO CÁO KIỂM KÊ QUÝ 4")
    d.p("Tổng số mặt hàng đã kiểm: ", d.comment("1.284 mặt hàng", "Trần Thị Bình", "Số này đã gồm hàng ký gửi chưa?", replies=[("Nguyễn Văn An", "Đã gồm 36 mặt hàng ký gửi."), ("Trần Thị Bình", "Cảm ơn, tôi đã rõ.")]), ".")
    d.p(d.comment("Chênh lệch thiếu 12 mặt hàng", "Lê Văn Cường", "Cần ghi rõ từng mã thiếu ở phụ lục."), " so với sổ sách, trị giá 3.450.000 đồng.")
    d.p("Đề nghị cửa hàng giải trình trước ngày 05 tháng 01 năm 2027.")
    return d, after("Đề nghị cửa hàng giải trình trước ngày 05 tháng 01 năm 2027.", again="BÁO CÁO KIỂM KÊ QUÝ 4")


def cuoc_chu():
    d = Doc("Bài viết có cước chú")
    d.headings()
    d.h(1, "Nghề gốm Bát Tràng")
    d.p("Làng gốm nằm bên bờ sông Hồng", d.foot("Nay thuộc xã Bát Tràng, thành phố Hà Nội."), ", có lịch sử hơn bảy trăm năm", d.foot("Theo các tư liệu được trưng bày tại đình làng."), ".")
    d.p("Men lam và men rạn là hai dòng men nổi tiếng", d.foot("Xem thêm phần phụ lục về các dòng men.", kind="endnote"), " của làng.")
    d.p("Sản phẩm hiện được bán ở nhiều nước.")
    return d, after("Sản phẩm hiện được bán ở nhiều nước.", again="Nghề gốm Bát Tràng")


def phu_luc_ngang():
    d = Doc("Báo cáo có phụ lục ngang")
    d.headings()
    d.head("header", "default", para("Báo cáo năm 2026", align=RIGHT))
    d.head("header", "first", para("LƯU HÀNH NỘI BỘ", align="center"))
    d.head("header", "even", para("Công ty TNHH Thử Nghiệm"))
    d.page["title"] = 1
    d.p(bold("BÁO CÁO TỔNG KẾT NĂM 2026", size=18), align="center", before=120)
    d.p("Phần thứ nhất trình bày kết quả chung.", new_page=1)
    d.p("Phần thứ hai nêu phương hướng năm tới.", new_page=1)
    d.end_section(w=297, h=210, margins=(20, 20, 20, 20), start=1, fmt="upperRoman", kind="nextPage")
    d.p(bold("Phụ lục 1. Doanh thu theo tháng"))
    d.table([["Chỉ tiêu"] + [f"T{i}" for i in range(1, 13)], ["Doanh thu (triệu)"] + [str(300 + 17 * i % 90) for i in range(1, 13)]], [40] + [17] * 12, head=1, align=("",) + (RIGHT,) * 12)
    d.end_section(w=420, h=297, fmt="", kind="nextPage")
    d.p(bold("Phụ lục 2. Sơ đồ mặt bằng khổ A3"))
    d.end_section(w=210, h=297, margins=(20, 20, 20, 30), kind="nextPage")
    d.p("Hết báo cáo.")
    return d, after("Hết báo cáo.", again="Phần thứ hai nêu phương hướng năm tới.")


def hai_cot():
    d = Doc("Bản tin nội bộ hai cột", size=12)
    d.p(bold("BẢN TIN NỘI BỘ", size=22), align="center")
    d.end_section(cols=2, kind="continuous")
    for i in range(1, 7):
        d.p(bold(f"Tin số {i}. "), "Các cửa hàng đã hoàn thành đợt kiểm tra định kỳ, kết quả được công bố trên bảng tin. " * 3, align="both")
    d.p(R('<w:r><w:br w:type="column"/></w:r>'), bold("Góc nhân viên. "), "Chúc mừng sinh nhật các bạn có ngày sinh trong tháng 12.")
    d.end_section(cols=1, kind="continuous")
    d.p("Ban biên tập nhận bài trước ngày 20 hằng tháng.", align="center")
    return d, after("Ban biên tập nhận bài trước ngày 20 hằng tháng.", again="Góc nhân viên. Chúc mừng sinh nhật các bạn có ngày sinh trong tháng 12.")


def hinh_chu():
    d = Doc("Thông báo có hộp chữ và hình mờ")
    d.head("header", "default", para("Thông báo nội bộ", d.watermark("BẢN NHÁP")))
    titles(d, "THÔNG BÁO")
    d.p("Lịch trực Tết được đặt ở khung bên dưới.", d.textbox("Trực từ 08 giờ đến 20 giờ", 70, 18, at=(10, 12)), after=70)
    d.p("Người trực ghi sổ khi bàn giao ca.", d.textbox("Khẩn", 25, 25, at=(120, 6), fill="FFD9D9", shape="ellipse"), after=80)
    d.p("Mọi thắc mắc liên hệ phòng Hành chính.")
    return d, after("Mọi thắc mắc liên hệ phòng Hành chính.", again="THÔNG BÁO")


def anh_boc():
    d = Doc("Hướng dẫn có hình minh họa")
    titles(d, "HƯỚNG DẪN SỬ DỤNG MÁY IN")
    long = "Đặt máy ở nơi khô ráo, tránh ánh nắng trực tiếp. Chỉ dùng giấy đúng khổ và lót giấy phẳng trước khi đóng khay. " * 3
    d.p(d.picture(logo(), "png", 40, 20, "Mặt trước của máy", wrap="square", at=(0, 2)), long, align="both")
    d.p(d.picture(JPEG, "jpeg", 45, 30, "Khay giấy", wrap="square", at=(115, 2), crop=(10, 0, 10, 5)), long, align="both")
    d.p(d.picture(stamp(), "png", 35, 35, "Dấu xác nhận", wrap="behind", at=(100, -5)), "Đã kiểm tra trước khi xuất xưởng.", before=30, after=40)
    d.p(d.picture(photo(20), "png", 30, 40, "Người hướng dẫn"), align="center")
    d.p("Gọi số máy lẻ 102 khi cần trợ giúp.")
    return d, after("Gọi số máy lẻ 102 khi cần trợ giúp.", again="HƯỚNG DẪN SỬ DỤNG MÁY IN")


def cong_thuc():
    d = Doc("Đề kiểm tra môn Toán")
    titles(d, "ĐỀ KIỂM TRA HỌC KỲ I")
    r = lambda t: f"<m:r><m:t>{t}</m:t></m:r>"  # noqa: E731
    frac = lambda a, b: f"<m:f><m:num>{a}</m:num><m:den>{b}</m:den></m:f>"  # noqa: E731
    root = lambda a: f'<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg/><m:e>{a}</m:e></m:rad>'  # noqa: E731
    up = lambda a, b: f"<m:sSup><m:e>{a}</m:e><m:sup>{b}</m:sup></m:sSup>"  # noqa: E731
    total = f'<m:nary><m:naryPr><m:chr m:val="∑"/><m:limLoc m:val="undOvr"/></m:naryPr><m:sub>{r("i=1")}</m:sub><m:sup>{r("n")}</m:sup><m:e>{up(r("i"), r("2"))}</m:e></m:nary>'
    grid = f'<m:d><m:e><m:m><m:mr><m:e>{r("1")}</m:e><m:e>{r("2")}</m:e></m:mr><m:mr><m:e>{r("3")}</m:e><m:e>{r("4")}</m:e></m:mr></m:m></m:e></m:d>'
    d.p(bold("Câu 1. "), "Giải phương trình bằng công thức nghiệm ", d.math(r("x=") + frac(r("-b±") + root(up(r("b"), r("2")) + r("-4ac")), r("2a")), "x=-b±b2-4ac2a"), ".")
    d.p(bold("Câu 2. "), "Tính tổng ", d.math(total + r("=") + frac(r("n(n+1)(2n+1)"), r("6")), "i=1ni2=n(n+1)(2n+1)6"), ".")
    d.p(bold("Câu 3. "), "Tính định thức của ma trận ", d.math(r("A=") + grid, "A=1234"), ".")
    d.p("Học sinh không được dùng tài liệu.")
    return d, after("Học sinh không được dùng tài liệu.", again="ĐỀ KIỂM TRA HỌC KỲ I")


def lien_ket():
    d = Doc("Sổ tay có liên kết")
    d.headings()
    d.h(1, "Mục tra cứu nhanh")
    d.p("Xem ", d.jump("quy trình đổi trả", "doi_tra"), " hoặc trang ", d.web("Trợ giúp trực tuyến", "https://example.com/tro-giup?muc=1&trang=2"), ".")
    d.p("Gửi thư tới ", d.web("hotro@example.com", "mailto:hotro@example.com?subject=Hoi%20dap"), ".")
    d.h(1, "Quy trình đổi trả")
    d.p(d.mark("doi_tra", "Khách hàng được đổi trả trong 7 ngày"), " kể từ ngày mua, kèm hóa đơn.")
    d.p("Thời hạn nói trên lấy theo câu: ", d.field("REF doi_tra \\h", "Khách hàng được đổi trả trong 7 ngày"), ".")
    return d, after("Mục tra cứu nhanh", again="Khách hàng được đổi trả trong 7 ngày kể từ ngày mua, kèm hóa đơn.")


def bieu_mau():
    d = Doc("Đơn đăng ký có ô điền")
    titles(d, "ĐƠN ĐĂNG KÝ KHÓA HỌC")
    d.p("Họ và tên: ", d.control("text", "HoTen", "Phạm Thu Hà"))
    d.p("Ngày đăng ký: ", d.control("date", "NgayDangKy", "27/12/2026"))
    d.p("Khóa học: ", d.control("list", "KhoaHoc", "Tin học văn phòng", items=("Tin học văn phòng", "Kế toán thực hành", "Tiếng Anh giao tiếp")))
    d.p(d.control("check", "DongY", "☒", checked=1), " Tôi đồng ý với nội quy lớp học.")
    d.p(d.control("check", "NhanTin", "☐"), " Tôi muốn nhận tin qua thư điện tử.")
    d.p("Người đăng ký chịu trách nhiệm về thông tin đã khai.")
    return d, after("Người đăng ký chịu trách nhiệm về thông tin đã khai.", again="ĐƠN ĐĂNG KÝ KHÓA HỌC")


def khoa_tai_lieu():
    d = Doc("Nội quy chỉ cho nhận xét")
    titles(d, "NỘI QUY RA VÀO")
    d.p("Mọi người ra vào phải đeo thẻ.")
    d.p("Khách đến làm việc đăng ký tại quầy lễ tân.")
    d.protect("readOnly")
    return d, None


def dopis():
    d = Doc("Obchodní dopis", lang="cs-CZ", font="Calibri", size=11, line=1.15)
    d.p("Zkušební společnost s.r.o.\nDlouhá 15, 110 00 Praha 1", after=12)
    d.p("V Praze dne 27. prosince 2026", align=RIGHT)
    d.p(bold("Věc: Nabídka příslušenství k tiskárnám"))
    d.p("Vážený pane řediteli,")
    d.p("na základě Vaší poptávky ze dne 15. 12. 2026 Vám zasíláme nabídku příslušenství. Celková cena činí 24 990,50 Kč včetně DPH 21 %.", align="both")
    d.p("Příliš žluťoučký kůň úpěl ďábelské ódy.")
    d.p("S pozdravem\n\nJiří Dvořák\njednatel")
    d.look("Věc: Nabídka příslušenství k tiskárnám", bold=True, font="Calibri", size=11)
    return d, after("Příliš žluťoučký kůň úpěl ďábelské ódy.", typed=" (upraveno)", again="Vážený pane řediteli,")


def smlouva():
    d = Doc("Smlouva o dílo", lang="cs-CZ", size=11, minor="Calibri")
    d.style("Title", "Title", ppr='<w:jc w:val="center"/>', rpr=props(b=1, size=20, theme_font="major"))
    d.style("Clanek", "Článek", ppr='<w:keepNext/><w:spacing w:before="240"/><w:jc w:val="center"/>', rpr=props(b=1, color="0B5A4C"))
    d.style("Podclanek", "Podčlánek", based="Clanek", ppr='<w:jc w:val="left"/>', rpr=props(i=1))
    d.style("Duraz", "Důraz", based="DefaultParagraphFont", rpr=props(b=1, color="B75B44"), kind="character")
    d.p("SMLOUVA O DÍLO", style="Title")
    n = d.list(("decimal", "§ %1", 10, 10), ("decimal", "%1.%2", 12, 10), ("a", "%3)", 20, 6))
    for level, text in ((0, "Předmět smlouvy"), (1, "Zhotovitel provede dílo na vlastní nebezpečí."), (1, "Objednatel dílo převezme."), (2, "bez vad;"), (2, "ve sjednané lhůtě."), (0, "Cena díla"), (1, "Cena činí 150 000 Kč.")):
        d.p(text, num=(n, level), after=3)
    d.keep["labels"] = ["§ 1", "1.1", "1.2", "a)", "b)", "§ 2", "2.1"]
    d.p("Závěrečná ustanovení", style="Clanek")
    d.p("Zvláštní ujednání", style="Podclanek")
    d.p("Smlouva nabývá účinnosti dnem ", run("podpisu", style="Duraz"), " oběma stranami.")
    d.look("SMLOUVA O DÍLO", bold=True, size=20, align="center", font="Calibri")
    d.look("Zvláštní ujednání", bold=True, italic=True, align="left", color="0B5A4C")
    return d, after("Cena činí 150 000 Kč.", typed=" (upraveno)", again="Závěrečná ustanovení")


def letter():
    d = Doc("Business letter", lang="en-US", font="Arial", size=11)
    d.page.update(w=215.9, h=279.4, margins=(25.4, 25.4, 25.4, 25.4))
    d.p("Test Company Ltd.\n15 Long Street, Suite 200", after=12)
    d.p("December 27, 2026")
    d.p("Dear Ms. Nguyen,")
    d.p("Thank you for your order of 12 printers. The total is $5,820.00, due within 30 days.")
    d.p("“Quoted text” and an em dash — both must survive.")
    d.p("Sincerely,\n\nJohn Smith")
    return d, after("Dear Ms. Nguyen,", typed=" (edited)", again="December 27, 2026")


def ba_ngon_ngu():
    d = Doc("Bảng thuật ngữ ba ngôn ngữ")
    titles(d, "BẢNG THUẬT NGỮ")
    rows = [["Tiếng Việt", "Čeština", "English"]] + [[a, Cell(run(b, lang="cs-CZ")), Cell(run(c, lang="en-US"))] for a, b, c in (("Bảng tính", "Tabulka", "Spreadsheet"), ("Trình chiếu", "Prezentace", "Presentation"), ("Chữ ký số", "Elektronický podpis", "Digital signature"))]
    d.table(rows, [55, 55, 55], head=1)
    d.p("Trong câu này có từ ", run("překlad", lang="cs-CZ", i=1), " và từ ", run("translation", lang="en-US", i=1), ".", before=6)
    d.keep["langs"] = {"překlad": "cs-CZ", "translation": "en-US", "Tabulka": "cs-CZ", "Spreadsheet": "en-US"}
    return d, after("Trong câu này có từ překlad và từ translation.", again="BẢNG THUẬT NGỮ")


def small_book(name, head, rows):
    b = Book(name, plain=True)
    s = b.sheet("Sheet1")
    s.row(1, head)
    for i, r in enumerate(rows, 2):
        s.row(i, r)
    return b.bytes()


def bieu_do():
    d = Doc("Báo cáo có biểu đồ")
    titles(d, "BÁO CÁO DOANH THU")
    cats, series = ["Quý 1", "Quý 2", "Quý 3", "Quý 4"], [("Cửa hàng 1", [320, 345, 298, 410]), ("Cửa hàng 2", [210, 260, 275, 330])]
    d.p(d.chart(150, 75, "bar", "Doanh thu năm 2026 (triệu đồng)", cats, series, small_book("Số liệu", ["", "Cửa hàng 1", "Cửa hàng 2"], [[c, a, b] for c, a, b in zip(cats, series[0][1], series[1][1])])), align="center")
    d.p("Nguồn: phòng Kế toán.")
    return d, after("Nguồn: phòng Kế toán.", again="BÁO CÁO DOANH THU")


def nhung_bang():
    d = Doc("Văn bản nhúng bảng tính")
    titles(d, "GIẢI TRÌNH CHI PHÍ")
    d.p("Bảng tính gốc được nhúng dưới đây, bấm đúp để mở.")
    d.p(d.object(small_book("Chi phí", ["Khoản", "Số tiền"], [["Điện", 1250000], ["Nước", 320000]]), logo(), 60, 30), align="center")
    d.p("Phòng Kế toán chịu trách nhiệm về số liệu.")
    return d, after("Phòng Kế toán chịu trách nhiệm về số liệu.", again="GIẢI TRÌNH CHI PHÍ")


def phong_cu(name, font, encode):
    """Văn bản đời cũ: chữ lưu bằng mã của phông, chỉ đọc được khi có đúng phông đó."""
    d = Doc(f"Văn bản phông {name}", font=font)
    source = ["Cộng hòa xã hội chủ nghĩa Việt Nam", "Độc lập - Tự do - Hạnh phúc", "Giấy ủy quyền", "Tôi là Nguyễn Thị Huệ, ủy quyền cho ông Trần Đức Thắng nhận lương hưu tháng 12."]
    for i, t in enumerate(source):
        d.p(encode(t), align="center" if i < 3 else "both")
    d.keep["unicode"] = source
    d.keep["look"] = {encode(source[0]): {"font": font}}
    return d, None


def chu_doc():
    d = Doc("Giấy khen có khung trang")
    d.page["borders"] = 1
    d.keep["borders"] = {"trang": {"double": 4}}
    titles(d, "GIẤY KHEN")
    d.p("T", frame='<w:framePr w:dropCap="drop" w:lines="3" w:wrap="around" w:vAnchor="text" w:hAnchor="text"/>', after=0)
    d.p("ặng bạn Lê Minh Châu, lớp 5A, đã đạt thành tích xuất sắc trong năm học 2025 - 2026.", align="both", line=1.5)
    d.keep["dropcap"] = 1
    d.p("Quyết định số 12/QĐ-KT", border="0B5A4C", shade="EAF6F2", align="center", before=12)
    d.table([[Cell("Xếp loại", b=1, turn="btLr", valign="center"), "Học lực: Giỏi\nHạnh kiểm: Tốt"]], [15, 90], height=30)
    d.keep["turned"] = 1
    d.p("Hiệu trưởng ký tên, đóng dấu.", align=RIGHT, before=12)
    return d, after("Hiệu trưởng ký tên, đóng dấu.", again="Quyết định số 12/QĐ-KT")


def bao_cao_dai():
    d = Doc("Báo cáo thường niên", size=13)
    d.headings()
    d.style("Caption", "caption", ppr='<w:jc w:val="center"/>', rpr=props(i=1, size=12))
    d.head("footer", "default", para("Báo cáo thường niên 2026"))
    d.p(bold("BÁO CÁO THƯỜNG NIÊN 2026", size=20), align="center")
    d.p(d.field('TOC \\o "1-3" \\h \\z \\u', "Mục lục"))
    d.p(d.field('TOC \\h \\z \\c "Bảng"', "Danh mục bảng"))
    text = "Trong kỳ, đơn vị duy trì hoạt động ổn định, doanh thu và số lượt khách tăng đều qua các tháng; chi phí vận hành được kiểm soát chặt."
    n = 0
    for c in range(1, 9):
        d.h(1, f"Chương {c}. Lĩnh vực hoạt động số {c}", new_page=1)
        for m in range(1, 5):
            d.h(2, f"{c}.{m}. Kết quả thực hiện")
            for k in range(1, 6):
                d.p(f"Đoạn {c}.{m}.{k}. {text} {text}", align="both")
            if m % 2:
                n += 1
                d.p("Bảng ", d.field("SEQ Bảng \\* ARABIC", str(n)), f". Số liệu mục {c}.{m}", style="Caption", keep=1)
                d.table([["Chỉ tiêu", "Kế hoạch", "Thực hiện"]] + [[f"Chỉ tiêu {i}", str(100 * i + c), str(100 * i + c * m)] for i in range(1, 6)], [60, 45, 45], head=1, align=("", RIGHT, RIGHT))
    d.p("Hết báo cáo thường niên.", before=12)
    return d, after("Hết báo cáo thường niên.", again="Đoạn 4.2.3. " + text + " " + text)


def kieu_vien():
    """Đường kẻ dưới quốc hiệu, dòng chấm để điền tay, khung kép: giấy tờ nào cũng gặp, mất kiểu là hỏng thể thức."""
    d = Doc("Các kiểu đường kẻ")
    d.page["borders"] = 1
    kinds = ("double", "thinThickSmallGap", "thickThinSmallGap", "dotted", "dashed", "dotDash", "dotDotDash", "triple", "wave", "thick")
    titles(d, "CÁC KIỂU ĐƯỜNG KẺ")
    for k in kinds:
        d.p(f"Đoạn có đường kẻ dưới kiểu {k}", edges=[("bottom", k, 12)], after=6)
    d.p("Đoạn có khung kép và gạch", edges=[("top", "double", 6), ("left", "dashed", 6), ("bottom", "double", 6), ("right", "dashed", 6)], before=6)
    d.table([["Họ và tên", ""], ["Ngày sinh", ""], ["Nơi ở", ""]], [40, 110], borders=("double", "dotted"))
    d.p("Hết phần thử đường kẻ.", before=12)
    d.keep["borders"] = {"trang": {"double": 4}, "đoạn": {**{k: 1 for k in sorted(kinds)}, "dashed": 3, "double": 3}, "bảng": {"dotted": 2, "double": 4}}
    return d, after("Hết phần thử đường kẻ.", again="Đoạn có đường kẻ dưới kiểu dotted")


EXTRA = [("PHU-DOCX-01", "kieu-duong-ke", kieu_vien, 0, "mười kiểu đường kẻ ở đoạn, bảng và khung trang")]

FILES = [
    ("DOCX-01", "cong-van", cong_van, 1, "thể thức công văn: hai cột đầu trang, nơi nhận, chữ ký"), ("DOCX-02", "to-trinh", to_trinh, 0, "đánh số bốn cấp"), ("DOCX-03", "hop-dong", hop_dong, 1, "mục lục, số trang, 10 điều"),
    ("DOCX-04", "bien-ban-ban-giao", bien_ban, 1, "bảng dài gộp ô, lặp hàng đầu, bảng lồng"), ("DOCX-05", "bao-gia", bao_gia, 1, "bảng tiền, dòng tổng"), ("DOCX-06", "phieu-thu", phieu_thu, 1, "khổ A5 ngang, điểm dừng tab"),
    ("DOCX-07", "ly-lich", ly_lich, 0, "ảnh thẻ neo bên phải"), ("DOCX-08", "thu-moi-tron-thu", tron_thu, 1, "trường trộn thư"), ("DOCX-09", "du-thao-theo-doi-sua", sua_doi, 1, "sửa đổi của hai người"), ("DOCX-10", "bao-cao-co-nhan-xet", nhan_xet, 1, "nhận xét và trả lời"),
    ("DOCX-11", "bai-viet-cuoc-chu", cuoc_chu, 0, "cước chú, chú thích cuối"), ("DOCX-12", "bao-cao-phu-luc-ngang", phu_luc_ngang, 1, "bốn phần dọc, ngang, A3; đầu trang chẵn lẻ"), ("DOCX-13", "ban-tin-hai-cot", hai_cot, 0, "phần hai cột"),
    ("DOCX-14", "thong-bao-hop-chu", hinh_chu, 0, "hộp chữ, hình mờ"), ("DOCX-15", "huong-dan-anh", anh_boc, 0, "ảnh bao quanh, cắt, nằm sau chữ"), ("DOCX-16", "de-toan", cong_thuc, 0, "công thức toán"), ("DOCX-17", "so-tay-lien-ket", lien_ket, 0, "liên kết, dấu trang, tham chiếu"),
    ("DOCX-18", "don-dang-ky", bieu_mau, 1, "ô điền, hộp chọn, ngày"), ("DOCX-19", "noi-quy-khoa", khoa_tai_lieu, 0, "chỉ đọc"), ("DOCX-20", "dopis-cz", dopis, 0, "thư tiếng Séc, Calibri"), ("DOCX-21", "smlouva-cz", smlouva, 0, "kiểu kế thừa, phông theo chủ đề, đánh số §"),
    ("DOCX-22", "letter-en", letter, 0, "khổ Letter, tiếng Anh"), ("DOCX-23", "thuat-ngu-ba-tieng", ba_ngon_ngu, 0, "ba ngôn ngữ trong một tệp"), ("DOCX-24", "bao-cao-bieu-do", bieu_do, 1, "biểu đồ cột kèm số liệu"), ("DOCX-25", "nhung-bang-tinh", nhung_bang, 0, "bảng tính nhúng"),
    ("DOCX-26", "phong-tcvn3", lambda: phong_cu("TCVN3", ".VnTime", legacy.tcvn3), 1, "chữ mã TCVN3"), ("DOCX-27", "phong-vni", lambda: phong_cu("VNI", "VNI-Times", legacy.vni), 1, "chữ mã VNI"), ("DOCX-28", "giay-khen", chu_doc, 0, "khung trang, chữ lớn đầu đoạn, chữ dọc"),
    ("DOCX-29", "bao-cao-thuong-nien", bao_cao_dai, 1, "dài hơn 50 trang, hai mục lục, 16 bảng"),
]
