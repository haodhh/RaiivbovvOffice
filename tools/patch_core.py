#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Áp các bản vá được phép lên kho core, rồi ghi thành một commit có cây mã nguồn biết trước.

    python tools/patch_core.py --plan                    in kế hoạch: có vá không, cây sau khi vá, có cần dựng lại WebAssembly không
    python tools/patch_core.py <thư mục core>            vá và commit
    python tools/patch_core.py <thư mục core> --install <gói đã giải nén>
                                                         đặt gói lõi tự dựng vào chỗ mà bước dựng ứng dụng tìm
    python tools/patch_core.py <thư mục core> --describe <tệp.json>
                                                         ghi lõi đang dùng: cây, commit gốc, bản vá; tệp này đi cùng bản dựng

core không bao giờ bị sửa ngoài công cụ này. Mỗi bản vá phải có trong core-patches/allowed.json kèm mã băm, lý do và phạm vi
thư mục. Gói lõi dựng sẵn của bản gốc được tìm theo mã cây mã nguồn (git tree), nên khi core đã vá thì gói cũ không khớp
và không thể bị dùng nhầm: phải có đúng gói dựng từ cây đó. Bỏ bản vá đi thì cây trở lại như gốc và gói gốc lại dùng được.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "core-patches"
MARKER = ".core-package.json"
# Thư mục của core được biên dịch vào bản WebAssembly mà các trình soạn thảo dùng (CMakeLists.txt, nhánh EMSCRIPTEN)
WASM = ("Common", "DesktopEditor", "DjVuFile", "DocxRenderer", "OfficeUtils", "PdfFile", "UnicodeConverter", "XpsFile")


class Refused(Exception):
    pass


def git(core, *args, data=None):
    env = {**os.environ, "GIT_AUTHOR_NAME": "RaiivbovvOffice", "GIT_AUTHOR_EMAIL": "core@raiivbovvoffice.invalid", "GIT_AUTHOR_DATE": "2026-12-27T00:00:00Z",
           "GIT_COMMITTER_NAME": "RaiivbovvOffice", "GIT_COMMITTER_EMAIL": "core@raiivbovvoffice.invalid", "GIT_COMMITTER_DATE": "2026-12-27T00:00:00Z"}
    r = subprocess.run(["git", "-C", str(core), "-c", "core.autocrlf=false", "-c", "core.longpaths=true", *args], input=data, capture_output=True, env=env)
    if r.returncode:
        raise Refused(f"git {' '.join(args[:3])}: {r.stderr.decode('utf-8', 'replace').strip()[:600]}")
    return r.stdout.decode("utf-8", "replace").strip()


def edited(core):
    """Những tệp đã bị sửa. Hỏi theo thiết lập của chính bản mã đó: Git trên Windows có thể đã đổi LF thành CRLF khi lấy về, ép luật khác thì tệp nào cũng thành "đã sửa"."""
    r = subprocess.run(["git", "-C", str(core), "-c", "core.longpaths=true", "status", "--porcelain"], capture_output=True)
    if r.returncode:
        raise Refused(f"git status: {r.stderr.decode('utf-8', 'replace').strip()[:600]}")
    return r.stdout.decode("utf-8", "replace").strip()


def content(path):
    """Nội dung bản vá với xuống dòng LF, để mã băm giống nhau trên mọi máy."""
    return path.read_bytes().replace(b"\r\n", b"\n")


def load(folder=FOLDER):
    """Danh sách bản vá đã được duyệt. Có tệp lạ, thiếu tệp, sai mã băm hay ra ngoài phạm vi thì từ chối tất cả."""
    allowed = json.loads((folder / "allowed.json").read_text(encoding="utf-8"))
    listed, files = {p["file"]: p for p in allowed["patches"]}, sorted(p.name for p in folder.glob("*.patch"))
    if len(listed) != len(allowed["patches"]) or sorted(listed) != files:
        raise Refused(f"danh sách cho phép {sorted(listed)} khác các tệp đang có {files}")
    for name in files:
        entry, data = listed[name], content(folder / name)
        if hashlib.sha256(data).hexdigest() != entry["sha256"]:
            raise Refused(f"{name} đã đổi so với bản được duyệt")
        for key in ("why", "test"):
            if not entry.get(key):
                raise Refused(f"{name} thiếu {key}")
        touched = re.findall(r"(?m)^(?:\+\+\+ b|--- a)/(.+?)\s*$", data.decode("utf-8"))
        if not touched:
            raise Refused(f"{name} không sửa tệp nào")
        outside = [f for f in touched if not any(f.startswith(p) for p in entry["paths"])]
        if outside:
            raise Refused(f"{name} sửa ngoài phạm vi đã ghi: {outside[0]}")
        if not entry["wasm"] and any(f.split("/")[0] in WASM for f in touched):
            raise Refused(f"{name} đụng phần dùng chung với WebAssembly nhưng ghi là không")
    return allowed


def apply(core, allowed, folder=FOLDER):
    """Vá trên chỉ mục rồi commit. Mã cây chỉ phụ thuộc nội dung, nên giống nhau trên Windows và Linux."""
    head = git(core, "rev-parse", "HEAD")
    if git(core, "rev-parse", "HEAD^{tree}") == allowed["tree"]:
        return allowed["tree"]                                        # đã vá từ trước
    if head != allowed["core_commit"]:
        raise Refused(f"core đang ở {head[:12]}, bản vá viết cho {allowed['core_commit'][:12]}")
    if found := edited(core):
        raise Refused("core đang có thay đổi khác: " + "; ".join(found.splitlines()[:5]))
    for entry in allowed["patches"]:
        git(core, "apply", "--cached", "--whitespace=nowarn", "-", data=content(folder / entry["file"]))
    git(core, "commit", "-q", "--no-verify", "-m", "RaiivbovvOffice: " + ", ".join(p["file"] for p in allowed["patches"]))
    changed = git(core, "diff", "--name-only", "HEAD~1", "HEAD").splitlines()
    git(core, "checkout", "-q", "HEAD", "--", *changed)
    tree = git(core, "rev-parse", "HEAD^{tree}")
    if tree != allowed["tree"]:
        raise Refused(f"cây sau khi vá là {tree}, danh sách ghi {allowed['tree']}")
    if found := edited(core):
        raise Refused("core còn thay đổi sau khi commit: " + "; ".join(found.splitlines()[:5]))
    return tree


def install(core, package, dest, platform, product):
    """Đặt gói vào dest theo quy ước của core_package.py, sau khi kiểm nó được dựng từ đúng cây đang có."""
    tree = git(core, "rev-parse", "HEAD^{tree}")
    manifest = json.loads((Path(package) / f"{platform}--{product}.json").read_text(encoding="utf-8"))
    archive = Path(package) / f"{platform}--{product}.tar.gz"
    wrong = [f"{k} là {manifest.get(k)}, cần {v}" for k, v in {"tree": tree, "platform": platform, "product": product}.items() if manifest.get(k) != v]
    h = hashlib.sha256()
    with open(archive, "rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    if h.hexdigest() != manifest["sha256"]:
        wrong.append("tệp nén không khớp mã băm trong hồ sơ của nó")
    if wrong:
        raise Refused("gói lõi không đúng: " + "; ".join(wrong))
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    import tarfile
    with tarfile.open(archive, "r:gz") as tar:
        tar.extractall(dest, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))
    (dest / MARKER).write_text(json.dumps(dict(manifest, channel="main"), indent=2) + "\n", encoding="utf-8")
    return tree


def describe(core, allowed):
    """Lõi nào nằm trong bản dựng, để phân biệt gói gốc với gói đã vá sau này."""
    tree = git(core, "rev-parse", "HEAD^{tree}")
    patched = bool(allowed["patches"]) and tree == allowed["tree"]
    if allowed["patches"] and not patched:
        raise Refused(f"core chưa được vá: cây {tree}, cần {allowed['tree']}")
    return {"tree": tree, "commit": allowed["core_commit"] if patched else git(core, "rev-parse", "HEAD"), "built_by": "RaiivbovvOffice" if patched else "Euro-Office",
            "patches": [{"file": p["file"], "sha256": p["sha256"]} for p in allowed["patches"]] if patched else []}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("core", nargs="?", type=Path)
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--install", type=Path, metavar="GÓI", help="thư mục chứa <platform>--<product>.tar.gz và .json")
    ap.add_argument("--dest", type=Path, help="nơi đặt gói khi dùng --install")
    ap.add_argument("--describe", type=Path, metavar="TỆP", help="ghi JSON mô tả lõi đang có")
    ap.add_argument("--platform", default="windows-x64")
    ap.add_argument("--product", default="desktop")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        allowed = load()
        if a.plan:
            print(f"patched={'true' if allowed['patches'] else 'false'}")
            print(f"tree={allowed['tree'] if allowed['patches'] else ''}")
            print(f"commit={allowed['core_commit']}")
            print(f"wasm={'true' if any(p['wasm'] for p in allowed['patches']) else 'false'}")
        elif not a.core:
            ap.error("cần thư mục core")
        elif a.describe:
            info = describe(a.core, allowed)
            a.describe.parent.mkdir(parents=True, exist_ok=True)
            a.describe.write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(json.dumps(info, ensure_ascii=False))
        elif a.install:
            print("gói lõi của cây", install(a.core, a.install, a.dest, a.platform, a.product), "đã vào", a.dest)
        elif allowed["patches"]:
            print("core đã vá, cây", apply(a.core, allowed))
        else:
            print("không có bản vá nào cho core")
    except Refused as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
