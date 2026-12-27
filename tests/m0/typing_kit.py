#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Bộ thử gõ tiếng Việt của mốc M0.

    python tests/m0/typing_kit.py keys telex|vni [o]             in ra phím phải gõ cho từng câu
    python tests/m0/typing_kit.py check [--o] [--at <ô>] [--json] <tệp> ...
                                                                 so tệp đã lưu với 20 câu mẫu

"o" là bộ thứ hai, cho các ô liền nhau trong Bảng tính. Gõ lần lượt từ trên xuống trong một cột.

Đọc được DOCX, XLSX, PPTX, PDF và TXT. PDF đọc bằng PDFium (gói pypdfium2), không nhờ tới bộ chuyển của bản cài.
Các câu phải là những đoạn có chữ cuối cùng: của thân văn bản, của trang chiếu 1 hoặc của trang PDF 1. Trong Bảng
tính, chúng phải nằm đúng các ô kể từ ô --at. Nhờ vậy chữ có sẵn trong tệp mẫu không được tính là chữ vừa gõ.

Mã thoát: 0 đúng hết, 1 có câu sai hoặc tệp không đọc được, 2 gọi sai lệnh, 3 máy thiếu thư viện để đọc.
"""
import json
import re
import sys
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


def _parts(names, pattern):
    """Các phần cùng loại trong gói, xếp theo số: sheet2 trước sheet10."""
    found = [(int(m[1]), n) for n in names for m in [re.fullmatch(pattern, n)] if m]
    return sorted(found)


def places(path):
    """Mọi đoạn của tệp theo thứ tự: [(chỗ, chữ nguyên văn)]. Ô bảng tính có chỗ dạng 1!A40."""
    path = Path(path)
    kind = path.suffix.lower()
    if kind == ".txt":
        return [(f"dòng {i}", x) for i, x in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1)]
    if kind == ".pdf":
        import pypdfium2
        doc = pypdfium2.PdfDocument(str(path))
        try:
            return [(f"trang {n} dòng {i}", x) for n, page in enumerate(doc, 1)
                    for i, x in enumerate(page.get_textpage().get_text_bounded().splitlines(), 1)]
        finally:
            doc.close()
    out = []
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if "word/document.xml" in names:
            w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
            for i, p in enumerate(_xml(z, "word/document.xml").iter(w + "p"), 1):
                out.append((f"đoạn {i}", "".join(t.text or "" for t in p.iter(w + "t"))))
        elif "xl/workbook.xml" in names:
            s = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
            shared = []
            if "xl/sharedStrings.xml" in names:
                shared = ["".join(t.text or "" for t in si.iter(s + "t")) for si in _xml(z, "xl/sharedStrings.xml").iter(s + "si")]
            for n, part in _parts(names, r"xl/worksheets/sheet(\d+)\.xml"):
                for c in _xml(z, part).iter(s + "c"):
                    v = c.find(s + "v")
                    if c.get("t") == "s" and v is not None:
                        text = shared[int(v.text)]
                    elif c.get("t") == "inlineStr":
                        text = "".join(t.text or "" for t in c.iter(s + "t"))
                    elif v is not None:
                        text = v.text or ""
                    else:
                        continue
                    out.append((f"{n}!{c.get('r')}", text))
        elif "ppt/presentation.xml" in names or _parts(names, r"ppt/slides/slide(\d+)\.xml"):
            a = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
            for n, part in _parts(names, r"ppt/slides/slide(\d+)\.xml"):
                for i, p in enumerate(_xml(z, part).iter(a + "p"), 1):
                    out.append((f"trang {n} đoạn {i}", "".join(t.text or "" for t in p.iter(a + "t"))))
        else:
            raise ValueError("không phải DOCX, XLSX hay PPTX")
    return out


def plain(text):
    """Bỏ qua khác biệt giữa - và –, vì chỗ đó chấm riêng."""
    return unicodedata.normalize("NFC", text).strip().replace("–", "-")


def compare(path, wanted=SENTENCES, at=None):
    """So chữ đã lưu với các câu mẫu: đúng chữ, đúng chỗ, đúng thứ tự, mỗi câu một lần.

    Trả về {file, total, right, wrong, dash, problems}. Đạt khi right == total và problems rỗng. Câu chỉ khác dấu
    gạch vẫn tính là đúng chữ, và nằm riêng trong dash.
    """
    import difflib
    want = [w.replace("⌫", "") for w in wanted]
    out = {"file": Path(path).name, "total": len(want), "right": 0, "wrong": [], "dash": [], "problems": []}
    try:
        rows = places(path)
    except ImportError:
        raise
    except Exception as e:                                       # tệp hỏng: đó là kết quả của phép thử, không phải lỗi trình thử
        out["problems"].append(f"không đọc được tệp: {type(e).__name__}: {e}")
        out["wrong"] = [{"want": w, "got": "", "at": ""} for w in want]
        return out
    if at:
        m = re.fullmatch(r"([A-Z]+)(\d+)", at)
        if not m:
            raise ValueError(f"ô {at!r} không hợp lệ")
        have = dict(rows)
        spots = [f"1!{m[1]}{int(m[2]) + i}" for i in range(len(want))]
        region = [(p, have.get(p, "")) for p in spots]
        after = f"1!{m[1]}{int(m[2]) + len(want)}"
        if have.get(after, "").strip():
            out["problems"].append(f"có chữ thừa ở ô {after}: {have[after]!r}")
        found = [plain(t) == plain(w) for w, (_, t) in zip(want, region)]
    else:
        first = "trang 1 " if any(p.startswith("trang 1 ") for p, _ in rows) else ""
        region = [(p, t) for p, t in rows if t.strip() and p.startswith(first)][-len(want):]
        texts = [plain(t) for _, t in region]
        found = [texts.count(plain(w)) == 1 for w in want]
        if texts != [plain(w) for w in want] and all(found):
            out["problems"].append("đủ câu nhưng sai thứ tự")
    out["right"] = sum(found)
    for i, (w, ok) in enumerate(zip(want, found)):
        place, got = region[i] if at else next(((p, t) for p, t in region if plain(t) == plain(w)), ("", ""))
        if not ok:
            if not at:
                near = difflib.get_close_matches(plain(w), [plain(t) for _, t in region], 1, 0.4)
                place, got = next(((p, t) for p, t in region if near and plain(t) == near[0]), ("", ""))
            out["wrong"].append({"want": w, "got": got, "at": place})
        elif only_dash(w, unicodedata.normalize("NFC", got).strip()):
            out["dash"].append({"want": w, "got": got, "at": place})
    split = [p for p, t in region if unicodedata.normalize("NFC", t) != t]
    if split:
        out["problems"].append(f"chữ lưu ở dạng tách dấu tại {split[0]}")
    return out


def only_dash(want, got):
    """Ứng dụng tự đổi " - " thành " – ": không mất chữ, nhưng dấu đã khác điều người dùng gõ."""
    return got != want and got.replace("–", "-") == want.replace("–", "-")


def passed(result):
    return result["right"] == result["total"] and not result["problems"]


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if argv[:1] == ["keys"] and argv[1:] in (["telex"], ["vni"], ["telex", "o"], ["vni", "o"]):
        print("\n".join(keys(s, argv[1]) for s in (CELLS if argv[2:] else SENTENCES)))
        return 0
    if argv[:1] == ["check"]:
        rest, wanted, at, as_json = list(argv[1:]), SENTENCES, None, False
        while rest and rest[0].startswith("--"):
            flag = rest.pop(0)
            if flag == "--o":
                wanted = CELLS
            elif flag == "--json":
                as_json = True
            elif flag == "--at" and rest:
                at = rest.pop(0)
            else:
                rest = []
        if rest:
            try:
                results = [compare(f, wanted, at) for f in rest]
            except ImportError as e:
                print(f"máy thiếu thư viện {e.name}: pip install -r tests/requirements.txt")
                return 3
            if as_json:
                print(json.dumps(results, ensure_ascii=False))
            for r in [] if as_json else results:
                note = f", {len(r['dash'])} câu bị tự đổi dấu gạch" if r["dash"] else ""
                print(f"{r['file']}: {'ô liền nhau ' if wanted is CELLS else ''}đúng {r['right']}/{r['total']}{note}{''.join('; ' + p for p in r['problems'])}")
                for b in r["wrong"]:
                    print(f"  cần : {b['want']}\n  thấy: {b['got'] or '(không có)'}")
            return 0 if all(map(passed, results)) else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
