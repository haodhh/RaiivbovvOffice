# Danh sách việc cần làm được trước khi rời WPS

`workflows.csv` ghi từng việc mà một người đang làm bằng WPS, mỗi dòng một việc. Bản 0.1 dự thảo, ngày 27/12/2026.
Chuẩn đối chiếu: WPS Office quốc tế cho Windows, bản 12.1.0.29681, gói miễn phí. Danh sách này chỉ được coi là chốt
khi người dùng đã xem và xác nhận từng dòng của mình.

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
