#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Ghi lại một bản dựng gồm những gì, để sau này biết nó đi ra từ đâu và hai bản khác nhau ở chỗ nào.

    python tools/components.py <thư mục cài> --out thanh-phan.json [--source <cây mã nguồn>] [--packages SHA256SUMS.txt] [--download <tệp>=<địa chỉ> ...]
    python tools/components.py --diff <cũ.json> <mới.json>

Gồm: commit của kho này và của từng thành phần gốc, gói lõi, máy và trình biên dịch, ảnh Docker, tệp khóa phiên bản, thư viện C++ kèm số phiên bản, tệp tải về
kèm mã băm, phiên bản ghi trong từng DLL và EXE, mã băm của từng tệp trong gói và một mã băm chung cho cả gói, mã băm của ZIP và bộ cài làm ra từ đó
(--packages), nên tests/m0/manifest.py biết một bản đã cài có đúng là của gói này không. Mã 1 khi --diff thấy khác. Một tệp JavaScript,
bản dịch, mẫu hay từ điển đổi một byte cũng là khác, dù số tệp không đổi. Chỉ giờ dựng và mã lượt chạy là không tính.
"""
import argparse
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCKS = ("package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "vcpkg.json", "vcpkg-configuration.json", "conanfile.txt", "docker-bake.hcl")
SKIP = {".git", "node_modules"}
MADE = {"common", "desktopeditors"}                                   # thư mục kết quả nằm ngay trong cây mã nguồn lúc dựng


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while part := f.read(1 << 20):
            h.update(part)
    return h.hexdigest()


def run(*cmd, cwd=None):
    try:
        r = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def walk(folder, skip=frozenset(), top=frozenset()):
    for here, folders, files in os.walk(folder):
        folders[:] = sorted(f for f in folders if f not in skip and not (f in top and Path(here) == Path(folder)))
        yield from (Path(here) / f for f in sorted(files))


def sources(tree):
    """Commit và địa chỉ của cây mã gốc và mọi thành phần bên trong."""
    rows = [{"name": "DesktopEditors", "url": run("git", "remote", "get-url", "origin", cwd=tree), "commit": run("git", "rev-parse", "HEAD", cwd=tree)}]
    listed = run("git", "submodule", "foreach", "--recursive", "--quiet", 'echo "$displaypath|$(git remote get-url origin)|$(git rev-parse HEAD)"', cwd=tree)
    return rows + [dict(zip(("name", "url", "commit"), line.split("|"))) for line in listed.splitlines() if line.count("|") == 2]


def recipes(tree):
    """Tệp khóa phiên bản, ảnh Docker và gói C++ mà việc dựng dùng tới."""
    locks, images, ports = {}, set(), {}
    for p in walk(tree, SKIP, MADE):
        rel = p.relative_to(tree).as_posix()
        if p.name in LOCKS:
            locks[rel] = digest(p)
        if "Dockerfile" in p.name or p.suffix == ".hcl":
            text = p.read_text(encoding="utf-8", errors="replace")
            images |= set(re.findall(r"(?im)^\s*FROM\s+(?:--platform=\S+\s+)?([^\s$]+[:@][^\s$]+)", text)) | set(re.findall(r'(?im)^\s*ARG\s+\w*IMAGE\w*="?([^\s"]+)', text))
        if rel.endswith("vcpkg/status"):
            for block in p.read_text(encoding="utf-8", errors="replace").split("\n\n"):
                f = dict(re.findall(r"(?m)^(\w[\w-]*): (.*)$", block))
                if "Package" in f and "Version" in f and "Feature" not in f and f.get("Status", "").endswith(" installed"):
                    ports[f"{f['Package']}:{f.get('Architecture', '')}"] = f["Version"] + (f"#{f['Port-Version']}" if "Port-Version" in f else "")
    return {"locks": locks, "images": sorted(images), "ports": dict(sorted(ports.items()))}


def machine():
    where = {k: os.environ[k] for k in ("ImageOS", "ImageVersion", "GITHUB_RUN_ID", "GITHUB_RUN_NUMBER", "GITHUB_SHA") if os.environ.get(k)}
    tools = {"python": platform.python_version(), "git": run("git", "--version"), "cmake": run("cmake", "--version").split("\n")[0], "node": run("node", "--version")}
    if os.name == "nt":
        finder = Path(os.environ.get("ProgramFiles(x86)", "")) / "Microsoft Visual Studio/Installer/vswhere.exe"
        root = run(finder, "-latest", "-products", "*", "-property", "installationPath")
        if root:
            tools["visual_studio"] = run(finder, "-latest", "-products", "*", "-property", "installationVersion")
            tools["msvc"] = ", ".join(sorted(p.name for p in (Path(root) / "VC/Tools/MSVC").glob("*")))
        tools["windows_sdk"] = ", ".join(sorted(p.name for p in (Path(os.environ.get("ProgramFiles(x86)", "")) / "Windows Kits/10/Include").glob("10.*")))
        inno = Path(os.environ.get("ProgramFiles(x86)", "")) / "Inno Setup 6/ISCC.exe"
        if inno.is_file():
            tools["inno_setup"] = versions([inno]).get(str(inno), "")
    return {"system": platform.platform(), **where, "tools": {k: v for k, v in tools.items() if v}}


def versions(paths):
    """Phiên bản ghi trong DLL và EXE. Windows đọc giúp, nơi khác thì để trống."""
    if os.name != "nt" or not paths:
        return {}
    script = ("[Console]::OutputEncoding = [Text.Encoding]::UTF8; $o = @{}; foreach ($p in ([Console]::In.ReadToEnd() | ConvertFrom-Json)) { $v = (Get-Item -LiteralPath $p).VersionInfo;"
              " $t = if ($v.FileVersion) { \"$($v.FileVersion)\".Trim() } else { '' }; $o[$p] = \"$t|$(\"$($v.ProductName)\".Trim())\" }; $o | ConvertTo-Json -Compress")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", script], input=json.dumps([str(p) for p in paths]), capture_output=True, text=True, encoding="utf-8", errors="replace")
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else {}


def package(folder):
    files = {p.relative_to(folder).as_posix(): digest(p) for p in walk(folder)}
    native = [folder / f for f in files if f.lower().endswith((".dll", ".exe"))]
    said = versions(native)
    whole = hashlib.sha256("".join(f"{h}  {n}\n" for n, h in sorted(files.items())).encode("utf-8")).hexdigest()
    return {"files": len(files), "sha256": whole, "tree": files, "binaries": {p.relative_to(folder).as_posix(): {"version": said.get(str(p), "|").split("|")[0], "product": said.get(str(p), "|").split("|")[1], "sha256": files[p.relative_to(folder).as_posix()]} for p in native}}


def packages(sums):
    """{tên gói: mã băm} từ tệp SHA256SUMS."""
    return {name: h for h, name in (line.split(None, 1) for line in Path(sums).read_text(encoding="utf-8-sig").splitlines() if line.strip())}


def collect(folder, source=None, downloads=(), sums=None):
    folder = Path(folder).resolve()
    core = folder / "converter" / "core.json"
    data = {"schema": 1, "made": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "product": {**{k: v for k, v in json.loads((ROOT / "brand/brand.json").read_text(encoding="utf-8")).items() if k in ("name", "version", "editors_version", "repo")}, "commit": run("git", "rev-parse", "HEAD", cwd=ROOT)},
            "core": json.loads(core.read_text(encoding="utf-8")) if core.is_file() else None, "machine": machine(), "downloads": [], "package": package(folder)}
    for item in downloads:
        path, _, url = item.partition("=")
        data["downloads"].append({"file": Path(path).name, "url": url, "sha256": digest(path), "bytes": Path(path).stat().st_size})
    if sums:
        data["packages"] = packages(sums)
    if source:
        data["sources"], data["recipes"] = sources(source), recipes(Path(source))
    return data


def flat(value, where=""):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from flat(v, f"{where}.{k}" if where else str(k))
    elif isinstance(value, list):
        for i, v in enumerate(value):
            name = v.get("name") or v.get("file") if isinstance(v, dict) else v
            yield from flat(v, f"{where}[{name if name else i}]")
    else:
        yield where, value


def diff(old, new):
    """[(chỗ, cũ, mới)], không kể giờ dựng và mã lượt chạy."""
    a, b = dict(flat(old)), dict(flat(new))
    skip = re.compile(r"^(made|machine\.GITHUB_\w+|packages\..*)$")      # gói mang giờ đóng gói, nên hai lượt dựng giống nhau vẫn ra hai mã
    out = [(k, a.get(k), b.get(k)) for k in sorted(a.keys() | b.keys()) if a.get(k) != b.get(k) and not skip.match(k)]
    # Bản ghi đời đầu chưa có mã băm từng tệp: mã băm chung vẫn cho biết là khác, chỉ không chỉ ra được tệp nào
    lists = [bool((d.get("package") or {}).get("tree")) for d in (old, new)]
    if lists[0] != lists[1]:
        out = [x for x in out if not x[0].startswith("package.tree.")] + [("package.tree", "có" if lists[0] else "chưa ghi", "có" if lists[1] else "chưa ghi")]
    return out


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("folder", nargs="?", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--source", type=Path)
    ap.add_argument("--packages", type=Path)
    ap.add_argument("--download", action="append", default=[])
    ap.add_argument("--diff", nargs=2, type=Path)
    a = ap.parse_args(argv)
    if a.diff:
        found = diff(*(json.loads(p.read_text(encoding="utf-8")) for p in a.diff))
        for where, old, new in found:
            print(f"{where}: {str(old)[:80]} -> {str(new)[:80]}")
        print(f"{len(found)} chỗ khác")
        return 1 if found else 0
    if not a.folder or not a.out:
        ap.error("cần thư mục cài và --out, hoặc --diff")
    data = collect(a.folder, a.source, a.download, a.packages)
    a.out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{data['package']['files']} tệp, {len(data['package']['binaries'])} tệp chạy, {len(data.get('sources', []))} nguồn, {len(data.get('recipes', {}).get('ports', {}))} thư viện C++, {len(data['downloads'])} tệp tải về -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
