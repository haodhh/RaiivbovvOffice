#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""So những gì WPS đọc được (wps_reopen.ps1) với nội dung thật của tệp.

    python tests/m0/reopen_check.py <kết quả của wps_reopen.ps1>

In một dòng JSON {absent, version, files: {tên tệp: {status, reason, note}}}. "WPS mở được" một mình không chứng minh
gì, vì WPS tự sửa tệp hỏng mà không báo. Mỗi tệp phải: đúng quy cách gói, WPS đọc ra đúng từng đoạn, từng ô, từng
trang chiếu như trong tệp, công thức cho cùng kết quả với giá trị đã lưu, và tệp trên đĩa không đổi.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import content  # noqa: E402
from near import near  # noqa: E402


def paragraphs(source):
    """Các đoạn có chữ của văn bản theo thứ tự đọc, ô bảng tính từng ô một."""
    out = []
    for b in source["blocks"]:
        out += [b[1]] if b[0] == "p" else [c for row in b[1] for c in row]
    return [t for t in map(content.flat, out) if t]


def spoken(text):
    """Chữ WPS trả về: \\r hết đoạn, \\a hết ô, ký tự điều khiển khác là chỗ của ảnh và trường."""
    parts = re.split(r"[\r\x07\x0b\x0c]", text or "")
    return [t for t in (content.flat(re.sub(r"[\x00-\x08\x0e-\x1f\ufffc]", "", p)) for p in parts) if t and t != "/"]


def lists(where, want, got):
    if want == got:
        return []
    for i in range(max(len(want), len(got))):
        a, b = (x[i] if i < len(x) else None for x in (want, got))
        if a != b:
            return [(f"{where} {i + 1}", a, b)]


def compare_sheets(source, wps):
    names = [s["name"] for s in source["sheets"]], [s["name"] for s in wps]
    if names[0] != names[1]:
        return [("danh sách trang tính", *names)], 0
    out, formulas = [], 0
    for s, t in zip(source["sheets"], wps):
        cells = t.get("cells") or {}
        for ref in sorted(set(s["cells"]) | set(cells), key=lambda k: (int(re.sub(r"\D", "", k)), len(k), k)):
            p, q, where = s["cells"].get(ref), cells.get(ref), f"{s['name']}!{ref}"
            if p is None or q is None:
                if p is None and q.get("value") in (None, "") and not q.get("formula"):
                    continue
                out.append((where, p and p["value"], q and q.get("value")))
                continue
            if p.get("formula"):
                formulas += 1
                if not content.same_formula(p["formula"], (q.get("formula") or "").lstrip("=")):
                    out.append((where + " công thức", p["formula"], q.get("formula")))
                    continue
            value, seen = p["value"], q.get("value")
            if value is None:
                out.append((where, "ứng dụng phải lưu sẵn giá trị của công thức", None))
            elif value[0] in ("number", "bool"):
                if not near(float(value[1]), float(seen) if isinstance(seen, bool) and value[0] == "bool" else seen):
                    out.append((where, value[1], seen))
            elif content.flat(str(value[1])) != content.flat(str(seen)):
                out.append((where, value[1], seen))
        if s["charts"] != t.get("charts", 0):
            out.append((f"{s['name']}: số biểu đồ", s["charts"], t.get("charts")))
    return out, formulas


def check(path, wps):
    """(trạng thái, lý do, ghi chú) của một tệp."""
    path = Path(path)
    if not wps.get("ok"):
        return "FAIL", f"WPS không mở được: {wps.get('error') or 'không rõ'}", None
    faults = content.package_faults(path)
    if faults:
        return "FAIL", f"gói sai quy cách ở {len(faults)} chỗ, đầu tiên {faults[0]}; WPS tự sửa nên vẫn mở được", None
    if wps.get("before") != wps.get("after") or not wps.get("before"):
        return "FAIL", "tệp trên đĩa đổi sau khi WPS mở để đọc", None
    if wps.get("name") != path.name:
        return "FAIL", f"WPS mở thành tệp tên {wps.get('name')!r}, tức là đã phục hồi thay vì đọc thẳng", None
    try:
        source, note = content.read(path), ""
    except content.Unreadable as e:
        return "FAIL", f"nội dung hỏng: {e}; WPS tự sửa nên vẫn mở được", None
    if source["kind"] == "text":
        want = paragraphs(source)
        found, note = lists("đoạn", want, spoken(wps.get("text"))), f"{len(want)} đoạn, {wps.get('pages')} trang"
    elif source["kind"] == "sheet":
        found, formulas = compare_sheets(source, wps.get("sheets") or [])
        note = f"{sum(len(s['cells']) for s in source['sheets'])} ô, {formulas} công thức tính ra đúng giá trị đã lưu"
    else:
        slides = [[t for t in map(content.flat, s or []) if t] for s in wps.get("slides") or []]
        want = [[content.flat(t) for t in s] for s in source["slides"]]
        found = [("số trang chiếu", len(want), len(slides))] if len(want) != len(slides) else [d for n, (a, b) in enumerate(zip(want, slides), 1) for d in lists(f"trang {n} đoạn", a, b)]
        note = f"{len(want)} trang, {sum(map(len, want))} đoạn"
    if found:
        where, want, got = found[0]
        return "FAIL", f"WPS đọc khác ở {len(found)} chỗ, đầu tiên {where}: cần {content.show(want)}, thấy {content.show(got)}", None
    return "PASS", None, note


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(argv) != 1:
        print(__doc__)
        return 2
    data = json.loads(Path(argv[0]).read_text(encoding="utf-8-sig"))
    if not data.get("present"):
        print(json.dumps({"absent": True, "files": {}}))
        return 0
    files = {}
    for path, r in (data.get("files") or {}).items():
        status, why, note = check(path, r)
        files[Path(path.replace("\\", "/")).name] = {"status": status, "reason": why, "note": note}
    print(json.dumps({"absent": False, "version": max((v.split(" ")[-1] for v in (data.get("versions") or {}).values()), key=len, default=""), "files": files}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
