# 0001 · Sửa lỗi ở tầng nào

Ngày 27/12/2026. Tình trạng: đang áp dụng.

## Bối cảnh

RaiivbovvOffice không giữ mã của Euro-Office trong kho này. Mỗi lần dựng lấy mã gốc đúng commit đã ghim rồi áp phần khác biệt lên.
Phần lõi C++ (`core`) nặng nhất: dựng từ mã nguồn mất hơn một giờ, còn gói dựng sẵn thì tải vài phút. Trước nay công cụ cấm sửa
`core` hoàn toàn. Trong những lỗi đã gặp, ba lỗi chỉ sửa được trong `core`.

| Lỗi | Sửa ở đâu |
|---|---|
| Lặp chữ khi ô bảng tính hiện gợi ý | `patches/sdkjs` |
| Biểu đồ mất cột khi tệp ghi hai trục cùng một phía | `patches/sdkjs` |
| Tự đổi dấu gạch | `patches/web-apps` |
| Chữ gõ nhận ngôn ngữ của bàn phím | `patches/desktop-sdk`, `patches/desktop-apps` |
| Để lại `debug.log`; tham số gỡ lỗi bị lưu lại | `patches/desktop-sdk` |
| Lưu hỏng làm mất tài liệu mà ứng dụng vẫn báo đã lưu | `patches/desktop-sdk`, `brand/files/desktop-sdk` |
| Bản dịch thiếu và sai | `i18n/`, ghép vào lúc dựng bằng `tools/brand/translations.py` |
| Mẫu trống trỏ tới phần không có trong tệp | `brand/files/document-templates` |
| Đổi XLSX chưa có giá trị tính sẵn sang ODS thì ô công thức không có giá trị | Chưa sửa. Trong giao diện, tệp được tính lại trước khi lưu; dòng lệnh sẽ tính lại trước khi đổi |
| Lưu bảng tính làm mất hàng tiêu đề lặp khi in, trang ẩn sâu, dòng mới của mảng động; số trong biểu đồ bị cũ | `patches/sdkjs` |
| Mở một tài liệu mà hiện nội dung của tài liệu khác, vì thư mục làm việc trùng tên với một bản nháp còn sót | `patches/desktop-sdk`, hàm `NewFolder` trong `safesave.h` |
| Gõ liền tay không nghỉ thì bản nháp không bao giờ được ghi; tài liệu để yên vẫn dùng 7% một nhân | `patches/sdkjs` |
| Tài liệu có mật khẩu để lại bản đọc được sau khi tắt ngang | `patches/desktop-sdk` và `secretfile.h` |
| Tệp bị nơi khác sửa bị ghi đè không báo | `patches/desktop-sdk`, `patches/desktop-apps` |
| Chương trình tự ký thay người dùng để thành mặc định; gỡ xong không trả lại chương trình cũ | `patches/desktop-apps` |
| Trình chiếu có SmartArt thiếu dữ liệu trình bày không mở được | `patches/sdkjs` |
| Viền kép, chấm, gạch của đoạn, bảng, trang thành nét đơn khi hiện, in và lưu; hóa đơn khổ A5 mở ở chương trình khác thành A4 | `patches/sdkjs` |
| Ctrl+S ghi vào tệp giá trị khác trên màn hình khi máy để vùng Việt Nam: 05/01/2026 thành 1 tháng 5, "₫" thành "$", COUNTIF ra 0 | `patches/sdkjs` |
| Tệp yêu cầu tính lại khi mở (`fullCalcOnLoad`) hoặc đặt tính thủ công vẫn hiện số cũ | `patches/sdkjs` |
| **Cột lũy kế `SUM($G$2:G9)` giữ số cũ sau khi sửa một dòng, nếu nơi khác cũng cộng vùng đó; `SUM(G9:G$2)` kéo qua dòng cố định thì cả cột sai ngay khi mở** | `patches/sdkjs`: bộ máy báo thay đổi giữa các ô |
| Kết quả tự tràn (`FILTER`, `UNIQUE`…) đổi số dòng thì công thức biến thành chữ khi máy để vùng Việt Nam hoặc Séc | `patches/sdkjs` |
| Sắp xếp lẫn D với Đ, và thứ tự trong tệp khác trên màn hình | `patches/sdkjs` |
| Đang lọc mà gõ rồi Ctrl+Enter thì ghi đè cả dòng ẩn; hộp Sắp xếp quên dòng tiêu đề sau khi hoàn tác hoặc khi mở tệp đã từng sắp xếp | `patches/sdkjs` |
| Định dạng theo điều kiện chỉ ghi ở phần mở rộng của Excel 2010 nên trình khác không thấy | `patches/sdkjs`: màu đưa vào danh sách chung của `styles.xml` |
| Danh sách chọn, giới hạn nhập cũng vậy | **Chỉ có thể ở `core`** (`OOXML/XlsxFormat/Worksheets/DataValidation.cpp`) |
| CEILING, FLOOR số âm, MROUND trên 2 tỷ, VLOOKUP có dấu `*`, hàm thống kê lấy dữ liệu ở trang khác tính sai | `patches/sdkjs` |
| Mở rồi lưu CSV làm hỏng mã hàng, ngày, dấu ngăn cột, bảng mã, và chạy công thức lạ trong tệp | `brand/files/sdkjs/cell/model/TextFile.js` quyết định từng ô, `textfile.h` giữ dạng của tệp |
| Tệp chữ không ghi bảng mã bị mở bằng UTF-8 hoặc bảng mã của tệp trước, nên `Kód` hỏng ngay khi bấm Đồng ý; gõ chữ Việt vào tệp Windows-1250 rồi lưu thì thành dấu hỏi mà không báo | `brand/files/sdkjs/common/TextEncoding.js` đoán bảng mã theo chữ và tìm chữ không ghi được; `patches/sdkjs`, `patches/web-apps` hỏi trước khi lưu |
| Từ điển gạch đỏ "hóa, xóa, khóa, hủy, tùy" | `tools/brand/words.py`, bổ sung từ điển khi dựng |
| Thả tệp không hỗ trợ vào trang chủ thì không có gì xảy ra; thả một đoạn chữ thì mở lại tệp của lần thả trước | `patches/desktop-sdk` 0012, `patches/desktop-apps` 0010 |
| Bản nháp sau khi bị tắt ngang nằm lại mãi, danh sách không nói của tài liệu nào, lúc nào; bỏ khỏi danh sách là mất hẳn | `patches/desktop-sdk` 0013 và `drafts.h`, `patches/desktop-apps` 0011 |
| Trang tính không ghi lề, khổ giấy thì lưu xong bị thêm lề và khổ giấy, nên trong WPS và trình khác chữ chạy sang trang khác | `patches/sdkjs` 0027 |
| Lưu DOCX thêm một màu nét mặc định ngẫu nhiên cho hình cũ | **Chỉ có thể ở `core`** (`OOXML/Common/SimpleTypes_Shared.cpp`) |
| Lưu bài trình chiếu làm mất hết các phần (section) | `patches/sdkjs`; số trang của từng phần chỉ `core` biết (`OOXML/Binary/Presentation/Converter.cpp`) |
| **Xuất PDF sang TXT mất cột của bảng và mất dấu cách** | **Chỉ có thể ở `core`** (`TxtFile/Source/TxtRenderer.cpp`) |
| **Chữ trong PDF xuất ra không tìm và không sao chép được trong Chrome** | **Chỉ có thể ở `core`** (`PdfFile/SrcWriter/FontCidTT.cpp`) |
| **Sửa rồi lưu PDF có bảng tra hỏng thì mất nội dung cũ** | **Chỉ có thể ở `core`** (`PdfFile/PdfEditor.cpp`) |
| **Mở tệp HTML, Markdown thì bộ chuyển tự tải ảnh trên mạng; DOCX, XLSX, PPTX, ODT có liên kết `\\\\máy\\…` làm Windows gửi tên đăng nhập và mã băm mật khẩu cho máy đó** | **Chỉ có thể ở `core`** (`HtmlFile2`, `X2tConverter`, `DesktopEditor/common`; tệp OLE được mở bằng hai thư viện riêng ở `Common/3dParty/pole`, `Common/cfcpp`) |

## Quyết định

Thử theo thứ tự, dừng ở mức đầu tiên giải quyết được:

1. Cấu hình hoặc giá trị mặc định.
2. Tệp thay thế trong `brand/files`, quy tắc trong `tools/brand/rules.py`.
3. Plugin hoặc chương trình riêng.
4. Bản vá nhỏ trong `patches/` cho `desktop-apps`, `desktop-sdk`, `sdkjs`, `web-apps`.
5. Nâng commit đã ghim, nếu bản gốc đã sửa.
6. Bản vá cho `core` trong `core-patches/`.

`tools/apply_brand.py` tiếp tục từ chối mọi thay đổi trong `core`. Mức 6 đi qua một công cụ riêng là `tools/patch_core.py`, với các điều kiện:

- Mỗi bản vá nằm trong `core-patches/allowed.json` kèm mã băm, phạm vi thư mục, lý do và bài thử tái hiện lỗi. Tệp lạ, tệp đã đổi
  hoặc tệp sửa ngoài phạm vi đều làm dừng cả lượt dựng.
- Khóa của gói lõi là mã cây mã nguồn (git tree) sau khi vá. Công cụ của Euro-Office tìm gói theo đúng mã này và không nhận gói cho
  một bản `core` có thay đổi. Vì vậy gói cũ không thể bị dùng cho mã mới. Quy trình `Core` kiểm lại điều này ở mỗi lần dựng.
- `Build` chỉ nhận gói từ quy trình `Core` của chính kho này, đúng tên, đúng mã cây, đúng mã băm.
- Bản dựng mang tệp `converter/core.json` ghi lõi đang dùng. `tools/check_package.py` so tệp đó với `allowed.json`, nên một gói mang
  lõi cũ bị chặn trước khi thử.
- Bản vá đụng tới thư mục dùng chung với WebAssembly phải khai báo, và khi đó cả hai lõi cùng được dựng lại.

## Quay về

Bỏ bản vá khỏi `core-patches/` và khỏi `allowed.json`. Cây mã nguồn trở lại như gốc, `Build` tự dùng gói dựng sẵn của Euro-Office.

## Hệ quả

Khi có bản vá cho `core`, lần dựng đầu sau mỗi thay đổi tốn thêm thời gian dựng lõi. Gói tự dựng được giữ 90 ngày; hết hạn thì chạy lại
quy trình `Core`. Mỗi lần nâng commit gốc phải thử lại từng bản vá, và nên gửi bản vá ngược cho Euro-Office để bớt phần phải giữ riêng.
