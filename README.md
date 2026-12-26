# RaiivbovvOffice

Bộ văn phòng cho Windows, chạy ngay trên máy và không cần tài khoản: Văn bản, Bảng tính, Trình chiếu và PDF.
Mở và lưu DOCX, XLSX, PPTX, ODF và PDF. Giao diện có tiếng Việt, tiếng Séc, tiếng Anh và nhiều tiếng khác.

> **Tình trạng:** bản thử 0.0.1, chưa dùng cho công việc thật.

RaiivbovvOffice là bản sửa đổi của [Euro-Office Desktop Editors](https://github.com/Euro-Office/DesktopEditors).
Euro-Office dựa trên phần mềm ONLYOFFICE gốc do Ascensio System SIA phát triển. Dự án này không thuộc, không được
bảo trợ và không được xác nhận bởi Ascensio System SIA hay dự án Euro-Office. ONLYOFFICE là nhãn hiệu của
Ascensio System SIA.

*RaiivbovvOffice is a modified version of Euro-Office, which is based on the original ONLYOFFICE software developed by
Ascensio System SIA. It is not affiliated with, endorsed by, or sponsored by either of them.*

## Kho này có gì

Mã gốc không nằm ở đây. Kho chỉ giữ phần khác biệt, và mỗi lần dựng sẽ lấy Euro-Office đúng commit đã ghim.

| Thư mục | Nội dung |
|---|---|
| `brand/brand.json` | Tên, địa chỉ, mã định danh, commit Euro-Office đang dùng |
| `brand/svg`, `brand/files` | Logo gốc và mọi hình, tệp thay thế, đặt đúng đường dẫn của mã gốc |
| `patches/` | Bản vá cho những chỗ cần đổi cách hoạt động |
| `tools/` | Lấy mã gốc, áp thương hiệu, dựng lại hình, kiểm tra gói |
| `tests/` | Bộ thử của công cụ, và `tests/m0` để thử bản đã dựng |
| `legal/MODIFICATIONS.txt` | Danh sách thay đổi kèm ngày, đi cùng mọi bản phát hành |

## Khác gì với Euro-Office

- Tên, logo, mã định danh và thư mục dữ liệu riêng, nên cài song song được với Euro-Office và ONLYOFFICE.
- Bộ cài không tự giành quyền mở loại tệp nào. Chỉ loại tệp bạn chọn mới đổi chương trình mở.
- Khởi động không gọi tới máy chủ mẫu trực tuyến, và trình duyệt nhúng không tự gửi yêu cầu nền.
- Gõ tiếng Việt bằng UniKey trong Bảng tính không bị lặp chữ khi ô đang hiện gợi ý.

## Dựng

GitHub Actions dựng bản Windows x64 theo [`build.yml`](.github/workflows/build.yml), không cần khóa bí mật nào.
Kết quả là một tệp ZIP chạy không cần cài và một bộ cài.

Sau mỗi lần dựng, [`try-build.yml`](.github/workflows/try-build.yml) cài bản đó lên một máy Windows sạch, bấm theo mặc định,
kiểm tra liên kết tệp, rồi mở, gõ, lưu và đo mạng trên bản đã cài. Chạy bộ thử đó tại máy:

```sh
python tests/m0/make_samples.py mau
node tests/m0/run_app.mjs "C:/Program Files/RaiivbovvOffice/DesktopEditors" mau ket-qua
```

Thêm `--unikey telex` để gõ bằng chính UniKey hoặc EVKey đang bật trên máy.

Kiểm tra bản vá tại máy (cần Git và Python 3.9 trở lên):

```sh
python -m unittest discover -s tests
bash tools/fetch_upstream.sh upstream --light
python tools/apply_brand.py upstream --check
```

### Chuyển sang bản Euro-Office mới

1. Đổi `upstream_commit` và `editors_version` trong `brand/brand.json`.
2. Lấy lại mã với `--light` rồi chạy `apply_brand.py --check`. Công cụ chỉ ra từng chỗ mã gốc đã khác.
3. Sửa `tools/brand/rules.py` hoặc bản vá cho khớp, ghi vào `legal/MODIFICATIONS.txt`, rồi đẩy lên để dựng.

Vẽ lại hình sau khi sửa `tools/brand/render_brand.py` (cần Pillow và Edge hoặc Chrome, phông Open Sans lấy từ `core-fonts`):

```sh
python tools/brand/render_brand.py --fonts upstream/core-fonts/opensans
```

## Giấy phép

[AGPL-3.0-only](LICENSE) kèm các điều khoản bổ sung trong cùng tệp. Biểu tượng, hình minh họa và tài liệu lấy từ bản gốc
dùng [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Chữ trong logo dùng nét của phông Open Sans
(Apache-2.0).

Giấy phép không cho quyền dùng tên và logo ONLYOFFICE, Euro-Office. Ai phát hành bản sửa đổi của RaiivbovvOffice cũng
nên dùng tên và logo khác.
