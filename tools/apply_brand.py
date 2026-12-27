#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Áp thương hiệu và các bản vá RaiivbovvOffice lên một bản mã nguồn Euro-Office.

    python tools/apply_brand.py <thư mục DesktopEditors> [--check] [--any-commit]

Thư mục đích phải là bản DesktopEditors đúng commit ghi trong brand/brand.json,
chưa sửa gì. Mọi thay đổi được tính xong trong bộ nhớ rồi mới ghi, nên khi có lỗi
thì mã nguồn vẫn nguyên. --check chỉ tính, không ghi. Kho core không bao giờ bị sửa,
vì gói lõi dựng sẵn chỉ dùng được khi core còn nguyên bản.
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "brand"))
import rules as R  # noqa: E402
import templates  # noqa: E402
import translations  # noqa: E402
import words  # noqa: E402

COMPONENTS = ("desktop-apps", "desktop-sdk", "dictionaries", "document-templates", "sdkjs", "web-apps")
TEXT = {".json", ".iss", ".less", ".txt"}


class Failure(Exception):
    pass


def load_brand():
    return json.loads((ROOT / "brand" / "brand.json").read_text(encoding="utf-8"))


def expander(brand):
    def expand(text):
        # @{...} của LESS và @@ của bản vá không bị đụng tới
        return re.sub(r"@([a-z][a-z_]*)@", lambda m: brand[m[1]] if m[1] in brand else m[0], text)
    return expand


class Tree:
    """Bản mã nguồn cùng những thay đổi chưa ghi. Chữ luôn được xử lý với xuống dòng LF."""

    def __init__(self, root):
        self.root, self.new, self.crlf = root, {}, {}

    def _disk(self, rel):
        return self.root / rel

    def exists(self, rel):
        return rel in self.new or self._disk(rel).is_file()

    def read(self, rel):
        if rel not in self.new:
            data = self._disk(rel).read_bytes()
            n = data.count(b"\r\n")
            self.crlf[rel] = n > 0 and n * 2 >= data.count(b"\n")
            return data.replace(b"\r\n", b"\n").decode("utf-8")
        return self.new[rel].decode("utf-8").replace("\r\n", "\n")

    def write_text(self, rel, text):
        data = text.encode("utf-8")
        self.new[rel] = data.replace(b"\n", b"\r\n") if self.crlf.get(rel) else data

    def glob(self, pattern):
        if "*" not in pattern:
            return [pattern] if self.exists(pattern) else []
        return sorted(p.relative_to(self.root).as_posix() for p in self.root.glob(pattern))

    def flush(self):
        for rel, data in self.new.items():
            p = self._disk(rel)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)


def patched_files(text):
    return [m[1] for m in re.finditer(r"(?m)^\+\+\+ b/(.+?)\s*$", text)]


def apply_patches(tree, expand, log):
    """git apply trên bản sao LF, để kết quả giống nhau trên Linux và Windows."""
    done = 0
    for comp in sorted(p.name for p in (ROOT / "patches").iterdir() if p.is_dir()):
        prefix = "" if comp == "DesktopEditors" else comp + "/"
        for patch in sorted((ROOT / "patches" / comp).glob("*.patch")):
            text = expand(patch.read_text(encoding="utf-8").replace("\r\n", "\n"))
            files = patched_files(text)
            if not files or comp == "core":
                raise Failure(f"{patch.name}: no file to patch, or a patch for core")
            with tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                for f in files:
                    if not tree.exists(prefix + f):
                        raise Failure(f"{patch.name}: {prefix + f} is gone")
                    (tmp / f).parent.mkdir(parents=True, exist_ok=True)
                    (tmp / f).write_bytes(tree.read(prefix + f).encode("utf-8"))
                r = subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "--whitespace=nowarn", "-"],
                                   input=text.encode("utf-8"), cwd=tmp, capture_output=True,
                                   env=git_env(tmp))
                if r.returncode:
                    raise Failure(f"{comp}/{patch.name} does not apply:\n{r.stderr.decode('utf-8', 'replace')}")
                for f in files:
                    tree.write_text(prefix + f, (tmp / f).read_bytes().decode("utf-8"))
            done += 1
            log(f"  patch  {comp}/{patch.name} ({len(files)} files)")
    return done


def git_env(tmp):
    import os
    # Không cho git tìm lên kho bên ngoài thư mục tạm
    return {**os.environ, "GIT_CEILING_DIRECTORIES": str(tmp.parent), "GIT_DIR": str(tmp / "none")}


def apply_copies(tree, expand):
    for src, dst in R.COPIES:
        files = [p for p in (tree.root / src).rglob("*") if p.is_file()]
        if not files:
            raise Failure(f"{src} is gone")
        for p in files:
            rel = p.relative_to(tree.root).as_posix()
            tree.new[expand(dst) + rel[len(src):]] = p.read_bytes()


def apply_rules(tree, expand, log):
    changed = 0
    for rule in R.RULES:
        path, repl = expand(rule.path), expand(rule.repl)
        files, total = tree.glob(path), 0
        for rel in files:
            text = tree.read(rel)
            if rule.regex:
                text, n = re.subn(rule.find, repl, text)
            else:
                n = text.count(rule.find)
                text = text.replace(rule.find, repl)
            if n:
                tree.write_text(rel, text)
            total += n
        if total != rule.count:
            raise Failure(f"{path}: expected {rule.count} of {rule.find!r}, found {total} in {len(files)} files")
        changed += total
    log(f"  rules  {len(R.RULES)} rules, {changed} replacements")


def apply_files(tree, expand, log):
    base, new, n = ROOT / "brand" / "files", {expand(f) for f in R.NEW_FILES}, 0
    for p in sorted(base.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(base).as_posix()
        if tree.exists(rel) == (rel in new):
            raise Failure(f"{rel}: " + ("upstream has this file now" if rel in new else "nothing to replace upstream"))
        data = p.read_bytes()
        if p.suffix in TEXT:
            data = expand(data.decode("utf-8").replace("\r\n", "\n")).encode("utf-8")
        tree.new[rel] = data
        n += 1
    log(f"  files  {n} brand files")


def add_modifications(tree, expand):
    rel = "MODIFICATIONS.txt"
    ours = expand((ROOT / "legal" / "MODIFICATIONS.txt").read_text(encoding="utf-8").replace("\r\n", "\n"))
    if not ours.startswith("Modifications to "):
        raise Failure("legal/MODIFICATIONS.txt must start with 'Modifications to '")
    tree.write_text(rel, tree.read(rel).rstrip("\n") + "\n\n" + ours)


# Tên gốc được phép còn lại: ghi công, bản quyền, giấy phép và tên giao thức nội bộ
ALLOWED = re.compile(r"copyright|©|\(c\)|SPDX-|Modified by|is based on|trademark|contributors|"
                     r"licen[cs]e|www\.onlyoffice\.ru|bugzilla|^\s*(//|\*|/\*|;)|#ifn?def _EuroOffice", re.I)
NAMES = re.compile(r"ONLYOFFICE|OnlyOffice|onlyoffice\.com|Euro-?Office|eurooffice\.example|teamlab", re.I)
VISIBLE = (R.SRC + "defines.h", R.SRC + "version.h", R.APP + "extras/projicons/src/version.h",
           R.SRC + "ccredentialstore.cpp", "desktop-sdk/ChromiumBasedEditors/lib/src/applicationmanager.cpp",
           R.SRC + "components/cfiledialog.cpp", R.SRC + "prop/cmainwindowimpl.cpp", R.APP + "langs/*.ts",
           R.PKG + "inno/common.iss", R.PKG + "inno/branding.iss", R.PKG + "inno/_code.iss", R.PKG + "inno/_messages.iss",
           R.START + "locale/*.js", R.START + "src/index.html.deploy", R.START + "noconnect/index.html.deploy",
           "web-apps/theme/raiivbovv/meta/config.json", "web-apps/apps/*/main/locale/*.json",
           "web-apps/apps/*/main/index.html.deploy")
LINUX_ONLY = re.compile(r'"(/?euro-office[^"]*|euro-?office-desktopeditors)"|org\.freedesktop\.Secret')


def leftovers(tree):
    out = []
    for pattern in VISIBLE:
        for rel in tree.glob(pattern):
            for i, line in enumerate(tree.read(rel).split("\n"), 1):
                if NAMES.search(line) and not ALLOWED.search(line) and not LINUX_ONLY.search(line):
                    out.append(f"{rel}:{i}: {line.strip()[:140]}")
    return out


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8")


def run(root, check=False, any_commit=False, log=print):
    brand = load_brand()
    expand = expander(brand)
    root = Path(root).resolve()
    if not (root / "build" / "docker-bake.hcl").is_file():
        raise Failure(f"{root} is not a DesktopEditors checkout")
    head = git(root, "rev-parse", "HEAD").stdout.strip()
    if head != brand["upstream_commit"] and not any_commit:
        raise Failure(f"upstream is at {head[:12] or 'no commit'}, brand.json pins {brand['upstream_commit'][:12]}")
    for comp in COMPONENTS:
        if not (root / comp / ".git").exists():
            raise Failure(f"{comp} is not checked out")
        if git(root / comp, "status", "--porcelain", "--untracked-files=no").stdout.strip():
            raise Failure(f"{comp} already has local changes")
    tree = Tree(root)
    apply_patches(tree, expand, log)
    apply_copies(tree, expand)
    apply_rules(tree, expand, log)
    apply_files(tree, expand, log)
    try:
        translations.fill(tree, log)
        translations.fill_native(tree, log)
        words.fill(tree, log)
        templates.fill(tree, log)
    except (translations.Missing, words.Unknown, templates.Broken) as e:
        raise Failure(str(e))
    add_modifications(tree, expand)
    left = leftovers(tree)
    if left:
        raise Failure("upstream names are still visible to users:\n" + "\n".join(left[:40]))
    if any(rel.startswith("core/") for rel in tree.new):
        raise Failure("core must stay unmodified")
    if not check:
        tree.flush()
    log(f"  {'would change' if check else 'changed'} {len(tree.new)} files, no upstream name left where users look")
    return tree


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("upstream", type=Path)
    ap.add_argument("--check", action="store_true", help="compute everything, write nothing")
    ap.add_argument("--any-commit", action="store_true", help="accept another upstream commit than the pinned one")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        run(a.upstream, a.check, a.any_commit)
    except Failure as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
