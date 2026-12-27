#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Dựng các mẫu tài liệu của RaiivbovvOffice.

    python tools/brand/templates.py <thư mục>        viết mọi mẫu ra để xem

Mẫu được khai bằng mã trong brand/templates, nên ai cũng đọc, sửa và so được từng chữ. fill() đặt chúng vào desktop-apps/common/templates/<ngôn ngữ>,
Dockerfile chép sang converter/templates. Trang chủ lấy thư mục đúng ngôn ngữ giao diện, không có thì lấy EN. Tên tệp là tên mẫu mã hóa base32,
theo cách phần mềm gốc đang dùng, để tên có dấu không phụ thuộc bảng mã của máy.
"""
import base64
import hashlib
import io
import json
import re
import sys
import unicodedata
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "brand" / "templates"), str(Path(__file__).resolve().parent)]

FOLDER = "desktop-apps/common/templates"
KINDS = {"docx": ("Documents", "dotx", "wordprocessingml.document.main", "wordprocessingml.template.main"),
         "xlsx": ("Spreadsheet", "xltx", "spreadsheetml.sheet.main", "spreadsheetml.template.main"),
         "pptx": ("Presentation", "potx", "presentationml.presentation.main", "presentationml.template.main")}
VERSION = 1


class Broken(Exception):
    pass


def listed():
    """(mã, ngôn ngữ, loại, nhóm, tên, hàm dựng) của mọi mẫu."""
    import vi_docs
    import vi_sheets
    import vi_slides
    return [(key, "VI", kind, group, name, make) for kind, rows in (("docx", vi_docs.DOCS), ("xlsx", vi_sheets.SHEETS), ("pptx", vi_slides.SLIDES)) for key, group, name, make in rows]


def as_template(data, kind):
    """Đổi loại của phần chính thành mẫu, bỏ tên người trong bộ dựng, nén lại. Giờ và thứ tự cố định nên ra đúng từng byte ở mọi máy."""
    _, _, plain, ours = KINDS[kind]
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as a, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as b:
        for n in a.namelist():
            part = a.read(n)
            if n == "[Content_Types].xml":
                if part.count(plain.encode()) != 1:
                    raise Broken(f"không thấy loại {plain}")
                part = part.replace(plain.encode(), ours.encode())
            elif n.startswith("docProps/"):
                part = re.sub(rb"(<dc:creator>|<cp:lastModifiedBy>|<Application>)[^<]*", rb"\1RaiivbovvOffice", part)
            info = zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0))
            info.create_system, info.external_attr, info.compress_type = 0, 0, zipfile.ZIP_DEFLATED
            b.writestr(info, part)
    return out.getvalue()


def file_name(name, ext):
    return f"[32]{base64.b32encode(name.encode('utf-8')).decode('ascii')}.{ext}"


def shown_name(file):
    """Tên mà trang chủ hiện ra từ tên tệp."""
    return base64.b32decode(Path(file).stem.removeprefix("[32]")).decode("utf-8")


def build():
    """Trả về {đường dẫn tính từ thư mục mẫu: nội dung}, kèm manifest.json."""
    files, rows, keys, count = {}, [], set(), {}
    for key, lang, kind, group, name, make in listed():
        folder, ext, *_ = KINDS[kind]
        n = count[lang, kind] = count.get((lang, kind), 0) + 1
        path = f"{lang}/{folder}/{n:02}/{file_name(name, ext)}"      # trang chủ xếp theo đường dẫn, nên số này giữ đúng thứ tự khai báo
        if key in keys or name in {r["name"] for r in rows if r["locale"] == lang.lower() and r["kind"] == kind}:
            raise Broken(f"trùng mã hoặc tên: {key}")
        if unicodedata.normalize("NFC", name) != name or re.search(r'[\\/:*?"<>|]', name):
            raise Broken(f"tên mẫu không dùng được: {name}")
        keys.add(key)
        data = as_template(make().bytes(), kind)
        files[path] = data
        rows.append({"id": key, "kind": kind, "group": group, "locale": lang.lower(), "name": name, "version": VERSION, "source": "RaiivbovvOffice, viết mới, AGPL-3.0", "path": path, "sha256": hashlib.sha256(data).hexdigest()})
    files["manifest.json"] = (json.dumps({"schema": 1, "templates": rows}, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    return files


def fill(tree, log=print):
    made = build()
    for path, data in made.items():
        rel = f"{FOLDER}/{path}"
        if tree.exists(rel):
            raise Broken(f"bản gốc đã có {rel}")
        tree.new[rel] = data
    log(f"  templates  {len(made) - 1} Vietnamese templates, {sum(map(len, made.values())) // 1024} KB")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for path, data in build().items():
        f = Path(sys.argv[1]) / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
        print(f"{len(data):>8}  {path if path.endswith('json') else shown_name(path)}")
