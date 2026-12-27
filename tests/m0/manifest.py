#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Ghi hồ sơ của một lượt thử: đang thử đúng gói nào, bằng bộ thử nào, trên máy nào.

    python tests/m0/manifest.py <thư mục kết quả> --app <thư mục cài> [--samples <thư mục>] [--package <zip|exe>] [--product THANH-PHAN.json]

In ra một dòng JSON {"status", "reason"}: PASS khi biết chắc nguồn của gói, BLOCKED khi thiếu thông tin.
--package là tệp ZIP hoặc bộ cài mà bản này đi ra. Với ZIP, từng tệp được đối chiếu với gói. --product (hoặc biến RBV_PRODUCT) là bảng thành phần do lượt dựng
ghi ra (tools/components.py): mã băm của hai gói, và của từng tệp trong bản cài. Bộ cài không cho biết bên trong có gì, nên bản cài từ nó chỉ được coi là biết
nguồn khi khớp bảng này từng tệp một, cùng commit và cùng phiên bản. Đường dẫn trong hồ sơ được rút gọn để không mang tên người dùng.
"""
import argparse
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import zipfile
import zlib
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    return h.hexdigest()


def git(*args):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, encoding="utf-8")
    return r.stdout.rstrip() if r.returncode == 0 else ""


def tidy(path):
    """Đường dẫn không mang tên người dùng: phần thư mục cá nhân thành ~."""
    text, home = str(path), os.path.expanduser("~")
    return "~" + text[len(home):] if text.lower().startswith(home.lower()) else text


def source(app):
    """Commit của sản phẩm và từng thành phần, đọc từ NOTICE nằm trong chính bản đang thử."""
    try:
        text = (Path(app) / "NOTICE").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    m = re.search(r"source code of this version, (\S+) with editors\s+(\S+?), is commit ([0-9a-f]{40}) of (\S+?):", text)
    if not m:
        return {}
    tail = text[m.end():].split("The written offers above")[0]
    return {"version": m[1], "editors": m[2], "commit": m[3], "repo": m[4],
            "components": dict(re.findall(r"(?m)^([A-Za-z][\w-]*) ([0-9a-f]{40})\s*$", tail))}


def crc32(path):
    value = 0
    with open(path, "rb") as f:
        while block := f.read(1 << 20):
            value = zlib.crc32(block, value)
    return value


# Bộ chuyển tự ghi mã JavaScript đã biên dịch vào đây ở lần chạy đầu, khi có quyền ghi
GENERATED = re.compile(r"editors/sdkjs/(word|cell|slide|visio|pdf)(/src)?/[\w.-]+\.cache")


# Bộ cài để lại chương trình gỡ và ghi cách nó được cài
INSTALLED = re.compile(r"unins\d{3}\.(exe|dat|msg)|converter/package\.config")


def same_as_product(app, product, form):
    """So từng tệp của bản cài với bảng thành phần của lượt dựng bằng SHA-256. Trả về (khác biệt, tệp do ứng dụng hoặc bộ cài sinh ra)."""
    tree = (product.get("package") or {}).get("tree") or {}
    if not tree:
        return ["bảng thành phần không ghi mã băm từng tệp"], []
    diff, here = [], {p.relative_to(app).as_posix(): p for p in Path(app).rglob("*") if p.is_file()}
    for name, want in tree.items():
        if name not in here:
            diff.append(f"thiếu {name}")
        elif sha256(here[name]) != want:
            diff.append(f"khác {name}")
    extra = here.keys() - tree.keys()
    made = sorted(n for n in extra if GENERATED.fullmatch(n) or (form == "installer" and INSTALLED.fullmatch(n)))
    return diff + [f"thừa {n}" for n in sorted(extra - set(made))], made


def file_version(path):
    if os.name != "nt":
        return ""
    r = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-Item -LiteralPath $env:RBV_EXE).VersionInfo.FileVersion"],
                       capture_output=True, text=True, timeout=60, env={**os.environ, "RBV_EXE": str(path)})
    return r.stdout.strip()


def same_as_zip(app, package):
    """So từng tệp của bản giải nén với ZIP bằng CRC-32. Trả về (khác biệt, tệp do chính ứng dụng sinh ra)."""
    diff = []
    with zipfile.ZipFile(package) as z:
        entries = {i.filename: i for i in z.infolist() if not i.is_dir()}
        for name, info in entries.items():
            p = Path(app) / name
            if not p.is_file():
                diff.append(f"thiếu {name}")
            elif p.stat().st_size != info.file_size or crc32(p) != info.CRC:
                diff.append(f"khác {name}")
        extra = {p.relative_to(app).as_posix() for p in Path(app).rglob("*") if p.is_file()} - set(entries)
        generated = sorted(n for n in extra if GENERATED.fullmatch(n))
        diff += [f"thừa {n}" for n in sorted(extra - set(generated))]
    return diff, generated


def machine():
    """Máy đang thử: hệ điều hành, màn hình, phông, WPS, bộ gõ, máy in. Rỗng khi không hỏi được."""
    if os.name != "nt":
        return {"os": platform.platform()}
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(Path(__file__).with_name("machine.ps1"))],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError, OSError, subprocess.TimeoutExpired):
        return {}


def against(product, table, app, package, form):
    """Những chỗ mà bản đang thử, gói và bảng thành phần của lượt dựng nói khác nhau."""
    why, made = [], table.get("product") or {}
    if made.get("commit") != product.get("commit"):
        why.append(f"bản đang thử là commit {str(product.get('commit'))[:7]}, bảng thành phần là của commit {str(made.get('commit'))[:7]}")
    listed = {v: k for k, v in (table.get("packages") or {}).items()}
    if package and product.get("package_sha256") not in listed:
        why.append(f"mã băm của {Path(package).name} không có trong bảng thành phần, nên không phải gói của lượt dựng đó" if listed else "bảng thành phần không ghi mã băm của gói nào")
    want = ((table.get("package") or {}).get("binaries") or {}).get("editors.exe", {}).get("version")
    if want and product.get("exe_version") and want != product["exe_version"]:
        why.append(f"editors.exe là bản {product['exe_version']}, bảng thành phần ghi {want}")
    if form == "installer" and package and want:
        product["installer_version"] = file_version(package)
        if product["installer_version"] and product["installer_version"].strip() != want:
            why.append(f"bộ cài là bản {product['installer_version']}, chương trình là bản {want}")
    product["differs_from_product"], product["generated_files"] = same_as_product(app, table, form)
    product["product_sha256"] = (table.get("package") or {}).get("sha256")
    if product["differs_from_product"]:
        why.append(f"bản đang thử khác bảng thành phần ở {len(product['differs_from_product'])} tệp, đầu tiên: {product['differs_from_product'][0]}")
    return why


def collect(app, samples=None, package=None, command=None, table=None):
    """Trả về (hồ sơ, trạng thái, lý do)."""
    app, why = Path(app), []
    product = source(app)
    exe = app / "editors.exe"
    if exe.is_file():
        product["editors_exe_sha256"] = sha256(exe)
        product["exe_version"] = file_version(exe)
    brand = json.loads((ROOT / "brand" / "brand.json").read_text(encoding="utf-8"))
    if not product.get("commit"):
        why.append("NOTICE không cho biết commit của bản đang thử")
    elif product["components"].get("DesktopEditors") != brand["upstream_commit"]:
        why.append("commit nền trong gói khác commit đang ghim")
    if package:
        package = Path(package)
        if not package.is_file():
            why.append("không có tệp gói để đối chiếu")
        else:
            product.update(package=package.name, package_sha256=sha256(package), form="zip" if package.suffix.lower() == ".zip" else "installer")
            if product["form"] == "zip":
                product["differs_from_package"], product["generated_files"] = same_as_zip(app, package)
                if product["differs_from_package"]:
                    why.append(f"bản đang thử khác ZIP ở {len(product['differs_from_package'])} tệp, đầu tiên: {product['differs_from_package'][0]}")
    else:
        why.append("chưa cho biết tệp gói (--package)")
    table = table or os.environ.get("RBV_PRODUCT")
    if table:
        try:
            why += against(product, json.loads(Path(table).read_text(encoding="utf-8")), app, package if package and package.is_file() else None, product.get("form"))
        except (OSError, ValueError) as e:
            why.append(f"không đọc được bảng thành phần: {type(e).__name__}")
    elif product.get("form") == "installer":
        why.append("bộ cài không cho biết từng tệp của nó: cần bảng thành phần của lượt dựng (--product)")
    here = machine()
    if not here:
        why.append("không đọc được thông tin máy")
    tools = {"python": platform.python_version()}
    for name in ("openpyxl", "pypdfium2", "pypdf"):
        try:
            from importlib.metadata import version
            tools[name] = version(name)
        except Exception:
            tools[name] = None
    status = git("status", "--porcelain", "--", "tests", "tools", "brand", "patches")
    data = {
        "schema": 1,
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "product": product,
        "upstream_pin": brand["upstream_commit"],
        "suite": {"commit": git("rev-parse", "HEAD"), "changed": [line[3:] for line in status.splitlines()]},
        "app": tidy(app.resolve()),
        "samples": {p.name: sha256(p) for p in sorted(Path(samples).iterdir()) if p.is_file()} if samples and Path(samples).is_dir() else {},
        "machine": here,
        "tools": tools,
        "command": [tidy(a) for a in command or []],
    }
    return data, "BLOCKED" if why else "PASS", "; ".join(why) or None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--app", required=True)
    ap.add_argument("--samples")
    ap.add_argument("--package")
    ap.add_argument("--product", help="bảng thành phần do lượt dựng ghi ra")
    ap.add_argument("--command", default="[]", help="lệnh đã chạy, dạng mảng JSON")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    data, status, why = collect(a.app, a.samples, a.package, json.loads(a.command), a.product)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "manifest.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"status": status, "reason": why, "version": data["product"].get("exe_version") or "?", "commit": data["product"].get("commit")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
