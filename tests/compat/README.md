# Đối chiếu với WPS và Microsoft Office

## `workflows.csv`: việc cần làm được trước khi rời WPS

Mỗi dòng là một việc mà một người đang làm bằng WPS. Bản 0.1 dự thảo, ngày 27/12/2026. Chuẩn đối chiếu: WPS Office quốc tế cho Windows, bản
12.1.0.29681, gói miễn phí. Danh sách này chỉ được coi là chốt khi người dùng đã xem và xác nhận từng dòng của mình.

| Cột | Ý nghĩa |
|---|---|
| `input_id` | Mã tệp đầu vào. Tệp thật nằm ngoài kho công khai |
| `edition` | Gói WPS có chức năng này: `free`, `premium`, `ai`, hoặc `verify` khi chưa kiểm bằng tay |
| `required_for` | `windows` mọi người dùng Windows, `shop` nhóm cửa hàng, `full` chỉ cần khi thay thế đầy đủ |
| `basis` | Vì sao có dòng này: `observed` thấy trên máy thật, `confirmed` người dùng đã xác nhận, `brief` nằm trong yêu cầu giao việc, `assumed` giả định, `unknown` chưa khảo sát |
| `leave_when` | Điều kiện để không còn cần WPS cho việc này |
| `task` | Mã việc phải xong |
| `observed` | `PASS`, `FAIL`, `UNTESTED`, `UNSUPPORTED`, `N/A`. Chỉ ghi `PASS` khi đã làm trọn việc đó từ đầu đến cuối. Bằng chứng một phần thì vẫn là `UNTESTED` và ghi ở cột `evidence` |
| `verified_by` | Người đã xác nhận, để trống khi chưa có ai |

Dòng `unknown` không được xóa. Nó chỉ mất đi khi có người xác nhận là không cần, và lúc đó đổi thành `N/A` kèm lý do.

## `manifest.json`: 120 tệp mẫu có đáp án

35 DOCX, 40 XLSX, 20 PPTX, 25 PDF. Trong đó 100 tệp do `corpus/` dựng, giống nhau từng byte trên mọi máy, nên kho chỉ giữ mã dựng và mã băm. 20 chỗ còn
lại dành cho tệp thật đã xóa thông tin riêng. Tệp thật nằm ngoài kho công khai; manifest chỉ ghi SHA-256, và thiếu chúng thì không được coi là đủ bộ.

    python tests/compat/make.py <thư mục> [--real <thư mục tệp thật>]     tạo bộ mẫu, đối chiếu mã băm; mã 3 khi thiếu tệp thật
    python tests/compat/make.py --write                                   ghi lại manifest sau khi chủ ý đổi bộ mẫu
    python tests/compat/features.py <tệp>                                 in mọi đối tượng đọc được
    python tests/compat/features.py <tệp> --answer <mã>.json              so tệp với đáp án

Cạnh mỗi tệp có `<mã>.json`: `keep` là những gì phải còn sau khi lưu, `edit` là thao tác sửa kèm kết quả phải ra, và chỗ sửa của vòng thứ hai. Đáp án do trình
dựng ghi khi đưa từng thứ vào tệp; giá trị công thức do Python tính riêng. `features.py` đọc lại bằng mã khác, nên hai bên kiểm được lẫn nhau.
`tests/test_compat.py` còn cố ý làm hỏng tệp để chắc bộ đọc nhận ra.

## Mở, sửa, lưu bằng ứng dụng thật

    node tests/compat/roundtrip.mjs <thư mục cài> <bộ mẫu> <kết quả> --rounds 2      sửa hai vòng ở hai chỗ khác nhau, đọc lại từng tệp
    python tests/compat/render.py <bộ mẫu> <kết quả> <hình> --with soffice           so hình từng trang do LibreOffice vẽ
    python tests/compat/render.py <bộ mẫu> <kết quả> <hình> --with app=<thư mục cài>   như trên, do bộ chuyển của bản đang thử vẽ
    python tests/compat/render.py <bộ mẫu> <kết quả> <hình> --with wps               như trên, do WPS Office đang cài trên máy vẽ, trong tiến trình riêng của nó

    python tests/compat/ledger.py audit <bộ mẫu> <kết quả> [--scope full]            lượt đó có làm đủ không: đủ mẫu, đúng mã băm, đủ số lần sửa, đủ tệp ra

`roundtrip.mjs` tự gọi `ledger.py` trước và sau khi chạy. Thiếu một mẫu, một lần sửa hay một tệp lưu ra thì mã thoát khác 0 và tên nó được in ra. Trong bộ mẫu có
tệp chỉ mở, tệp sửa một lần và tệp sửa hai lần; mỗi lượt đếm lại từng loại từ đáp án. Chạy một phần bằng `--only` luôn có mã 3 vì đó chỉ là chẩn đoán.
`--scope full` đòi đủ 120 tệp chính, kể cả tệp thật.

Khi so hình, chuẩn là tệp gốc được `edit.py` sửa thẳng trong XML đúng như thao tác đã làm trong ứng dụng. Nhờ vậy hai bản phải giống hệt nhau, và trang nào khác
là do việc lưu. `known.json` liệt kê những lỗi đã biết kèm mã việc; lượt thử chỉ đạt khi không có lỗi nào ngoài danh sách, và khi lỗi đã sửa thì phải bỏ nó đi.

PDF-14 có chữ ký số tạo bằng chứng thư thử, khóa bí mật đã bỏ. Đổi nội dung tệp này thì phải ký lại `corpus/chu-ky.txt`.

## Khóa kết quả vào một gói

`tests/suites.json` là danh sách duy nhất các bộ thử của một lượt, chia theo máy. Mỗi máy chạy bằng một lệnh, rồi cả lượt được chấm một lần:

    python tests/qualify.py job <máy> --app <thư mục cài> --package <ZIP hoặc bộ cài> --product THANH-PHAN.json --out <kết quả>
    python tests/qualify.py judge <thư mục chứa kết quả của mọi máy> --product THANH-PHAN.json [--ci]

`THANH-PHAN.json` do lượt dựng ghi ra, có mã băm của ZIP, của bộ cài và của từng tệp bên trong. Trước và sau khi thử, từng tệp của bản cài được đối chiếu với nó, nên
tráo một tệp JavaScript hay một bản dịch, cài từ bộ cài của bản khác, thiếu một báo cáo, chạy một phần, hay ghép kết quả của hai gói đều không được nhận.
`--ci` chỉ chấm những máy mà GitHub tự chạy và nói rõ còn thiếu máy nào; phần cần WPS (`job wps`) chạy ở máy có WPS trên cùng gói.
