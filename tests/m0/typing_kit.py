#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Bộ thử gõ tiếng Việt của mốc M0.

    python tests/m0/typing_kit.py keys telex|vni [o]    in ra phím phải gõ cho từng câu
    python tests/m0/typing_kit.py check [--o] [--app <thư mục cài>] <tệp> ...
                                                        so tệp đã lưu với 20 câu mẫu

"o" là bộ thứ hai, cho các ô liền nhau trong Bảng tính. Gõ lần lượt từ trên xuống trong một cột.

Đọc được DOCX, XLSX, PPTX và TXT. Mỗi câu nằm trên một đoạn, một ô hoặc một dòng.
Với PDF cần --app: bộ chuyển định dạng của bản cài đổi nó sang DOCX rồi mới so.
"""
import re
import sys
import tempfile
import unicodedata
import zipfile
from pathlib import Path
from xml.etree import ElementTree

SENTENCES = [
    "Cộng hòa xã hội chủ nghĩa Việt Nam",
    "Độc lập - Tự do - Hạnh phúc",
    "Kính gửi: Ủy ban nhân dân quận Hoàn Kiếm",
    "Người đại diện: Nguyễn Thị Ngọc Huyền",
    "Địa chỉ: số 15, ngõ 86, đường Trường Chinh",
    "Tổng số tiền phải trả là 12.500.000 đồng",
    "Bằng chữ: Mười hai triệu năm trăm nghìn đồng chẵn",
    "Hợp đồng này có hiệu lực kể từ ngày ký",
    "Quý khách vui lòng kiểm tra kỹ trước khi thanh toán",
    "Chúng tôi xin trân trọng cảm ơn quý công ty",
    "Thủ quỹ khẳng định tiền mặt đủ dùng đến kỷ niệm năm sau",
    "Thuở nhỏ, ông thường kể chuyện đội kỵ mã cho cháu nghe",
    "Bé vẽ chiếc bè trôi nhẹ, mẹ khẽ cười vui vẻ",
    "Kỳ này lũy kế đã gỡ hết lỗi, kiểm tra cẩn thận từng mẫu",
    "Giá vé xe buýt tuyến số 32 vừa được điều chỉnh",
    "Bữa sáng gồm phở bò, bánh cuốn và cà phê sữa đá",
    "Đề nghị phòng kế toán cấp phụ cấp lần đầu trước thứ Sáu",
    "Các chỉ tiêu quý ba đều vượt kế hoạch đã đề ra",
    "Nếu có thắc mắc, xin liên hệ bộ phận chăm sóc khách hàng",
    "ĐỀ NGHỊ THANH TOÁN VÀ BIÊN BẢN NGHIỆM THU",
]

# Bảng tính gợi ý nốt nội dung của ô phía trên. Ở mỗi cặp, chữ đang gõ trùng phần đầu của ô trên đúng
# lúc bộ gõ gửi phím xóa lùi để ghép dấu, nên phần gợi ý có thể nuốt mất phím đó và chữ bị lặp.
# ⌫ là phím xóa lùi do người dùng bấm: nó chỉ bỏ phần gợi ý, chữ đã gõ phải còn nguyên.
CELLS = [
    "Công ty Bình Minh", "Cộng",
    "Nguyễn Thanh Tùng", "Nguyễn Thành Nam",
    "Danh sách", "Đầu kỳ",
    "Hoa hồng", "Hòa",
    "Toa xe", "Tổng",
    "Ba Đình", "Bá Thước",
    "Công⌫",
]

TONES = {"\u0301": ("s", "1"), "\u0300": ("f", "2"), "\u0309": ("r", "3"), "\u0303": ("x", "4"), "\u0323": ("j", "5")}
MARKS = {"\u0302": (None, "6"), "\u031b": ("w", "7"), "\u0306": ("w", "8")}


def keys(sentence, method):
    """Phím gõ với dấu thanh đặt ở cuối từ, như phần lớn người dùng gõ."""
    i = {"telex": 0, "vni": 1}[method]
    out = []
    for word in re.split(r"(\W+)", unicodedata.normalize("NFC", sentence)):
        typed, tone = "", ""
        for ch in word:
            if ch in "đĐ":
                base = "d" if ch == "đ" else "D"
                typed += base + ((base if i == 0 else "9"))
                continue
            d = unicodedata.normalize("NFD", ch)
            base, mark = d[0], ""
            for c in d[1:]:
                if c in TONES:
                    tone = TONES[c][i]
                elif c in MARKS:
                    mark = MARKS[c][i] or base          # Telex: aa, ee, oo
            typed += base + (mark.upper() if base.isupper() and i == 0 else mark)
        if tone and word.isupper() and i == 0:
            tone = tone.upper()
        out.append(typed + tone)
    return "".join(out)


def _xml(z, name):
    return ElementTree.fromstring(z.read(name))


def lines(path):
    path = Path(path)
    if path.suffix.lower() == ".txt":
        return path.read_text(encoding="utf-8-sig").splitlines()
    out = []
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if "word/document.xml" in names:
            w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
            for p in _xml(z, "word/document.xml").iter(w + "p"):
                out.append("".join(t.text or "" for t in p.iter(w + "t")))
        elif "xl/workbook.xml" in names:
            s = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
            shared = []
            if "xl/sharedStrings.xml" in names:
                shared = ["".join(t.text or "" for t in si.iter(s + "t")) for si in _xml(z, "xl/sharedStrings.xml").iter(s + "si")]
            for n in sorted(x for x in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", x)):
                for c in _xml(z, n).iter(s + "c"):
                    v = c.find(s + "v")
                    if c.get("t") == "s" and v is not None:
                        out.append(shared[int(v.text)])
                    elif c.get("t") == "inlineStr":
                        out.append("".join(t.text or "" for t in c.iter(s + "t")))
                    elif v is not None:
                        out.append(v.text or "")
        else:
            a = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
            for n in sorted(x for x in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", x)):
                for p in _xml(z, n).iter(a + "p"):
                    out.append("".join(t.text or "" for t in p.iter(a + "t")))
    return out


def check(path, wanted=SENTENCES):
    """Trả về danh sách (câu mẫu, câu tìm thấy gần nhất) bị sai."""
    import difflib
    got = [unicodedata.normalize("NFC", x).strip() for x in lines(path)]
    got = [x for x in got if x]
    bad = []
    for s in (w.replace("⌫", "") for w in wanted):
        if s not in got:
            near = difflib.get_close_matches(s, got, 1, 0.4)
            bad.append((s, near[0] if near else ""))
    return bad


def only_dash(want, near):
    """Ứng dụng tự đổi " - " thành " – ": không mất chữ, nhưng dấu đã khác điều người dùng gõ."""
    return near != want and near.replace("–", "-") == want


def as_docx(path, app, tmp):
    """Đổi PDF sang DOCX bằng x2t của bản cài, vì thư viện chuẩn không đọc được chữ trong PDF."""
    sys.path.insert(0, str(Path(__file__).parent))
    import convert_smoke
    dst = Path(tmp) / (Path(path).stem + ".docx")
    code, _ = convert_smoke.convert(Path(app).resolve(), Path(path).resolve(), dst, Path(tmp))
    if code or not dst.is_file():
        raise SystemExit(f"{path}: không đọc được, x2t trả mã {code}")
    return dst


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if argv[:1] == ["keys"] and argv[1:2] and argv[1] in ("telex", "vni"):
        print("\n".join(keys(s, argv[1]) for s in (CELLS if argv[2:] == ["o"] else SENTENCES)))
        return 0
    if argv[:1] == ["check"] and argv[1:]:
        wanted = CELLS if "--o" in argv else SENTENCES
        worst, files, app = 0, [a for a in argv[1:] if a != "--o"], None
        if files[0] == "--app":
            app, files = files[1], files[2:]
        for f in files:
            if f.lower().endswith(".pdf"):
                if not app:
                    raise SystemExit("PDF cần --app <thư mục cài>")
                with tempfile.TemporaryDirectory() as tmp:
                    bad = check(as_docx(f, app, tmp), wanted)
            else:
                bad = check(f, wanted)
            dash = [b for b in bad if only_dash(*b)]
            bad = [b for b in bad if b not in dash]
            note = f", {len(dash)} câu bị tự đổi dấu gạch" if dash else ""
            what = "ô liền nhau " if wanted is CELLS else ""
            print(f"{Path(f).name}: {what}đúng {len(wanted) - len(bad)}/{len(wanted)}{note}")
            for want, near in bad:
                print(f"  cần : {want}\n  thấy: {near or '(không có)'}")
            worst = max(worst, len(bad))
        return 1 if worst else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
