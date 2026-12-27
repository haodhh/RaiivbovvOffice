# SPDX-License-Identifier: AGPL-3.0-only
"""Mẫu văn bản tiếng Việt. Chỗ cần điền nằm trong ngoặc vuông.

Văn bản hành chính trình bày theo Nghị định 30/2020/NĐ-CP. Hợp đồng, đơn, giấy tờ dân sự là mẫu tham khảo, không thay cho tư vấn pháp lý.
"""
from papers.word import Cell, bold, para, run
from office import GREEN, c, head, nation, numbered, paper, parties, place, blanks, sign, text

RIGHT = "right"
USUAL = ("Như trên;", "Lưu: VT, [đơn vị soạn thảo].")


# ---------- văn bản hành chính ----------
def cong_van():
    d = paper("Công văn")
    numbered(d)
    head(d, "Số: [..]/[viết tắt đơn vị]", "V/v [nội dung chính của công văn]")
    d.p("Kính gửi: [Tên cơ quan, đơn vị nhận]", align="center", before=6, after=8)
    text(d, "[Nêu lý do gửi công văn, căn cứ văn bản hoặc sự việc có liên quan.]", "[Nêu nội dung đề nghị, trả lời hoặc hướng dẫn. Mỗi ý viết thành một đoạn.]",
         "[Nêu thời hạn, đầu mối liên hệ: họ tên, số điện thoại, thư điện tử.]", "Trân trọng cảm ơn./.")
    sign(d, "[CHỨC VỤ CỦA NGƯỜI KÝ]", to=USUAL)
    return d


def to_trinh():
    d = paper("Tờ trình")
    numbered(d)
    head(d, "Số: [..]/TTr-[viết tắt đơn vị]")
    d.p(bold("TỜ TRÌNH"), align="center", before=8, after=0)
    d.p(bold("Về việc [nội dung cần phê duyệt]"), align="center", after=0)
    d.body.append(_line())
    d.p("Kính gửi: [Người hoặc cấp có thẩm quyền phê duyệt]", align="center", before=8, after=8)
    n = d.list(("I", "%1.", 10, 10), ("decimal", "%2.", 17, 7))
    for title, lines in (("Sự cần thiết", ["[Nêu tình hình hiện tại và lý do phải thực hiện.]", "[Nêu căn cứ: kế hoạch, quy định, số liệu.]"]),
                         ("Nội dung đề nghị", ["[Việc cần làm, số lượng, địa điểm, thời gian.]", "[Đơn vị thực hiện và đơn vị phối hợp.]"]),
                         ("Kinh phí", ["[Tổng kinh phí và nguồn chi.]", "[Bảng dự toán kèm theo, nếu có.]"])):
        d.p(bold(title), num=(n, 0), before=4)
        for x in lines:
            d.p(x, num=(n, 1), align="both")
    text(d, "Kính trình [Người hoặc cấp có thẩm quyền] xem xét, phê duyệt./.", before=6)
    sign(d, "[CHỨC VỤ CỦA NGƯỜI KÝ]", to=USUAL)
    return d


def _line():
    from office import rule
    return rule(62, 62)


def quyet_dinh():
    d = paper("Quyết định")
    numbered(d)
    head(d, "Số: [..]/QĐ-[viết tắt đơn vị]")
    d.p(bold("QUYẾT ĐỊNH"), align="center", before=8, after=0)
    d.p(bold("Về việc [nội dung quyết định]"), align="center", after=0)
    d.body.append(_line())
    d.p(bold("[CHỨC VỤ CỦA NGƯỜI BAN HÀNH]"), align="center", before=10, after=8)
    for x in ("Căn cứ [văn bản quy định chức năng, nhiệm vụ, quyền hạn của đơn vị];", "Căn cứ [văn bản làm cơ sở cho quyết định này];", "Theo đề nghị của [đơn vị đề nghị]."):
        d.p(run(x, i=1), align="both", first=10)
    d.p(bold("QUYẾT ĐỊNH:"), align="center", before=6, after=6)
    for n, x in enumerate(("[Nội dung chính của quyết định.]", "[Trách nhiệm, quyền hạn, chế độ của người hoặc đơn vị liên quan.]", "Quyết định này có hiệu lực kể từ ngày [..] tháng [..] năm 20[..].", "[Các đơn vị, cá nhân] chịu trách nhiệm thi hành Quyết định này./."), 1):
        text(d, (bold(f"Điều {n}. "), x))
    sign(d, "[CHỨC VỤ CỦA NGƯỜI KÝ]", to=("Như Điều 4;", "Lưu: VT, [đơn vị soạn thảo]."))
    return d


def thong_bao():
    d = paper("Thông báo")
    numbered(d)
    head(d, "Số: [..]/TB-[viết tắt đơn vị]")
    d.p(bold("THÔNG BÁO"), align="center", before=8, after=0)
    d.p(bold("Về việc [nội dung thông báo]"), align="center", after=0)
    d.body.append(_line())
    text(d, "[Nêu lý do hoặc căn cứ ra thông báo.]", before=10)
    n = d.list(("decimal", "%1.", 10, 7))
    for a, b in (("Nội dung: ", "[việc cần thông báo]."), ("Thời gian: ", "[giờ, ngày, tháng, năm]."), ("Địa điểm: ", "[nơi thực hiện]."), ("Đối tượng: ", "[người hoặc đơn vị cần biết, cần thực hiện].")):
        d.p(bold(a), b, num=(n, 0), align="both")
    text(d, "Đề nghị các đơn vị, cá nhân biết và thực hiện./.")
    sign(d, "[CHỨC VỤ CỦA NGƯỜI KÝ]", to=("Các đơn vị, cá nhân liên quan;", "Lưu: VT."))
    return d


def ke_hoach():
    d = paper("Kế hoạch")
    numbered(d)
    head(d, "Số: [..]/KH-[viết tắt đơn vị]")
    d.p(bold("KẾ HOẠCH"), align="center", before=8, after=0)
    d.p(bold("[Tên công việc, chương trình] năm 20[..]"), align="center", after=0)
    d.body.append(_line())
    n = d.list(("I", "%1.", 10, 10), ("decimal", "%2.", 17, 7))
    d.p(bold("MỤC ĐÍCH, YÊU CẦU"), num=(n, 0), before=10)
    for x in ("[Kết quả cần đạt được, có số đo.]", "[Yêu cầu khi thực hiện.]"):
        d.p(x, num=(n, 1), align="both")
    d.p(bold("NỘI DUNG VÀ TIẾN ĐỘ"), num=(n, 0), before=4)
    d.table([["TT", "Việc cần làm", "Người phụ trách", "Bắt đầu", "Hoàn thành"]] + [[str(i), "", "", "", ""] for i in range(1, 6)], [12, 63, 40, 25, 25], head=1, align=("center",), height=8)
    d.p(bold("TỔ CHỨC THỰC HIỆN"), num=(n, 0), before=8)
    for x in ("[Đơn vị chủ trì và nhiệm vụ.]", "[Đơn vị phối hợp và nhiệm vụ.]", "[Chế độ báo cáo.]"):
        d.p(x, num=(n, 1), align="both")
    sign(d, "[CHỨC VỤ CỦA NGƯỜI KÝ]", to=("[Cấp trên] (để báo cáo);", "Các đơn vị thực hiện;", "Lưu: VT."))
    return d


def giay_moi():
    d = paper("Giấy mời")
    head(d, "Số: [..]/GM-[viết tắt đơn vị]")
    d.p(bold("GIẤY MỜI"), align="center", before=8, after=0)
    d.p(bold("[Tên cuộc họp, buổi làm việc]"), align="center", after=0)
    d.body.append(_line())
    d.p("[Tên đơn vị mời] trân trọng kính mời: [Tên người hoặc đơn vị được mời]", align="both", first=10, before=10)
    for a, b in (("Tới dự: ", "[nội dung cuộc họp]."), ("Chủ trì: ", "[họ tên, chức vụ]."), ("Thời gian: ", "[..] giờ [..] phút, ngày [..] tháng [..] năm 20[..]."), ("Địa điểm: ", "[phòng họp, địa chỉ]."), ("Tài liệu: ", "[tài liệu gửi kèm hoặc cần chuẩn bị]."), ("Liên hệ: ", "[họ tên, số điện thoại].")):
        text(d, (bold(a), b))
    text(d, "Sự có mặt của [Ông/Bà] góp phần vào thành công của cuộc họp./.")
    sign(d, "[CHỨC VỤ CỦA NGƯỜI KÝ]", to=("Như trên;", "Lưu: VT."))
    return d


def bien_ban_hop():
    d = paper("Biên bản họp")
    numbered(d)
    head(d, "Số: [..]/BB-[viết tắt đơn vị]", date="")
    d.p(bold("BIÊN BẢN HỌP"), align="center", before=8, after=0)
    d.p(bold("[Nội dung cuộc họp]"), align="center", after=0)
    d.body.append(_line())
    for i, (a, b) in enumerate((("Thời gian bắt đầu: ", "[..] giờ [..] phút, ngày [..] tháng [..] năm 20[..]"), ("Địa điểm: ", "[nơi họp]"), ("Chủ trì: ", "[họ tên, chức vụ]"), ("Thư ký: ", "[họ tên, chức vụ]"), ("Thành phần dự họp: ", "[..] người, có danh sách kèm theo"), ("Vắng mặt: ", "[họ tên, lý do]"))):
        text(d, (bold(a), b + "."), before=10 if not i else None)
    d.p(bold("Nội dung"), before=6)
    text(d, "[Tóm tắt báo cáo hoặc vấn đề được trình bày.]", "[Ý kiến của từng người, ghi rõ họ tên.]")
    d.p(bold("Kết luận"), before=6)
    d.table([["TT", "Việc được giao", "Người thực hiện", "Thời hạn"]] + [[str(i), "", "", ""] for i in range(1, 5)], [12, 85, 40, 28], head=1, align=("center",), height=8)
    text(d, "Cuộc họp kết thúc lúc [..] giờ [..] phút cùng ngày. Biên bản đã được đọc cho mọi người cùng nghe và thống nhất./.", before=8)
    parties(d, "THƯ KÝ", "CHỦ TRÌ")
    return d


# ---------- hợp đồng và giấy tờ giữa các bên ----------
def _side(d, name, *more):
    d.p(bold(f"{name}: "), "[Tên đầy đủ]", before=4, after=2)
    for x in ("Địa chỉ", "Mã số thuế / Số căn cước", "Điện thoại", *more):
        d.p(f"{x}: [..]", left=10, after=2)


def _article(d, n, title, *lines):
    d.p(bold(f"Điều {n}. {title}"), before=6, after=3, keep=1)
    for i, x in enumerate(lines, 1):
        d.p(f"{n}.{i}. {x}", align="both", after=3)


def hop_dong_mua_ban():
    d = paper("Hợp đồng mua bán hàng hóa", size=13)
    d.head("footer", "default", para("Trang ", _field("PAGE", "1"), "/", _field("NUMPAGES", "3"), align="center"))
    nation(d, "HỢP ĐỒNG MUA BÁN HÀNG HÓA", "Số: [..]/20[..]/HĐMB")
    text(d, "Căn cứ Bộ luật Dân sự và Luật Thương mại hiện hành; căn cứ nhu cầu và khả năng của hai bên, hôm nay, ngày [..] tháng [..] năm 20[..], tại [địa điểm], chúng tôi gồm:")
    _side(d, "BÊN BÁN (Bên A)", "Tài khoản", "Người đại diện, chức vụ")
    _side(d, "BÊN MUA (Bên B)", "Tài khoản", "Người đại diện, chức vụ")
    text(d, "Hai bên thống nhất ký hợp đồng với các điều khoản sau:", before=6)
    _article(d, 1, "Hàng hóa và giá", "Bên A bán cho Bên B các mặt hàng sau:")
    rows = [["TT", "Tên hàng, quy cách", "ĐVT", "Số lượng", "Đơn giá", "Thành tiền"]] + [[str(i), "", "", "", "", ""] for i in range(1, 5)]
    rows += [[Cell(t, b=1, span=5, align=RIGHT), ""] for t in ("Cộng tiền hàng", "Thuế giá trị gia tăng", "Tổng cộng")]
    d.table(rows, [11, 60, 16, 22, 26, 30], head=1, align=("center", "", "center", RIGHT, RIGHT, RIGHT), height=7)
    d.p("Bằng chữ: [số tiền viết bằng chữ].", before=4)
    _article(d, 2, "Chất lượng và bao gói", "Hàng mới 100%, đúng quy cách đã nêu ở Điều 1, có chứng từ về nguồn gốc.", "[Yêu cầu về bao gói, nhãn, hạn dùng.]")
    _article(d, 3, "Giao nhận", "Thời gian giao: [..]. Địa điểm giao: [..].", "Chi phí vận chuyển, bốc xếp do Bên [..] chịu.", "Hai bên kiểm số lượng, chất lượng khi giao và ký biên bản. Bên B có quyền từ chối phần hàng không đúng hợp đồng.")
    _article(d, 4, "Thanh toán", "Bên B trả trước [..]% trong [..] ngày sau khi ký, phần còn lại trong [..] ngày sau khi nhận đủ hàng và hóa đơn.", "Hình thức: [tiền mặt hoặc chuyển khoản].", "Quá hạn, Bên B trả thêm lãi [..]% một tháng trên số tiền chậm trả.")
    _article(d, 5, "Bảo hành", "Thời hạn bảo hành: [..] tháng kể từ ngày giao.", "Bên A sửa chữa hoặc đổi hàng trong [..] ngày kể từ khi nhận được thông báo.")
    _article(d, 6, "Phạt vi phạm và tranh chấp", "Bên vi phạm chịu phạt [..]% giá trị phần nghĩa vụ bị vi phạm và bồi thường thiệt hại thực tế, theo mức tối đa mà pháp luật cho phép.", "Tranh chấp được giải quyết trước hết bằng thương lượng; không thành thì đưa ra Tòa án có thẩm quyền.")
    _article(d, 7, "Điều khoản chung", "Hợp đồng có hiệu lực từ ngày ký. Mọi sửa đổi phải lập thành văn bản có chữ ký của hai bên.", "Hợp đồng gồm [..] trang, lập thành [..] bản có giá trị như nhau, mỗi bên giữ [..] bản.")
    d.p("", after=6)
    parties(d, "ĐẠI DIỆN BÊN A", "ĐẠI DIỆN BÊN B")
    return d


def _field(code, shown):
    from papers.word import field
    return field(code, shown)


def hop_dong_dich_vu():
    d = paper("Hợp đồng dịch vụ", size=13)
    d.head("footer", "default", para("Trang ", _field("PAGE", "1"), "/", _field("NUMPAGES", "2"), align="center"))
    nation(d, "HỢP ĐỒNG DỊCH VỤ", "Số: [..]/20[..]/HĐDV")
    text(d, "Hôm nay, ngày [..] tháng [..] năm 20[..], tại [địa điểm], chúng tôi gồm:")
    _side(d, "BÊN THUÊ DỊCH VỤ (Bên A)", "Người đại diện, chức vụ")
    _side(d, "BÊN CUNG CẤP DỊCH VỤ (Bên B)", "Người đại diện, chức vụ")
    _article(d, 1, "Công việc", "Bên B thực hiện cho Bên A: [mô tả công việc, phạm vi, kết quả phải bàn giao].", "Thời gian thực hiện: từ ngày [..] đến ngày [..].", "Địa điểm: [..].")
    _article(d, 2, "Phí dịch vụ và thanh toán", "Phí dịch vụ: [..] đồng (bằng chữ: [..]), [đã gồm / chưa gồm] thuế giá trị gia tăng.", "Bên A thanh toán làm [..] đợt: [mốc và số tiền từng đợt].")
    _article(d, 3, "Trách nhiệm của Bên A", "Cung cấp đủ thông tin, tài liệu, điều kiện làm việc cần thiết.", "Nghiệm thu trong [..] ngày sau khi nhận bàn giao và thanh toán đúng hạn.")
    _article(d, 4, "Trách nhiệm của Bên B", "Làm đúng nội dung, chất lượng, thời hạn; sửa lỗi do mình gây ra mà không tính thêm phí.", "Giữ bí mật thông tin của Bên A, kể cả sau khi hợp đồng kết thúc.")
    _article(d, 5, "Chấm dứt hợp đồng", "Bên muốn chấm dứt trước hạn phải báo bằng văn bản trước [..] ngày và thanh toán phần việc đã hoàn thành.")
    _article(d, 6, "Điều khoản chung", "Hai bên thương lượng khi có vướng mắc; không thành thì đưa ra Tòa án có thẩm quyền.", "Hợp đồng lập thành [..] bản có giá trị như nhau, có hiệu lực từ ngày ký.")
    d.p("", after=6)
    parties(d, "ĐẠI DIỆN BÊN A", "ĐẠI DIỆN BÊN B")
    return d


def hop_dong_thue_nha():
    d = paper("Hợp đồng thuê nhà", size=12.5, line=1.05, after=4)
    nation(d, "HỢP ĐỒNG THUÊ NHÀ")
    text(d, "Hôm nay, ngày [..] tháng [..] năm 20[..], tại [địa điểm], chúng tôi gồm:")
    _side(d, "BÊN CHO THUÊ (Bên A)")
    _side(d, "BÊN THUÊ (Bên B)")
    _article(d, 1, "Nhà cho thuê", "Địa chỉ: [..]. Diện tích sử dụng: [..] m². Mục đích thuê: [ở / kinh doanh].", "Tài sản kèm theo: [danh sách hoặc biên bản bàn giao đính kèm].")
    _article(d, 2, "Thời hạn, giá thuê, đặt cọc", "Thời hạn thuê: [..] tháng, từ ngày [..] đến ngày [..].", "Giá thuê: [..] đồng một tháng (bằng chữ: [..]), trả vào ngày [..] hằng tháng.", "Tiền điện, nước, mạng và phí khác do Bên [..] trả theo thực tế.", "Tiền đặt cọc: [..] đồng, hoàn lại khi hết hạn thuê sau khi trừ các khoản còn nợ và hư hỏng do Bên B gây ra.")
    _article(d, 3, "Trách nhiệm của Bên A", "Giao nhà đúng hiện trạng và đúng ngày; bảo đảm quyền sử dụng ổn định của Bên B.", "Sửa chữa hư hỏng không do Bên B gây ra trong [..] ngày kể từ khi được báo.")
    _article(d, 4, "Trách nhiệm của Bên B", "Dùng nhà đúng mục đích, giữ gìn tài sản, trả tiền đúng hạn.", "Không tự ý sửa kết cấu hoặc cho người khác thuê lại khi chưa có đồng ý bằng văn bản.")
    _article(d, 5, "Chấm dứt hợp đồng", "Bên muốn chấm dứt trước hạn phải báo trước [..] ngày. Bên vi phạm chịu [mức phạt, xử lý tiền cọc].")
    text(d, "Hợp đồng lập thành [..] bản có giá trị như nhau, mỗi bên giữ [..] bản.", before=6)
    parties(d, "BÊN CHO THUÊ", "BÊN THUÊ")
    return d


def bien_ban_ban_giao():
    d = paper("Biên bản bàn giao", size=13)
    nation(d, "BIÊN BẢN BÀN GIAO [TÀI SẢN, HỒ SƠ, CÔNG VIỆC]")
    text(d, "Hôm nay, lúc [..] giờ [..], ngày [..] tháng [..] năm 20[..], tại [địa điểm], chúng tôi gồm:")
    _side(d, "BÊN GIAO")
    _side(d, "BÊN NHẬN")
    text(d, "Hai bên cùng kiểm và bàn giao các mục sau:", before=6)
    d.table([["TT", "Tên, quy cách", "ĐVT", "Số lượng", "Tình trạng", "Ghi chú"]] + [[str(i), "", "", "", "", ""] for i in range(1, 9)], [11, 60, 16, 20, 32, 26], head=1, align=("center", "", "center", RIGHT), height=8)
    text(d, "Kể từ khi ký biên bản, bên nhận chịu trách nhiệm quản lý các mục đã nhận. Biên bản lập thành 02 bản, mỗi bên giữ 01 bản.", before=8)
    parties(d, "BÊN GIAO", "BÊN NHẬN")
    return d


def giay_uy_quyen():
    d = paper("Giấy ủy quyền", size=13.5)
    nation(d, "GIẤY ỦY QUYỀN", date="[Địa danh], ngày [..] tháng [..] năm 20[..]")
    for a in ("BÊN ỦY QUYỀN", "BÊN ĐƯỢC ỦY QUYỀN"):
        d.p(bold(a), before=6)
        blanks(d, "Họ và tên", "Ngày sinh", "Số căn cước, ngày cấp", "Nơi cư trú", "Điện thoại")
    d.p(bold("NỘI DUNG ỦY QUYỀN"), before=6)
    text(d, "[Ghi rõ từng việc được làm thay, ở đâu, với cơ quan hoặc người nào.]", "Thời hạn ủy quyền: từ ngày [..] đến ngày [..].", "Người được ủy quyền [được / không được] ủy quyền lại cho người khác.",
         "Hai bên cam kết thông tin trên là đúng và chịu trách nhiệm trước pháp luật về nội dung ủy quyền này.")
    parties(d, "BÊN ỦY QUYỀN", "BÊN ĐƯỢC ỦY QUYỀN")
    return d


def giay_bien_nhan():
    d = paper("Giấy biên nhận tiền", size=13.5)
    nation(d, "GIẤY BIÊN NHẬN TIỀN")
    for a in ("NGƯỜI GIAO TIỀN", "NGƯỜI NHẬN TIỀN"):
        d.p(bold(a), before=6)
        blanks(d, "Họ và tên", "Số căn cước, ngày cấp", "Nơi cư trú", "Điện thoại")
    d.p(bold("NỘI DUNG"), before=6)
    blanks(d, "Số tiền đã nhận", "Bằng chữ", "Lý do", "Hình thức (tiền mặt, chuyển khoản)")
    text(d, "Hai bên đã đếm đủ tiền, tự nguyện ký tên dưới đây. Giấy lập thành 02 bản, mỗi bên giữ 01 bản.", before=4)
    d.p(run("[Địa danh], ngày [..] tháng [..] năm 20[..]", i=1), align=RIGHT)
    parties(d, "NGƯỜI GIAO", "NGƯỜI NHẬN", "NGƯỜI LÀM CHỨNG")
    return d


# ---------- đơn, giấy tờ cá nhân ----------
def _request(title, to, about, *more, fields=("Tôi tên là", "Chức vụ", "Bộ phận", "Điện thoại")):
    d = paper(title, size=13.5)
    nation(d, title.upper(), date="[Địa danh], ngày [..] tháng [..] năm 20[..]")
    d.p(bold("Kính gửi: "), to, align="center", after=8)
    blanks(d, *fields)
    text(d, *about, before=4)
    text(d, *more)
    return d


def don_nghi_phep():
    d = _request("Đơn xin nghỉ phép", "[Ban Giám đốc, phòng Nhân sự, trưởng bộ phận]", ("Tôi làm đơn này xin được nghỉ [..] ngày, từ ngày [..] đến hết ngày [..].", "Lý do: [..]."),
                 "Trong thời gian nghỉ, tôi đã bàn giao công việc cho [họ tên, bộ phận]. Khi cần, có thể liên hệ tôi qua số điện thoại trên.", "Kính mong được chấp thuận. Tôi xin trân trọng cảm ơn.")
    parties(d, "NGƯỜI DUYỆT", "TRƯỞNG BỘ PHẬN", "NGƯỜI LÀM ĐƠN")
    return d


def de_nghi_thanh_toan():
    d = _request("Giấy đề nghị thanh toán", "[Ban Giám đốc, phòng Kế toán]", ("Đề nghị thanh toán các khoản sau:",), fields=("Tôi tên là", "Bộ phận", "Nội dung thanh toán"))
    rows = [["TT", "Nội dung chi", "Số chứng từ", "Ngày", "Số tiền"]] + [[str(i), "", "", "", ""] for i in range(1, 6)] + [[Cell("Tổng cộng", b=1, span=4, align=RIGHT), ""]]
    d.table(rows, [12, 70, 30, 23, 30], head=1, align=("center", "", "center", "center", RIGHT), height=8)
    d.p("Bằng chữ: [số tiền viết bằng chữ].", before=6)
    d.p("Hình thức nhận: [tiền mặt / chuyển khoản, tên ngân hàng, số tài khoản]. Kèm theo [..] chứng từ gốc.")
    parties(d, "GIÁM ĐỐC", "KẾ TOÁN", "NGƯỜI ĐỀ NGHỊ")
    return d


def don_xin_viec():
    d = _request("Đơn xin việc", "[Tên công ty, phòng Nhân sự]", ("Qua [nguồn tin], tôi được biết Quý công ty đang cần tuyển vị trí [tên vị trí]. Tôi nhận thấy mình phù hợp và xin ứng tuyển vị trí này.",),
                 "Tôi đã có [..] năm làm [công việc], từng [kết quả nổi bật, có số liệu].", "Tôi thành thạo [kỹ năng, phần mềm, ngoại ngữ].", "Tôi mong có dịp trao đổi trực tiếp với Quý công ty và có thể nhận việc từ ngày [..]. Xin trân trọng cảm ơn.",
                 fields=("Tôi tên là", "Ngày sinh", "Nơi ở hiện tại", "Điện thoại, thư điện tử", "Trình độ, chuyên ngành"))
    place(d, [[[], [c(bold("NGƯỜI LÀM ĐƠN"), before=12), c(run("(Ký, ghi rõ họ tên)", i=1, size=12)), c(""), c(""), c(""), c("[Họ và tên]")]]], (82, 83), gap=0)
    return d


def so_yeu_ly_lich():
    d = paper("Hồ sơ cá nhân", size=11.5, font="Arial", margins=(18, 18, 18, 18), after=4, line=1.1)
    d.headings(sizes=(13, 12), color=GREEN)
    d.p(bold("[HỌ VÀ TÊN]", size=24, color=GREEN), after=0)
    d.p(run("[Vị trí ứng tuyển]", size=13), after=6)
    d.p("[Số điện thoại]  |  [Thư điện tử]  |  [Nơi ở]  |  Sinh ngày [../../....]", after=8, edges=(("bottom", "single", 8),))
    bullet = d.list(("bullet", "\uf0b7", 6, 5))
    d.h(1, "Mục tiêu")
    d.p("[Hai đến ba câu: bạn là ai, giỏi việc gì, muốn đóng góp gì ở vị trí này.]")
    d.h(1, "Kinh nghiệm")
    for x in range(2):
        d.p(bold("[Chức danh], [Tên công ty]"), "\t[tháng/năm] - [tháng/năm]", tabs=[(174, "right", "")], after=2, keep=1)
        for y in ("[Việc chính đã làm.]", "[Kết quả có số liệu, ví dụ: tăng doanh số 20% trong 6 tháng.]"):
            d.p(y, num=(bullet, 0), after=2)
        d.p("", after=2)
    d.h(1, "Học vấn")
    d.p(bold("[Bằng cấp, chuyên ngành], [Tên trường]"), "\t[năm] - [năm]", tabs=[(174, "right", "")])
    d.h(1, "Kỹ năng")
    for x in ("[Chuyên môn]", "[Phần mềm]", "[Ngoại ngữ, chứng chỉ]"):
        d.p(x, num=(bullet, 0), after=2)
    d.h(1, "Người tham khảo")
    d.p("[Họ tên, chức vụ, số điện thoại]")
    return d


def thu_ngo():
    d = paper("Thư ngỏ", size=12.5, font="Arial", margins=(20, 20, 20, 25), after=7)
    place(d, [[[para(bold("[TÊN CÔNG TY]", size=16, color=GREEN), after=0), para(run("[Ngành nghề, khẩu hiệu]", size=10.5), after=0)],
               [para(run("[Địa chỉ]", size=10), align=RIGHT, after=0), para(run("[Điện thoại]  |  [Thư điện tử]", size=10), align=RIGHT, after=0), para(run("[Trang web]", size=10), align=RIGHT, after=0)]]], (85, 80))
    d.p(run("[Địa danh], ngày [..] tháng [..] năm 20[..]", i=1), align=RIGHT, before=6)
    d.p(bold("Kính gửi: "), "Quý khách hàng, Quý đối tác", before=6)
    for x in ("[Tên công ty] xin gửi tới Quý khách lời chào trân trọng.", "Chúng tôi chuyên cung cấp [sản phẩm, dịch vụ] với [số năm] năm kinh nghiệm, đã phục vụ [số khách hàng, tên khách hàng tiêu biểu].", "Khi hợp tác với chúng tôi, Quý khách nhận được:"):
        d.p(x, align="both")
    bullet = d.list(("bullet", "\uf0b7", 8, 5))
    for x in ("[Lợi ích thứ nhất: giá, thời gian, chất lượng.]", "[Lợi ích thứ hai: bảo hành, giao hàng.]", "[Lợi ích thứ ba: hỗ trợ sau bán.]"):
        d.p(x, num=(bullet, 0), after=3)
    d.p("Bảng giá và danh mục gửi kèm thư này. Rất mong được phục vụ Quý khách.", align="both", before=4)
    d.p("Trân trọng,", before=6)
    d.p(bold("[Họ và tên]"), after=0, before=40)
    d.p("[Chức vụ], [Tên công ty]")
    return d


# (mã, nhóm, tên hiện ở trang Mẫu, hàm dựng)
DOCS = [
    ("vi-cong-van", "hành chính", "Công văn", cong_van), ("vi-to-trinh", "hành chính", "Tờ trình", to_trinh), ("vi-quyet-dinh", "hành chính", "Quyết định", quyet_dinh), ("vi-thong-bao", "hành chính", "Thông báo", thong_bao),
    ("vi-ke-hoach", "hành chính", "Kế hoạch", ke_hoach), ("vi-giay-moi", "hành chính", "Giấy mời", giay_moi), ("vi-bien-ban-hop", "hành chính", "Biên bản họp", bien_ban_hop),
    ("vi-hop-dong-mua-ban", "hợp đồng", "Hợp đồng mua bán", hop_dong_mua_ban), ("vi-hop-dong-dich-vu", "hợp đồng", "Hợp đồng dịch vụ", hop_dong_dich_vu), ("vi-hop-dong-thue-nha", "hợp đồng", "Hợp đồng thuê nhà", hop_dong_thue_nha),
    ("vi-bien-ban-ban-giao", "hợp đồng", "Biên bản bàn giao", bien_ban_ban_giao), ("vi-giay-uy-quyen", "hợp đồng", "Giấy ủy quyền", giay_uy_quyen), ("vi-giay-bien-nhan", "hợp đồng", "Giấy biên nhận tiền", giay_bien_nhan),
    ("vi-don-nghi-phep", "đơn từ", "Đơn xin nghỉ phép", don_nghi_phep), ("vi-de-nghi-thanh-toan", "đơn từ", "Giấy đề nghị thanh toán", de_nghi_thanh_toan), ("vi-don-xin-viec", "đơn từ", "Đơn xin việc", don_xin_viec),
    ("vi-ho-so-ca-nhan", "đơn từ", "Hồ sơ cá nhân (CV)", so_yeu_ly_lich), ("vi-thu-ngo", "kinh doanh", "Thư ngỏ", thu_ngo),
]
