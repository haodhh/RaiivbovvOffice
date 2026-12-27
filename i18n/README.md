# Bản dịch

Bản gốc dịch được khoảng một nửa giao diện sang tiếng Việt, nhiều chỗ sai nghĩa. Thư mục này giữ phần còn thiếu và phần sửa lại.
Mỗi ngôn ngữ một thư mục, đặt tên theo mã ngôn ngữ của bản gốc.

| Tệp | Nội dung |
|---|---|
| `editors.json` | câu tiếng Anh → bản dịch, cho những khóa mà bản gốc chưa có |
| `corrections.json` | câu tiếng Anh → bản dịch thay cho bản gốc; `null` là giữ bản gốc, vì câu này đổi nghĩa theo chỗ dùng |
| `keys.json` | khóa → bản dịch, khi cùng một câu tiếng Anh phải dịch khác nhau |
| `desktop.json` | câu tiếng Anh → bản dịch của hộp thoại và cửa sổ gốc của Windows |
| `start.json` | khóa → bản dịch của trang chủ |
| `installer.json` | khóa → bản dịch của bộ cài |

`tools/apply_brand.py` ghép các tệp này vào mã gốc lúc dựng, qua `tools/brand/translations.py`. Lượt dựng dừng lại khi có câu chưa dịch,
khi bản dịch thiếu chỗ trống (`{0}`, `%1`, `$1`) hoặc thẻ HTML, và khi có mục không còn dùng tới. Những bản dịch cũ được sửa cách gọi cho thống
nhất: tệp, liên kết, nhận xét, máy chủ. Tệp `.qm` của Qt nằm sẵn trong mã gốc chứ không tạo ra lúc dựng, nên `tools/brand/qm.py` tạo lại
chúng từ `.ts`; kết quả giống từng byte với `lrelease` ở 37 trên 47 ngôn ngữ và cùng nội dung ở các ngôn ngữ còn lại.

Xem còn thiếu câu nào, sau khi nâng bản gốc:

    python tools/brand/translations.py <thư mục DesktopEditors đã áp thương hiệu>

Quy ước tiếng Việt: chữ thường giữa câu, dấu thanh đặt kiểu tùy, khóa, hòa; gọi là "tệp", "thư mục", "trang tính", "bảng tính",
"bản trình chiếu", "nhận xét", "liên kết"; không dùng "vui lòng".
