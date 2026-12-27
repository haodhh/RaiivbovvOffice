#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Kiểm tra một bản dựng: đủ tệp, đủ thông báo pháp lý, đúng thương hiệu.

    python tools/check_package.py <thư mục cài> [--commit <sha>]   bản Windows hoàn chỉnh, đúng commit đã nêu
    python tools/check_package.py --common <common.tar>            riêng phần soạn thảo
    python tools/check_package.py --files <thư mục> [--expect zip,exe]
        các gói tải về: tên đúng quy ước, mỗi tệp khớp đúng dòng mang tên nó trong SHA256SUMS.txt
"""
import argparse
import hashlib
import json
import re
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EDITORS = ("documenteditor", "spreadsheeteditor", "presentationeditor", "pdfeditor")
COMMON = [
    "index.html", "LICENSE", "LICENSE-CC.txt", "3DPARTYLICENSE", "NOTICE", "MODIFICATIONS.txt",
    "converter/DoctRenderer.config", "converter/empty/vi-VN/new.docx", "converter/empty/vi-VN/new.xlsx",
    "converter/empty/vi-VN/new.pptx", "converter/empty/cs-CZ/new.docx", "editors/webext/noconnect.html",
    "editors/sdkjs-plugins/v1/plugins.js", "dictionaries/vi_VN/vi_VN.dic", "dictionaries/cs_CZ/cs_CZ.dic",
    *(f"editors/web-apps/apps/{e}/main/{f}" for e in EDITORS for f in ("index.html", "app.js", "locale/vi.json", "locale/cs.json")),
    *(f"editors/sdkjs/{e}/{f}" for e in ("word", "cell", "slide") for f in ("sdk-all-min.js", "sdk-all.js")),
    "editors/web-apps/apps/common/main/resources/img/about/logo.svg",
    "editors/web-apps/apps/common/main/resources/img/about/logo-dark.svg",
    "editors/web-apps/apps/common/main/resources/img/header/dark-logo_s.svg",
]
WINDOWS = [
    "editors.exe", "DesktopEditors.exe", "editors_helper.exe", "app.ico", "libcef.dll", "resources.pak", "icudtl.dat",
    "ascdocumentscore.dll", "qtascdocumentscore.dll", "Qt6Core.dll", "Qt6Gui.dll", "Qt6Widgets.dll", "Qt6Svg.dll",
    "platforms/qwindows.dll", "LICENSES.chromium.html", "converter/x2t.exe", "converter/kernel.dll", "converter/doctrenderer.dll",
    "converter/PdfFile.dll", "converter/AllFonts.js", "converter/font_selection.bin", "editors/sdkjs/common/AllFonts.js",
]


class Folder:
    def __init__(self, path):
        self.path = Path(path)
        self.names = {p.relative_to(self.path).as_posix() for p in self.path.rglob("*") if p.is_file()}

    def read(self, name):
        return (self.path / name).read_bytes()


class Tar:
    def __init__(self, path):
        self.tar = tarfile.open(path)
        self.members = {m.name.removeprefix("./").lstrip("/"): m for m in self.tar.getmembers() if m.isfile()}
        self.names = set(self.members)

    def read(self, name):
        return self.tar.extractfile(self.members[name]).read()


def check(pkg, windows, commit=None):
    brand = json.loads((ROOT / "brand" / "brand.json").read_text(encoding="utf-8"))
    name, repo, bad = brand["name"], brand["repo"], []

    def text(f):
        return pkg.read(f).decode("utf-8", "replace") if f in pkg.names else ""

    def need(ok, why):
        if not ok:
            bad.append(why)

    for f in COMMON + (WINDOWS if windows else []):
        need(f in pkg.names, f"thiếu {f}")

    notice, changes = text("NOTICE"), text("MODIFICATIONS.txt")
    need(f"{name} is a modified version of Euro-Office" in notice, "NOTICE không nói đây là bản sửa đổi")
    need(f"{repo}/tree/" in notice, "NOTICE không dẫn tới mã nguồn của bản dựng")
    if commit:
        built = re.search(re.escape(repo) + r"/tree/([0-9a-f]{40})", notice)
        need(built and built[1] == commit, f"gói dựng từ commit {built[1][:12] if built else 'không rõ'}, cần {commit[:12]}")
    need("ONLYOFFICE" in notice and "Ascensio System SIA" in notice, "NOTICE thiếu nhà phát triển gốc")
    need(not re.search(r"@[a-z_]+@|M4_[A-Z]|proton\.me", notice), "NOTICE còn chỗ chưa thay")
    need(f"Modifications to {name}" in changes and brand["modified_since"] in changes, "MODIFICATIONS.txt thiếu phần của mình")
    need("Additional Terms" in text("LICENSE"), "LICENSE không phải bản có điều khoản bổ sung")

    start = text("index.html")
    need(f"{name} is a modified version of Euro-Office" in start, "trang Giới thiệu thiếu thông báo pháp lý")
    need(f"{repo}/commit/" in start, "trang Giới thiệu thiếu commit của bản dựng")
    need("__COMPANY_NAME__" not in start and "__HELP_URL__" not in start, "trang chủ còn chỗ chưa thay")
    need("templates.eurooffice.example" not in start, "trang chủ còn địa chỉ kho mẫu")
    for word in ("Welcome to Euro-Office", "onlyoffice.com/registration", "onlyoffice.com/signin"):
        need(word not in start, f"trang chủ còn '{word}'")

    for e in EDITORS:
        base = f"editors/web-apps/apps/{e}/main/"
        title = re.search(r"<title>([^<]*)</title>", text(base + "index.html"))
        need(title and name in title[1], f"{e}: tiêu đề là {title[1] if title else 'không có'!r}")
        app = text(base + "app.js")
        need(name in app, f"{e}: app.js không có tên mới")
        need("github.com/euro-office" not in app, f"{e}: app.js còn địa chỉ hỗ trợ cũ")
    for e in ("word", "cell", "slide"):
        joined = text(f"editors/sdkjs/{e}/sdk-all-min.js") + text(f"editors/sdkjs/{e}/sdk-all.js")
        need(name in joined, f"sdkjs/{e}: tệp lưu ra sẽ không ghi tên {name}")

    # Tài liệu trống của mình phải thay được bản gốc, đúng từng byte
    for ours in sorted((ROOT / "brand" / "files" / "document-templates" / "new").rglob("new.*")):
        f = f"converter/empty/{ours.parent.name}/{ours.name}"
        need(f in pkg.names and pkg.read(f) == ours.read_bytes(), f"{f} không phải mẫu trống của {name}")

    # Trình kiểm chính tả phải biết cả hai cách đặt dấu, nếu không hóa đơn nào cũng bị gạch đỏ
    known = set(text("dictionaries/vi_VN/vi_VN.dic").split())
    lack = [w for w in "hóa hoá xóa xoá khóa hủy tùy ủy thủy thỏa quý toán".split() if w not in known]
    need(not lack, f"từ điển tiếng Việt thiếu: {', '.join(lack)}")

    if windows:
        core, want = json.loads(text("converter/core.json") or "{}"), json.loads((ROOT / "core-patches" / "allowed.json").read_text(encoding="utf-8"))
        need(core.get("commit") == want["core_commit"], f"lõi trong gói dựng từ {str(core.get('commit'))[:12]}, cần {want['core_commit'][:12]}")
        need([p["sha256"] for p in core.get("patches", [])] == [p["sha256"] for p in want["patches"]], "lõi trong gói không mang đúng các bản vá đang có trong core-patches")
        need(not want["patches"] or core.get("tree") == want["tree"], f"lõi trong gói có cây {str(core.get('tree'))[:12]}, cần {want['tree'][:12]}")

    langs = {n.split("/")[2] for n in pkg.names if n.startswith("converter/templates/") and n.count("/") > 2}
    need(langs == {"EN", "VI"}, f"bộ mẫu: {sorted(langs)}")
    sys.path.insert(0, str(ROOT / "tools" / "brand"))
    import templates
    ours, there = {f"converter/templates/{k}": v for k, v in templates.build().items()}, {n for n in pkg.names if n.startswith("converter/templates/VI/") and not n.endswith("/")}
    wrong = [k for k, v in ours.items() if k not in pkg.names or pkg.read(k) != v] + sorted(there - set(ours))
    need(not wrong, f"mẫu tiếng Việt thiếu, thừa hoặc khác bản khai: {', '.join(wrong[:3])}")
    longest = max(pkg.names, key=len, default="")
    need(len(longest) < 200, f"đường dẫn quá dài ({len(longest)}): {longest}")
    size = len(pkg.names)
    need(size > 2000, f"chỉ có {size} tệp")
    return bad, size


def check_files(folder, expect=("zip", "exe")):
    """Đối chiếu các gói đã tải với SHA256SUMS.txt. Trả về (lỗi, {đuôi: đường dẫn})."""
    brand = json.loads((ROOT / "brand" / "brand.json").read_text(encoding="utf-8"))
    pattern = re.compile(rf"{re.escape(brand['name'])}-\d+\.\d+\.\d+-\d+-windows-x64\.(zip|exe)")
    bad, found, sums = [], {}, {}
    lists = sorted(Path(folder).rglob("SHA256SUMS.txt"))
    if not lists:
        return ["không có SHA256SUMS.txt"], found
    for f in lists:
        for line in f.read_text(encoding="utf-8").splitlines():
            m = re.fullmatch(r"([0-9a-f]{64})  ([^/\\]+)", line)
            if not m or sums.get(m[2], m[1]) != m[1]:
                bad.append(f"{f.name} có dòng không hợp lệ: {line[:100]!r}")
            else:
                sums[m[2]] = m[1]
    for p in sorted(Path(folder).rglob("*")):
        if not p.is_file() or p.suffix.lower() not in (".zip", ".exe", ".msi"):
            continue
        name = pattern.fullmatch(p.name)
        if not name:
            bad.append(f"{p.name}: tên không theo quy ước")
        elif p.name not in sums:
            bad.append(f"{p.name}: không có dòng nào trong SHA256SUMS.txt mang tên này")
        elif name[1] in found:
            bad.append(f"{p.name}: thừa, đã có {found[name[1]].name}")
        else:
            h = hashlib.sha256()
            with open(p, "rb") as f:
                while block := f.read(1 << 20):
                    h.update(block)
            if h.hexdigest() != sums[p.name]:
                bad.append(f"{p.name}: mã băm {h.hexdigest()[:16]}…, cần {sums[p.name][:16]}…")
            found[name[1]] = p
    bad += [f"thiếu gói .{e}" for e in expect if e not in found]
    return bad, found


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("path", type=Path)
    kind = ap.add_mutually_exclusive_group()
    kind.add_argument("--common", action="store_true", help="path là common.tar")
    kind.add_argument("--files", action="store_true", help="path là thư mục chứa gói tải về và SHA256SUMS.txt")
    ap.add_argument("--expect", default="zip,exe", help="các gói phải có khi dùng --files")
    ap.add_argument("--commit", help="commit của RaiivbovvOffice mà gói phải được dựng từ đó")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if a.files:
        bad, found = check_files(a.path, [e for e in a.expect.split(",") if e])
        for b in bad:
            print("SAI  " + b)
        for p in found.values():
            print(p)
        sys.exit(1 if bad else 0)
    bad, size = check(Tar(a.path) if a.common else Folder(a.path), not a.common, a.commit)
    for b in bad:
        print("SAI  " + b)
    print(f"{size} tệp, {'đạt' if not bad else str(len(bad)) + ' lỗi'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
