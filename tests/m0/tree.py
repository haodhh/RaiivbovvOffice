#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Danh sách tệp kèm mã băm của một thư mục cài, và so hai danh sách.

    python tests/m0/tree.py list <thư mục> <tệp.json>
    python tests/m0/tree.py diff <a.json> <b.json>

Dùng để biết bộ cài và ZIP có đưa ra cùng một bản không. Tệp chỉ có ở bộ cài (bộ gỡ, biểu tượng cho Windows) được liệt kê
riêng; tệp cùng tên mà khác nội dung thì tính là lỗi, mã thoát 1.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

# Những thứ chỉ bản cài mới có: chương trình gỡ và dữ liệu của nó, dấu cho biết bản này đến từ bộ cài. sdk-all.cache do ứng
# dụng tự tạo ở lần chạy đầu (bước cuối của bộ cài mở ứng dụng), để những lần sau nạp nhanh hơn
INSTALLER_ONLY = re.compile(r"unins\d+\.(exe|dat|msg)|(.*/)?(vc_redist|desktopeditors\.VisualElementsManifest).*|converter/package\.config|editors/sdkjs/\w+/sdk-all\.cache", re.I)


def listing(folder):
    folder, out = Path(folder), {}
    for p in sorted(folder.rglob("*")):
        if p.is_file():
            h = hashlib.sha256()
            with open(p, "rb") as f:
                while block := f.read(1 << 20):
                    h.update(block)
            out[p.relative_to(folder).as_posix()] = [p.stat().st_size, h.hexdigest()]
    return out


def compare(a, b):
    """(khác nội dung, chỉ có ở a, chỉ có ở b)."""
    return sorted(n for n in a.keys() & b.keys() if a[n] != b[n]), sorted(a.keys() - b.keys()), sorted(b.keys() - a.keys())


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(argv) == 3 and argv[0] == "list":
        out = listing(argv[1])
        Path(argv[2]).write_text(json.dumps(out, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
        print(f"{len(out)} tệp, {sum(v[0] for v in out.values()) / 2**20:.0f} MB")
        return 0 if out else 1
    if len(argv) == 3 and argv[0] == "diff":
        a, b = (json.loads(Path(p).read_text(encoding="utf-8")) for p in argv[1:])
        changed, left, right = compare(a, b)
        strange = [n for n in right if not INSTALLER_ONLY.fullmatch(n)]
        print(f"{len(a.keys() & b.keys()) - len(changed)} tệp giống hệt, {len(changed)} khác nội dung, {len(left)} chỉ có ở bản thứ nhất, {len(right)} chỉ có ở bản thứ hai")
        for title, names in (("khác nội dung", changed), ("chỉ có ở bản thứ nhất", left), ("chỉ có ở bản thứ hai", right)):
            for n in names[:15]:
                print(f"  {title}: {n}")
        return 1 if changed or left or strange else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
