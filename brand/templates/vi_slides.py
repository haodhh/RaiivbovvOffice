# SPDX-License-Identifier: AGPL-3.0-only
"""Mẫu trình chiếu tiếng Việt. Chữ nằm trong khung của bố cục nên đổi chủ đề, đổi phông một lần là cả bài theo."""
from papers.sheets import small_book
from papers.slides import Deck

GREEN, TEAL, SAND, INK = "0B5A4C", "1F8A70", "EAF6F2", "22302C"
COLORS = (("accent1", GREEN), ("accent2", TEAL), ("accent3", "E0A030"), ("accent4", "C2543A"), ("dk2", GREEN))


def deck(title):
    return Deck(title, font="Arial", colors=COLORS)


def cover(d, title, sub):
    s = d.slide("title", title, sub)
    s.shapes[1] = s.shapes[1].replace("<a:pPr></a:pPr>", '<a:pPr marL="0" indent="0"><a:buNone/></a:pPr>', 1)      # phụ đề không có dấu đầu dòng
    s.text(0, 176, 338.7, 14.5, "", fill=GREEN, name="Dải màu")
    return s


def bar(s):
    s.text(0, 0, 6, 190.5, "", fill=GREEN, name="Dải màu")
    return s


def cards(s, items, y=62, h=88):
    """Các ô bằng nhau xếp ngang: tiêu đề và một câu."""
    gap, n = 8, len(items)
    w = (300 - gap * (n - 1)) / n
    for i, (a, b) in enumerate(items):
        x = 20 + i * (w + gap)
        s.text(x, y, w, h, [[(a, dict(b=1, size=20, color=GREEN))], [(b, dict(size=16, color=INK))]], shape="roundRect", fill=SAND, name=f"Ô {i + 1}")


def gioi_thieu():
    d = deck("Giới thiệu công ty")
    cover(d, "[TÊN CÔNG TY]", "[Một câu nói rõ công ty làm gì cho ai]")
    bar(d.slide("content", "Về chúng tôi", ["Thành lập năm [..], trụ sở tại [..]", "[Số] nhân viên, [số] chi nhánh", "Lĩnh vực: [..]", "Điều chúng tôi làm tốt nhất: [..]"]))
    cards(bar(d.slide("only", "Sản phẩm, dịch vụ")), [("[Sản phẩm 1]", "[Lợi ích chính cho khách hàng]"), ("[Sản phẩm 2]", "[Lợi ích chính cho khách hàng]"), ("[Sản phẩm 3]", "[Lợi ích chính cho khách hàng]")])
    s = bar(d.slide("only", "Những con số"))
    for i, (a, b) in enumerate((("[..]+", "khách hàng"), ("[..]", "năm kinh nghiệm"), ("[..]%", "khách quay lại"))):
        s.text(20 + i * 102, 70, 96, 70, [[(a, dict(b=1, size=54, color=TEAL))], [(b, dict(size=18, color=INK))]], name=f"Số {i + 1}")
    s = bar(d.slide("only", "Cách chúng tôi làm việc"))
    for i, t in enumerate(("Khảo sát", "Đề xuất", "Thực hiện", "Bảo hành")):
        s.text(18 + i * 76, 78, 80, 38, [[(t, dict(b=1, size=18, color="FFFFFF"))]], shape="homePlate" if not i else "chevron", fill=GREEN if i % 2 == 0 else TEAL, name=f"Bước {i + 1}", anchor="ctr")
    s = bar(d.slide("only", "Bảng giá tham khảo"))
    s.table(20, 50, [120, 90, 90], 15, [["Gói dịch vụ", "Nội dung", "Giá"], ["[Gói cơ bản]", "[..]", "[..] đồng"], ["[Gói tiêu chuẩn]", "[..]", "[..] đồng"], ["[Gói cao cấp]", "[..]", "[..] đồng"]])
    bar(d.slide("content", "Liên hệ", ["Điện thoại: [..]", "Thư điện tử: [..]", "Địa chỉ: [..]", "Trang web: [..]"]))
    return d


def bao_cao():
    d = deck("Báo cáo công việc")
    cover(d, "BÁO CÁO CÔNG VIỆC", "[Phòng, ban]  -  Tháng [..] năm 20[..]")
    bar(d.slide("content", "Kết quả chính", ["[Kết quả 1, có số liệu so với kế hoạch]", "[Kết quả 2]", "[Kết quả 3]"]))
    s = bar(d.slide("only", "Số liệu"))
    cats, plan, real = ["Tháng 1", "Tháng 2", "Tháng 3", "Tháng 4"], [100, 110, 120, 130], [96, 118, 125, 121]
    s.chart(20, 42, 298, 135, "bar", "Kế hoạch và thực hiện", cats, [("Kế hoạch", plan), ("Thực hiện", real)], small_book("Số liệu", ["", "Kế hoạch", "Thực hiện"], [[c, a, b] for c, a, b in zip(cats, plan, real)]))
    s = bar(d.slide("two", "Việc chưa xong", None))
    s.holder("", ["Việc còn lại", (1, "[Tên việc]"), (1, "[Tên việc]")], idx=1, name="Bên trái")
    s.holder("", ["Nguyên nhân, cách xử lý", (1, "[Nguyên nhân]"), (1, "[Cách xử lý]")], idx=2, name="Bên phải")
    s = bar(d.slide("only", "Kế hoạch kỳ tới"))
    s.table(20, 48, [130, 80, 88], 15, [["Việc", "Người phụ trách", "Hạn xong"], ["[..]", "[..]", "[..]"], ["[..]", "[..]", "[..]"], ["[..]", "[..]", "[..]"], ["[..]", "[..]", "[..]"]])
    bar(d.slide("content", "Đề xuất", ["[Điều cần được duyệt hoặc hỗ trợ]", "[Lý do và lợi ích]"]))
    return d


def bai_giang():
    d = deck("Bài giảng")
    cover(d, "[TÊN BÀI HỌC]", "Môn [..]  -  Lớp [..]  -  Giáo viên: [..]")
    bar(d.slide("content", "Mục tiêu", ["Biết: [..]", "Hiểu: [..]", "Vận dụng: [..]"]))
    bar(d.slide("content", "Khởi động", ["[Câu hỏi hoặc tình huống dẫn vào bài]", "[Tranh, ảnh, đoạn phim: dùng thẻ Chèn]"]))
    bar(d.slide("content", "1. [Nội dung thứ nhất]", ["[Ý chính]", (1, "[Giải thích, ví dụ]"), "[Ý chính]", (1, "[Giải thích, ví dụ]")]))
    s = bar(d.slide("two", "2. [Nội dung thứ hai]", None))
    s.holder("", ["[Khái niệm A]", (1, "[Đặc điểm]"), (1, "[Ví dụ]")], idx=1, name="Bên trái")
    s.holder("", ["[Khái niệm B]", (1, "[Đặc điểm]"), (1, "[Ví dụ]")], idx=2, name="Bên phải")
    bar(d.slide("content", "Luyện tập", ["[Câu hỏi]", (1, "A. [..]"), (1, "B. [..]"), (1, "C. [..]"), (1, "D. [..]")]))
    bar(d.slide("content", "Ghi nhớ", ["[Điều quan trọng nhất của bài]"]))
    bar(d.slide("content", "Dặn dò", ["Làm bài tập: [..]", "Chuẩn bị bài sau: [..]"]))
    return d


SLIDES = [("vi-gioi-thieu-cong-ty", "kinh doanh", "Giới thiệu công ty", gioi_thieu), ("vi-bao-cao-cong-viec", "công việc", "Báo cáo công việc", bao_cao), ("vi-bai-giang", "giáo dục", "Bài giảng", bai_giang)]
