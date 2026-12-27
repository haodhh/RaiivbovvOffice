#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Tạo lại các tài liệu trống dành cho người dùng Việt Nam và Séc, từ mẫu trống của bản gốc.

    python tools/brand/blank_documents.py <thư mục DesktopEditors>

Kết quả nằm trong brand/files/document-templates/new và được ghi đè lên mẫu gốc khi dựng. Chỉ đổi phông, cỡ chữ, khổ giấy và
lề; ngôn ngữ của mẫu gốc đã đúng. Chạy lại cho ra đúng từng byte cũ, để thay đổi trong Git luôn là thay đổi thật.
"""
import re
import sys
import zipfile
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "brand" / "files" / "document-templates" / "new"


def once(text, pattern, repl, times=1):
    text, n = re.subn(pattern, repl, text)
    if n != times:
        raise SystemExit(f"mẫu gốc đã khác: {pattern!r} thấy {n} lần, cần {times}")
    return text


def page(document, width, height, top, right, bottom, left):
    document = once(document, r'<w:pgSz w:w="\d+" w:h="\d+"', f'<w:pgSz w:w="{width}" w:h="{height}"')
    return once(document, r'<w:pgMar w:top="\d+" w:right="\d+" w:bottom="\d+" w:left="\d+"', f'<w:pgMar w:top="{top}" w:right="{right}" w:bottom="{bottom}" w:left="{left}"')


def vietnamese(name, text):
    """Times New Roman 13, A4, lề trên dưới 20 mm, trái 30 mm, phải 15 mm: theo Phụ lục I, Nghị định 30/2020/NĐ-CP."""
    if name == "word/theme/theme1.xml":
        return once(text, r'(<a:(?:major|minor)Font>\s*<a:latin typeface=")[^"]*"', r'\g<1>Times New Roman"', 2)
    if name == "word/styles.xml":
        text = once(text, r'<w:sz w:val="22"/><w:lang w:val="vi-VN"', '<w:sz w:val="26"/><w:lang w:val="vi-VN"')
        text = once(text, r'<w:szCs w:val="22"/></w:rPr></w:rPrDefault>', '<w:szCs w:val="26"/></w:rPr></w:rPrDefault>')
        return once(text, r'<w:spacing w:after="200" w:line="276"', '<w:spacing w:after="120" w:line="276"')
    if name == "word/document.xml":
        return page(text, 11906, 16838, 1134, 851, 1134, 1701)
    return text


def czech(name, text):
    """A4, lề 25 mm bốn phía như mẫu thường dùng ở Séc."""
    return page(text, 11906, 16838, 1417, 1417, 1417, 1417) if name == "word/document.xml" else text


def english(name, text):
    """Người chọn giao diện tiếng Anh ở Việt Nam và Séc vẫn in trên giấy A4."""
    return page(text, 11906, 16838, 1440, 1440, 1440, 1440) if name == "word/document.xml" else text


def english_sheet(name, text):
    """A4. Bản gốc còn trỏ tới một phần thiết lập máy in không có trong tệp."""
    if name == "xl/worksheets/sheet1.xml":
        return once(text, r'<pageSetup paperSize="1" orientation="portrait" verticalDpi="0" r:id="rId1"/>', '<pageSetup paperSize="9" orientation="portrait"/>')
    return text


def without_missing_part(name, text, names):
    """Mẫu gốc khai báo word/webSettings.xml mà không có tệp đó. Explorer chép nguyên mẫu này khi bấm New."""
    if "word/webSettings.xml" in names or "word/document.xml" not in names:
        return text
    if name == "[Content_Types].xml":
        return once(text, r'<Override [^>]*PartName="/word/webSettings\.xml"[^>]*/>', "")
    if name == "word/_rels/document.xml.rels":
        return once(text, r'<Relationship [^>]*Target="webSettings\.xml"[^>]*/>', "")
    return text


def rewrite(src, dst, edit):
    dst.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as b:
        for item in a.infolist():
            if item.is_dir():
                continue
            data = a.read(item)
            if item.filename.endswith((".xml", ".rels")):
                text = without_missing_part(item.filename, data.decode("utf-8"), a.namelist())
                data = edit(item.filename, text).encode("utf-8")
            info = zipfile.ZipInfo(item.filename, (2026, 12, 27, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 0
            b.writestr(info, data)
    print(dst.relative_to(OUT.parents[2]).as_posix(), dst.stat().st_size, "byte")


def main():
    source = Path(sys.argv[1]) / "document-templates" / "new"
    for locale, name, edit in (("vi-VN", "new.docx", vietnamese), ("cs-CZ", "new.docx", czech), ("en-US", "new.docx", english), ("en-US", "new.xlsx", english_sheet)):
        rewrite(source / locale / name, OUT / locale / name, edit)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
