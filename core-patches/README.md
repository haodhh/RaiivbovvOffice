# Bản vá cho lõi

`core` là phần C++ đọc và ghi tệp. Nó nặng và dựng lâu, nên bình thường RaiivbovvOffice dùng gói dựng sẵn của Euro-Office và
không sửa gì ở đây. Chỉ thêm bản vá khi lỗi không sửa được bằng cấu hình, plugin, tệp thay thế hay bản vá ở `patches/`.

Mỗi bản vá phải có trong `allowed.json`: mã băm, phạm vi thư mục, lý do, bài thử tái hiện lỗi, và có đụng phần dùng chung với
WebAssembly không. `tools/patch_core.py` từ chối mọi thứ khác danh sách này. `tools/apply_brand.py` vẫn không bao giờ sửa `core`.

Thêm hoặc đổi một bản vá:

1. Viết bài thử tái hiện lỗi trên gói hiện tại.
2. Thêm tệp `.patch`, ghi vào `allowed.json` (mã băm tính trên nội dung xuống dòng LF, `tree` là mã cây sau khi vá).
3. Đẩy lên. Quy trình [Core](../.github/workflows/core.yml) dựng lõi từ cây đã vá và giữ gói theo mã cây.
4. Quy trình Build chỉ nhận gói có đúng mã cây đó, nên không thể dùng nhầm gói cũ.

Quay về: bỏ bản vá khỏi thư mục và khỏi `allowed.json`. Cây mã nguồn trở lại như gốc, và Build tự dùng lại gói của Euro-Office.
