#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Chữ xuất từ PDF sang TXT có đủ không: không mất cột của bảng, không dính từ, không lặp chữ vẽ hai lần để làm đậm.

    python tests/m0/pdf_text.py <thư mục cài> <thư mục kết quả> [tệp.pdf ...]

Tạo một PDF khó có đáp án (từ đặt theo vị trí mà không ghi ký tự cách, ba cột vẽ không theo thứ tự, chữ đậm vẽ chồng), rồi
nhờ bộ chuyển của bản cài đổi sang TXT. Các tệp PDF nêu thêm được so với chữ mà PDFium đọc ra. Mã thoát 1 khi có mất mát.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import content  # noqa: E402
import convert_smoke  # noqa: E402

convert_smoke.FORMATS.setdefault("txt", 69)
WORDS = "Cộng hòa xã hội chủ nghĩa Việt Nam"
TABLE = [("Tên hàng", "Số lượng", "Thành tiền"), ("Cà phê sữa đá", "12", "453.600"), ("Trà đào", "20", "820.800")]
BOLD = "PHIẾU THU"


def hard_pdf(path):
    """PDF viết tay: mỗi ký tự rộng nửa cỡ chữ, vị trí tính bằng điểm."""
    items, size = [], 12                                              # (x, y, chữ)

    def words(x, y, text):
        for w in text.split(" "):
            items.append((x, y, w))
            x += (len(w) + 0.5) * size * 0.5                          # khoảng trống bằng nửa ký tự, không có ký tự cách
    for dx in (0, 0.25):
        items.append((60 + dx, 780, BOLD))
    words(60, 740, WORDS)
    for r, row in enumerate(TABLE):
        for c in (0, 2, 1):                                           # cột giữa vẽ sau cùng
            words((60, 260, 420)[c], 700 - r * 20, row[c])
    chars = sorted({c for _, _, t in items for c in t})
    code = {c: i + 1 for i, c in enumerate(chars)}
    maps = "\n".join(f"<{i:04x}> <{c.encode('utf-16-be').hex()}>" for c, i in code.items())
    cmap = f"/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapType 2 def 1 begincodespacerange <0000> <ffff> endcodespacerange\n{len(chars)} beginbfchar\n{maps}\nendbfchar\nendcmap end end"
    body = "BT /F1 %d Tf " % size + " ".join(f"1 0 0 1 {x:.2f} {y} Tm <{''.join(f'{code[c]:04x}' for c in t)}> Tj" for x, y, t in items) + " ET"
    objects = ["<</Type/Catalog/Pages 2 0 R>>", "<</Type/Pages/Count 1/Kids[7 0 R]>>",
               "<</Type/Font/Subtype/Type0/BaseFont/Arial/Encoding/Identity-H/DescendantFonts[4 0 R]/ToUnicode 6 0 R>>",
               "<</Type/Font/Subtype/CIDFontType2/BaseFont/Arial/CIDSystemInfo<</Registry(Adobe)/Ordering(Identity)/Supplement 0>>/DW 500/FontDescriptor 5 0 R>>",
               "<</Type/FontDescriptor/FontName/Arial/Flags 4/FontBBox[0 -200 1000 800]/ItalicAngle 0/Ascent 800/Descent -200/CapHeight 700/StemV 80>>",
               f"<</Length {len(cmap)}>>\nstream\n{cmap}\nendstream",
               "<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Resources<</Font<</F1 3 0 R>>>>/Contents 8 0 R>>", f"<</Length {len(body)}>>\nstream\n{body}\nendstream"]
    out, places = b"%PDF-1.7\n", []
    for i, o in enumerate(objects, 1):
        places.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode("latin-1")
    start = len(out)
    out += (f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n" + "".join(f"{p:010d} 00000 n \n" for p in places) + f"trailer\n<</Size {len(objects) + 1}/Root 1 0 R>>\nstartxref\n{start}\n%%EOF\n").encode("latin-1")
    Path(path).write_bytes(out)


def lines(text):
    return [content.flat(x) for x in text.splitlines() if content.flat(x)]


def missing(wanted, got):
    """Những dòng không có nguyên vẹn, kèm cách nó xuất hiện nếu chỉ sai dấu cách."""
    out, squeezed = [], {re.sub(r"\s", "", g): g for g in got}
    for w in wanted:
        if w not in got:
            out.append((w, squeezed.get(re.sub(r"\s", "", w))))
    return out


def export(app, src, out):
    dst = Path(out) / (Path(src).stem + ".txt")
    dst.unlink(missing_ok=True)
    code, _, why = convert_smoke.convert(Path(app).resolve(), Path(src).resolve(), dst.resolve(), Path(out).resolve())
    if code != 0 or not dst.is_file():
        raise SystemExit(f"{Path(src).name}: x2t trả mã {code} {why}")
    return dst.read_text(encoding="utf-8-sig", errors="replace")


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(argv) < 2:
        print(__doc__)
        return 2
    app, out, bad = argv[0], Path(argv[1]), 0
    out.mkdir(parents=True, exist_ok=True)
    hard = out / "pdf-kho.pdf"
    hard_pdf(hard)
    text = export(app, hard, out)
    got = lines(text)
    for name, wanted in (("từ đặt theo vị trí, không có ký tự cách", [WORDS]), ("ba cột vẽ không theo thứ tự", [" ".join(r) for r in TABLE]), ("chữ đậm vẽ chồng", [BOLD])):
        lost = missing(wanted, got)
        bad += bool(lost)
        print(f"{'SAI' if lost else 'ĐẠT'}  {name}" + "".join(f"\n      cần : {w}\n      thấy: {g or 'không có'}" for w, g in lost))
    cells = [x.split("\t") for x in text.splitlines() if x.startswith("Cà phê")]
    ok = [["Cà phê sữa đá", "12", "453.600"]] == cells
    bad += not ok
    print(f"{'ĐẠT' if ok else 'SAI'}  các cột cách nhau bằng dấu tab{'' if ok else f': {cells}'}")
    for pdf in argv[2:]:
        want = [x for p in content.read(pdf)["pages"] for x in map(content.flat, p["lines"]) if x]
        lost = missing(want, lines(export(app, pdf, out)))
        bad += bool(lost)
        print(f"{'SAI' if lost else 'ĐẠT'}  {Path(pdf).name}: {len(want) - len(lost)}/{len(want)} dòng như PDFium đọc" + "".join(f"\n      cần : {w}\n      thấy: {g or 'không có'}" for w, g in lost[:4]))
    print("Tất cả đạt" if not bad else f"{bad} mục SAI")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
