#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Sổ của một lượt chạy bộ mẫu: phải mở những tệp nào, sửa mấy lần, và lượt đó có làm đủ không.

    python tests/compat/ledger.py plan <thư mục mẫu> [--scope public|full] [--only DOCX-01,XLSX]
    python tests/compat/ledger.py audit <thư mục mẫu> <kết quả của roundtrip.mjs> [--rounds 2] [--scope ...] [--only ...]

plan in JSON: files (id, file, kind, critical, edits: số lần sửa ghi trong đáp án), missing, wrong, absent (chỗ dành cho tệp thật chưa có).
audit đối chiếu ket-qua.json với kế hoạch: đủ mã, không thừa không trùng, đủ số lần sửa, tệp lưu ra còn đó và đúng mã băm lúc lưu.
Mã 0: đủ và không có gì hỏng. 1: có chỗ sai. 3: chưa đủ, nên không được coi là đạt: thiếu mẫu, chỉ chạy một phần (--only), hoặc
hồ sơ full (nghiệm thu nội bộ) mà chưa có đủ 120 tệp chính. Hồ sơ public chạy với các mẫu dựng sẵn có tên trong manifest.json và nêu
rõ tên những tệp thật còn thiếu.
"""
import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
KINDS = ("docx", "xlsx", "pptx", "pdf")
TIMES = ("chỉ mở", "sửa một lần", "sửa hai lần")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def edits(answer):
    n, step = 0, answer.get("edit")
    while step:
        n, step = n + 1, step.get("then")
    return n


def plan(samples, scope="public", only=(), listed=None):
    listed = listed if listed is not None else json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))["files"]
    out = {"scope": scope, "only": list(only), "files": [], "missing": [], "wrong": [], "absent": []}
    twice = [k for k, n in Counter(e["id"] for e in listed).items() if n > 1]
    out["wrong"] += [f"{k}: có hai lần trong danh mục" for k in twice]
    names = set()
    for e in listed:
        if only and not any(e["id"].startswith(k) for k in only):
            continue
        if not e.get("sha256"):
            out["absent"].append(e["id"])
            continue
        path, answer = Path(samples) / e["file"], Path(samples) / f"{e['id']}.json"
        names |= {path.name, answer.name}
        if not path.is_file() or not answer.is_file():
            out["missing"].append(f"{e['id']}: thiếu {path.name if not path.is_file() else answer.name}")
            continue
        bad = [p.name for p, want in ((path, e["sha256"]), (answer, e["answer_sha256"])) if want and digest(p) != want]
        if bad:
            out["wrong"].append(f"{e['id']}: {', '.join(bad)} khác bản ghi trong danh mục")
            continue
        out["files"].append({"id": e["id"], "file": e["file"], "kind": e["kind"], "critical": e.get("critical", False), "extra": bool(e.get("set")), "edits": edits(json.loads(answer.read_text(encoding="utf-8")))})
    if not only and Path(samples).is_dir():
        out["strange"] = sorted(p.name for p in Path(samples).iterdir() if p.is_file() and p.name not in names)
    return out


def counts(files):
    main, more = ([f for f in files if f["extra"] is x] for x in (False, True))
    by = Counter(f["kind"] for f in main)
    return f"{len(main)} mẫu chính ({', '.join(f'{by[k]} {k.upper()}' for k in KINDS)}) và {len(more)} mẫu phụ"


def audit(p, results, folder, rounds):
    """[(mức, dòng)]: mức 1 là sai, 3 là thiếu, 0 là thông tin."""
    out, files = [], {f["id"]: f for f in p["files"]}
    ids = [r["id"] for r in results]
    out += [(1, f"mẫu hỏng: {w}") for w in p["wrong"]] + [(3, f"mẫu thiếu: {m}") for m in p["missing"]]
    out += [(1, f"{k}: có {n} kết quả") for k, n in Counter(ids).items() if n > 1]
    out += [(1, f"{k}: kết quả không có trong kế hoạch") for k in dict.fromkeys(ids) if k not in files]
    out += [(3, f"{k}: chưa chạy") for k in files if k not in ids]
    if not files:
        out.append((3, "không có mẫu nào để chạy"))
    want, done = Counter(), Counter()
    for f in files.values():
        want[min(f["edits"], rounds)] += 1
    for r in {r["id"]: r for r in results if r["id"] in files}.values():
        f, need = files[r["id"]], min(files[r["id"]]["edits"], rounds)
        opened, edited = sum("open" in x for x in r["rounds"]), sum("diffs" in x for x in r["rounds"])
        if opened < max(1, need):
            out.append((1, f"{f['id']}: mở được {opened} lần, cần {max(1, need)}"))
        if edited < need:
            out.append((1, f"{f['id']}: sửa và đọc lại được {edited} lần, đáp án có {need}"))
        saved = Path(folder) / "tep" / f["file"]
        if not saved.is_file():
            out.append((1, f"{f['id']}: tệp lưu ra không còn"))
        elif need and r.get("saved") != digest(saved):
            out.append((1, f"{f['id']}: tệp lưu ra khác với lúc vừa lưu"))
        if opened >= max(1, need) and edited == need:
            done[need] += 1
    out.append((0, f"{counts(p['files'])}: " + ", ".join(f"{TIMES[n]} {done[n]}/{want[n]}" for n in range(min(rounds, 2) + 1))))
    for n in range(min(rounds, 2)):
        names = [f["id"] for f in files.values() if f["edits"] == n]
        if names:
            out.append((0, f"đáp án chỉ có {n} lần sửa: {', '.join(names)}"))
    if p["absent"]:
        out.append((3 if p["scope"] == "full" else 0, f"{len(p['absent'])} chỗ dành cho tệp thật chưa có: {', '.join(p['absent'])}"))
    if p["only"]:
        out.append((3, f"chỉ chạy {', '.join(p['only'])} để chẩn đoán, không phải cả bộ mẫu"))
    return out


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("what", choices=("plan", "audit"))
    ap.add_argument("samples", type=Path)
    ap.add_argument("done", type=Path, nargs="?")
    ap.add_argument("--scope", choices=("public", "full"), default="public")
    ap.add_argument("--only", default="")
    ap.add_argument("--rounds", type=int, default=2)
    a = ap.parse_args(argv)
    p = plan(a.samples, a.scope, [k for k in a.only.split(",") if k])
    if a.what == "plan":
        print(json.dumps(p, ensure_ascii=False))
        return 0
    path = a.done / "ket-qua.json"
    rows = audit(p, json.loads(path.read_text(encoding="utf-8")) if path.is_file() else [], a.done, a.rounds)
    for level, text in rows:
        print({0: "     ", 1: "SAI  ", 3: "THIẾU"}[level], text)
    levels = {level for level, _ in rows}
    return 1 if 1 in levels else 3 if 3 in levels else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
