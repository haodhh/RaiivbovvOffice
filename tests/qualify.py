#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Chạy các bộ thử của một máy trên một gói, và chấm cả lượt theo danh sách cố định tests/suites.json.

    python tests/qualify.py job <máy> --out <thư mục> [--app <thư mục cài>] [--package <zip|exe>] [--product THANH-PHAN.json] [--results <thư mục>] [--only chuyen,moi]
    python tests/qualify.py judge <thư mục chứa kết quả của mọi máy> [--product THANH-PHAN.json] [--ci] [--write nghiem-thu.json]

job: trước hết đối chiếu bản đang thử với gói và bảng thành phần của lượt dựng, từng tệp một; chạy từng bộ, bộ nào hỏng thì các bộ sau vẫn chạy; rồi đối chiếu lại.
Mỗi bộ có một báo cáo ở <out>/bao-cao/<bộ>.json: lệnh, giờ, mã thoát, commit và mã băm của sản phẩm, commit của bài thử, số mục đạt và chưa đạt, mã từng mục
chưa đạt. judge đọc mọi báo cáo và chỉ nhận khi đủ mọi bộ của mọi máy, cùng một gói, cùng một bài thử, không bộ nào hỏng, thiếu hay chỉ chạy một phần. --ci chỉ
đòi những máy mà GitHub tự chạy, và nói rõ còn thiếu máy nào trước khi nghiệm thu.

Mã thoát: 0 đủ và đúng, 1 có bộ sai, 2 gọi sai, 3 thiếu hoặc vướng.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE / "m0"))
import manifest  # noqa: E402

LIST = HERE / "suites.json"
OPEN = re.compile(r"^\s*(SAI|KHÁC|VƯỚNG|THIẾU|HỎNG|LỖI)\b")
GOOD = re.compile(r"^\s*ĐẠT\b")


def suites():
    return json.loads(LIST.read_text(encoding="utf-8"))["jobs"]


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def tests_now():
    status = manifest.git("status", "--porcelain", "--", "tests", "tools", "brand", "patches")
    return {"commit": manifest.git("rev-parse", "HEAD"), "changed": [line[3:] for line in status.splitlines()]}


def identify(job, app, package, product, came_from=None):
    """Bản đang thử là gì, và có đúng là của gói và lượt dựng đó không."""
    if came_from:                                                     # máy này chỉ đọc tệp do máy khác làm ra
        data = json.loads(Path(came_from).read_text(encoding="utf-8"))
        return dict(data, job=job, time=now(), tests=tests_now())
    table = json.loads(Path(product).read_text(encoding="utf-8")) if product else {}
    if app:
        data, status, why = manifest.collect(app, None, package, None, product)
        found = data["product"]
        found.pop("components", None)
    else:                                                             # vòng đời bộ cài: chưa có gì được cài, chỉ có tệp gói
        sums, sha = table.get("packages") or {}, manifest.sha256(package) if package and Path(package).is_file() else None
        why = "" if sha and sha in sums.values() else "mã băm của gói không có trong bảng thành phần" if sha else "không có tệp gói"
        status = "BLOCKED" if why else "PASS"
        found = {"commit": (table.get("product") or {}).get("commit"), "package": Path(package).name if package else None, "package_sha256": sha,
                 "product_sha256": (table.get("package") or {}).get("sha256"), "exe_version": ((table.get("package") or {}).get("binaries") or {}).get("editors.exe", {}).get("version")}
    if not product and status == "PASS":
        status, why = "BLOCKED", "không có bảng thành phần của lượt dựng (--product), nên chưa khóa được kết quả vào gói"
    return {"schema": 1, "job": job, "time": now(), "status": status, "reason": why or None, "product": found, "tests": tests_now()}


def announce(title, text):
    """Kết quả hiện ngay ở trang của lượt chạy trên GitHub, đọc được mà không cần đăng nhập."""
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(f"{title}\n\n```\n{text}\n```\n")
    if os.environ.get("GITHUB_ACTIONS"):
        lines = text.split("\n")
        if len(text.encode("utf-8")) > 3000:                          # GitHub cắt thông báo ở 4 KB: những dòng chưa đạt lên trước
            text = "\n".join([x for x in lines if not GOOD.match(x)] + ["---"] + [x for x in lines if GOOD.match(x)])
        name = title.replace("%", "%25").replace(":", "%3A").replace(",", "%2C")
        print(f"::notice title={name}::" + text.replace("%", "%25").replace("\r", "").replace("\n", "%0A"), flush=True)


def book_of(folder):
    """Mã từng mục phải có mà chưa đạt, đọc từ sổ do report.py chấm. None: bộ này không ghi được sổ."""
    try:
        data = json.loads((folder / "results.json").read_text(encoding="utf-8"))
        cases, verdict = data["cases"], data["verdict"]
    except (OSError, ValueError, KeyError):
        return None
    return {"profile": data.get("profile"), "accepted": verdict.get("accepted"), "counts": verdict["counts"], "problems": verdict["problems"],
            "open": [{"id": c["id"], "status": c["status"], "reason": c.get("reason")} for c in cases if c.get("required") and c["status"] != "PASS"]}


def run_suite(key, suite, names, out, source, partial):
    command = [names.get(a[1:-1], a) if re.fullmatch(r"\{\w+\}", a) else re.sub(r"\{(\w+)\}", lambda m: names[m[1]], a) for a in suite["run"]]
    if command[0] == "powershell":
        command = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", *command[1:]]
    begun, start, lines = now(), time.time(), []
    print(f"::group::{suite['name']}" if os.environ.get("GITHUB_ACTIONS") else f"== {suite['name']}", flush=True)
    try:
        with subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env={**os.environ, "PYTHONUTF8": "1"}) as p:
            for raw in p.stdout:
                line = raw.decode("utf-8", "replace").rstrip("\r\n")
                lines.append(line)
                print(line, flush=True)
        code = p.returncode
    except OSError as e:
        code = 127
        lines.append(f"không chạy được lệnh: {e}")
        print(lines[-1], flush=True)
    if os.environ.get("GITHUB_ACTIONS"):
        print("::endgroup::", flush=True)
    said = out / suite["says"] if suite.get("says") else None
    text = said.read_text(encoding="utf-8-sig", errors="replace").strip() if said and said.is_file() else "\n".join(lines).strip()
    book = book_of(out / suite["book"]) if suite.get("book") else None
    fine = code == 0 or code == suite.get("known_code")
    report = {"schema": 1, "job": source["job"], "suite": key, "name": suite["name"], "command": [manifest.tidy(a) for a in command], "started": begun, "seconds": round(time.time() - start, 1),
              "finished": now(), "code": code, "known": suite.get("known_why") if code and fine else None, "partial": partial, "source": source["status"],
              "product": {k: source["product"].get(k) for k in ("commit", "exe_version", "package", "package_sha256", "product_sha256")}, "tests": source["tests"],
              "good": sum(bool(GOOD.match(x)) for x in text.split("\n")), "open_lines": [x.strip()[:300] for x in text.split("\n") if OPEN.match(x)][:60], "book": book}
    if suite.get("book") and book is None:
        report["missing_book"] = suite["book"]
    write(out / "bao-cao" / f"{key}.json", report)
    announce(f"{suite['name']}, {source['name']}", text or "không có kết quả nào được ghi")
    return fine and "missing_book" not in report, code


def job(a):
    jobs = suites()
    if a.job not in jobs:
        print(f"không có máy {a.job!r}: {', '.join(jobs)}")
        return 2
    one, out, only = jobs[a.job], a.out.resolve(), [k for k in (a.only or "").split(",") if k]
    if set(only) - one["suites"].keys():
        print(f"--only chỉ nhận {', '.join(one['suites'])}")
        return 2
    out.mkdir(parents=True, exist_ok=True)
    came_from = a.results / f"ket-qua-{one['from']}" / "bao-cao" / "nguon.json" if one.get("from") else None
    app = None if one.get("only_package") or came_from else a.app
    try:
        source = identify(a.job, app, a.package, a.product, came_from)
    except (OSError, ValueError) as e:
        source = {"schema": 1, "job": a.job, "time": now(), "status": "BLOCKED", "reason": f"không biết đang thử gói nào: {type(e).__name__} {e}", "product": {}, "tests": tests_now()}
    source["name"] = one["name"]
    write(out / "bao-cao" / "nguon.json", source)
    p = source["product"]
    announce(f"Nguồn, {one['name']}", f"{'ĐẠT' if source['status'] == 'PASS' else 'VƯỚNG'}   {p.get('package')} {p.get('exe_version')}, commit {str(p.get('commit'))[:7]}, bài thử {source['tests']['commit'][:7]}" + (f": {source['reason']}" if source["reason"] else ""))
    print(f"{source['status']} {p.get('package')} {p.get('exe_version')} {str(p.get('commit'))[:7]} {source['reason'] or ''}", flush=True)
    names = {"python": os.environ.get("PYTHON") or sys.executable, "powershell": "powershell", "app": str(a.app or ""), "package": str(a.package or ""), "out": str(out), "results": str(a.results or "")}
    bad = [] if source["status"] == "PASS" else ["nguồn của gói"]
    for key, suite in one["suites"].items():
        if only and key not in only:
            continue
        good, code = run_suite(key, suite, names, out, source, bool(only))
        if not good:
            bad.append(f"{suite['name']} (mã {code})")
        if app and os.name == "nt":
            subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(HERE / "m0" / "stop_app.ps1"), "-Folder", str(a.app)], capture_output=True)
    if app:                                                           # các bộ thử không được đổi chính bản đang thử
        after = identify(a.job, app, a.package, a.product)
        source["after"] = {"status": after["status"], "reason": after["reason"], "time": after["time"]}
        write(out / "bao-cao" / "nguon.json", source)
        if after["status"] != "PASS" and source["status"] == "PASS":
            bad.append(f"bản đang thử đã đổi trong lúc thử: {after['reason']}")
    print("Tất cả đạt" if not bad else f"Chưa đạt: {', '.join(bad)}")
    return 1 if bad else 0


def judge(folder, product=None, ci=False, jobs=None):
    """(kết luận, mã). Đọc bao-cao/*.json ở bất kỳ đâu dưới thư mục; mỗi máy một bộ báo cáo."""
    jobs = jobs or suites()
    seen, sources, wrong, missing, notes = {}, {}, [], [], []
    for f in sorted(Path(folder).rglob("bao-cao/*.json")):
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            wrong.append(f"{f.name}: báo cáo hỏng")
            continue
        if f.name == "nguon.json":
            if r["job"] in sources:
                wrong.append(f"{r['job']}: có hai bộ báo cáo, không rõ dùng bộ nào")
            sources[r["job"]] = r
        else:
            seen[(r["job"], r["suite"])] = r
    table = json.loads(Path(product).read_text(encoding="utf-8")) if product else None
    commits, trees, tests = set(), set(), set()
    for key, one in jobs.items():
        where = f"{one['name']}"
        if ci and not one.get("ci"):
            notes.append(f"{where}: không chạy trên máy của GitHub, phải chạy riêng trên cùng gói trước khi nghiệm thu")
            continue
        s = sources.get(key)
        if not s:
            missing.append(f"{key}: không có báo cáo nào")
            continue
        if s["status"] != "PASS":
            missing.append(f"{key}: chưa biết rõ gói đang thử: {s['reason']}")
        if not one.get("only_package") and not one.get("from") and (s.get("after") or {}).get("status") != "PASS":
            (wrong if s.get("after") else missing).append(f"{key}: sau khi thử, bản đang thử {'không còn khớp gói: ' + str(s['after']['reason']) if s.get('after') else 'chưa được đối chiếu lại'}")
        commits.add(s["product"].get("commit"))
        trees.add(s["product"].get("product_sha256"))
        tests.add(s["tests"].get("commit"))
        if s["tests"].get("changed"):
            wrong.append(f"{key}: bài thử có sửa đổi chưa ghi vào Git: {', '.join(s['tests']['changed'][:3])}")
        if table and s["product"].get("package_sha256") not in (table.get("packages") or {}).values():
            wrong.append(f"{key}: gói {s['product'].get('package')} không phải của lượt dựng đang xét")
        form = "zip" if str(s["product"].get("package")).lower().endswith(".zip") else "installer"
        if one.get("form") and form != one["form"]:
            wrong.append(f"{key}: phải thử {'ZIP' if one['form'] == 'zip' else 'bộ cài'}, nhưng đã thử {s['product'].get('package')}")
        for name, suite in one["suites"].items():
            r, spot = seen.get((key, name)), f"{key}.{name} ({suite['name']})"
            if not r:
                missing.append(f"{spot}: không có báo cáo")
            elif r.get("partial"):
                missing.append(f"{spot}: chỉ chạy một phần để chẩn đoán")
            elif not r.get("finished"):
                missing.append(f"{spot}: dừng giữa chừng")
            else:
                if r["product"].get("commit") != s["product"].get("commit") or r["product"].get("package_sha256") != s["product"].get("package_sha256"):
                    wrong.append(f"{spot}: báo cáo là của gói khác")
                if r["tests"].get("commit") != s["tests"].get("commit"):
                    wrong.append(f"{spot}: báo cáo là của bài thử khác")
                if suite.get("book") and not r.get("book"):
                    missing.append(f"{spot}: không có sổ kết quả")
                blocked = [c["id"] for c in (r.get("book") or {}).get("open", []) if c["status"] != "FAIL"]
                failed = [c["id"] for c in (r.get("book") or {}).get("open", []) if c["status"] == "FAIL"]
                detail = ", ".join((failed + blocked)[:12]) or "; ".join(r.get("open_lines", [])[:6])
                if r["code"] == 3 and suite.get("known_code") != 3:
                    missing.append(f"{spot}: mã 3, còn vướng: {detail or 'không rõ mục nào'}")
                elif r["code"] not in (0, suite.get("known_code")):
                    wrong.append(f"{spot}: mã {r['code']}: {detail or 'không rõ mục nào'}")
                if r.get("known"):
                    notes.append(f"{spot}: {r['known']}")
    for what, values in (("commit của sản phẩm", commits), ("mã băm chung của sản phẩm", trees), ("commit của bài thử", tests)):
        if len(values) > 1:
            wrong.append(f"các máy không cùng {what}: {', '.join(sorted(str(v)[:12] for v in values))}")
        elif values == {None}:
            missing.append(f"không máy nào ghi {what}")
    if table and commits and commits != {(table.get("product") or {}).get("commit")}:
        wrong.append("commit của sản phẩm khác bảng thành phần")
    code = 1 if wrong else 3 if missing else 0
    return {"schema": 1, "time": now(), "ok": code == 0, "code": code, "scope": "ci" if ci else "full", "accepted": code == 0 and not ci, "product": {"commit": next(iter(commits), None), "sha256": next(iter(trees), None),
            "packages": (table or {}).get("packages")}, "tests": sorted(map(str, tests)), "wrong": wrong, "missing": missing, "notes": notes,
            "suites": [{"job": k[0], "suite": k[1], "code": r["code"], "seconds": r["seconds"], "good": r["good"], "counts": (r.get("book") or {}).get("counts")} for k, r in seen.items()]}, code


def told(v):
    lines = [f"Sản phẩm {str(v['product']['commit'])[:12]}, mã băm chung {str(v['product']['sha256'])[:16]}, bài thử {', '.join(t[:12] for t in v['tests'])}",
             f"{len(v['suites'])} báo cáo, {sum(s['good'] for s in v['suites'])} dòng đạt"]
    lines += [f"SAI     {x}" for x in v["wrong"]] + [f"THIẾU   {x}" for x in v["missing"]] + [f"GHI CHÚ {x}" for x in v["notes"]]
    lines.append("Đủ và đúng" + (", phần máy của GitHub" if v["scope"] == "ci" else ", dùng để nghiệm thu được") if v["ok"] else f"Chưa nghiệm thu được: {len(v['wrong'])} chỗ sai, {len(v['missing'])} chỗ thiếu")
    return "\n".join(lines)


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="what", required=True)
    j = sub.add_parser("job")
    j.add_argument("job")
    j.add_argument("--out", type=Path, required=True)
    for name in ("app", "package", "product", "results"):
        j.add_argument(f"--{name}", type=Path)
    j.add_argument("--only")
    g = sub.add_parser("judge")
    g.add_argument("folder", type=Path)
    g.add_argument("--product", type=Path)
    g.add_argument("--ci", action="store_true")
    g.add_argument("--write", type=Path)
    a = ap.parse_args(argv)
    if a.what == "job":
        return job(a)
    verdict, code = judge(a.folder, a.product, a.ci)
    if a.write:
        write(a.write, verdict)
    print(told(verdict))
    announce("Chấm cả lượt thử", told(verdict))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
