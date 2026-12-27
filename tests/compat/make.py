#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Tạo bộ tệp mẫu có đáp án và đối chiếu với manifest.json.

    python tests/compat/make.py <thư mục> [--only DOCX-01,XLSX-05] [--real <thư mục tệp thật>]
    python tests/compat/make.py --write        ghi lại manifest.json sau khi chủ ý đổi bộ mẫu

Mỗi mẫu có <mã>-<tên>.<đuôi> và <mã>.json chứa đáp án: keep là những gì phải còn, edit là thao tác sửa và kết quả phải ra. Bộ gồm 120 chỗ: 100 tệp do
corpus/ dựng lại được từng byte ở mọi máy, 20 chỗ dành cho tệp thật đã xóa thông tin riêng. Tệp thật nằm ngoài kho công khai và được đối chiếu bằng
SHA-256. Tệp phụ (PHU-...) là những trường hợp khó, không tính vào 120. Mã thoát: 0 đủ và đúng, 1 sai hoặc trùng, 2 gọi sai, 3 thiếu tệp thật.
"""
import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from corpus import books, docs, pdfs, slides  # noqa: E402

MANIFEST = HERE / "manifest.json"
GROUPS = {"docx": (docs, 35, "Microsoft Office Word"), "xlsx": (books, 40, "Microsoft Excel"), "pptx": (slides, 20, "Microsoft Office PowerPoint"), "pdf": (pdfs, 25, "trình ghi PDF của bộ mẫu")}
LANGS = {"-cz": "cs-CZ", "-en": "en-US"}


def build(only=()):
    """Từng mẫu: (thông tin, nội dung tệp, đáp án)."""
    for kind, (module, _, app) in GROUPS.items():
        for key, slug, make, critical, why in [*module.FILES, *getattr(module, "EXTRA", [])]:
            if only and key not in only:
                continue
            made, edit = make()
            data = made.bytes()
            answer = {"id": key, "keep": made.keep, "edit": edit}
            text = json.dumps(answer, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
            info = {"set": "extra"} if key.startswith("PHU") else {}
            info |= {"id": key, "file": f"{key.lower()}-{slug}.{kind}", "kind": kind, "critical": bool(critical), "about": why, "origin": "generated", "rights": "AGPL-3.0-only, dữ liệu bịa",
                    "locale": next((v for k, v in LANGS.items() if slug.endswith(k)), "vi-VN"), "fonts": fonts(made), "made_by": f"tests/compat/corpus, theo cấu trúc của {app}",
                    "sha256": hashlib.sha256(data).hexdigest(), "answer_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}
            yield info, data, text


def fonts(made):
    if hasattr(made, "used"):
        return ["Open Sans (nhúng)"]
    return sorted({getattr(made, "font", None) or next(iter(f for f in ("Calibri", "Arial", ".VnTime", "VNI-Times", "Times New Roman") if any(f'"{f}"' in s for s in getattr(made, "styles", [])[:1])), "Calibri")})


def write():
    old = {e["id"]: e for e in json.loads(MANIFEST.read_text(encoding="utf-8"))["files"]} if MANIFEST.is_file() else {}
    rows = [info for info, _, _ in build()]
    for kind, (module, total, _) in GROUPS.items():
        for n in range(len(module.FILES) + 1, total + 1):
            key = f"{kind.upper()}-{n:02}"
            rows.append(old.get(key) if old.get(key, {}).get("sha256") else {"id": key, "kind": kind, "critical": True, "about": "chỗ dành cho tệp thật", "origin": "real", "rights": "", "sha256": None})
    rows.sort(key=lambda e: ("set" in e, list(GROUPS).index(e["kind"]), e["id"]))
    MANIFEST.write_text(json.dumps({"version": 1, "files": rows}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return rows


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("folder", nargs="?", type=Path)
    ap.add_argument("--only", default="")
    ap.add_argument("--real", type=Path)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.write:
        rows = write()
        main = [e for e in rows if "set" not in e]
        print(f"đã ghi {MANIFEST.name}: {sum(e['origin'] == 'generated' for e in main)} tệp dựng, {sum(e['origin'] == 'real' for e in main)} chỗ cho tệp thật, {sum(e['critical'] for e in main)} trọng yếu, thêm {len(rows) - len(main)} tệp phụ")
        return 0
    if not a.folder:
        ap.error("cần thư mục đích, hoặc --write")
    only = {k for k in a.only.split(",") if k}
    listed = {e["id"]: e for e in json.loads(MANIFEST.read_text(encoding="utf-8"))["files"]}
    if unknown := only - listed.keys():
        ap.error(f"không có mã {', '.join(sorted(unknown))}")
    a.folder.mkdir(parents=True, exist_ok=True)
    wrong, missing, made = [], [], 0
    for info, data, text in build(only):
        entry = listed.get(info["id"])
        if entry is None or any(entry.get(k) != info[k] for k in ("sha256", "answer_sha256", "file")):
            wrong.append(f"{info['id']}: khác bản ghi trong manifest.json")
        (a.folder / info["file"]).write_bytes(data)
        (a.folder / f"{info['id']}.json").write_text(text, encoding="utf-8", newline="\n")
        made += 1
    stored = {hashlib.sha256(p.read_bytes()).hexdigest(): p for p in sorted(a.real.rglob("*")) if p.is_file()} if a.real else {}
    for key, e in listed.items():
        if e["origin"] != "real" or only and key not in only:
            continue
        source = stored.get(e["sha256"]) if e["sha256"] else None
        if source is None:
            missing.append(key)
        else:
            shutil.copyfile(source, a.folder / e["file"])
            made += 1
    hashes = [e["sha256"] for e in listed.values() if e["sha256"]]
    if len(set(hashes)) != len(hashes):
        wrong.append("manifest.json có hai mẫu trùng nội dung")
    for w in wrong:
        print("SAI  ", w)
    print(f"{made} tệp trong {a.folder}, {len(wrong)} sai, {len(missing)} tệp thật chưa có" + (f": {', '.join(missing)}" if missing else ""))
    return 1 if wrong else 3 if missing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
