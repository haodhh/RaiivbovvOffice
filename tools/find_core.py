#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Tìm gói lõi dùng được cho đúng cây mã nguồn, riêng từng nền. Quy trình Core dùng nó để biết còn phải dựng gì, Build dùng nó để biết lấy gói ở đâu.

    python tools/find_core.py [--this <mã lượt đang chạy>] [--need]

In từng dòng ten=gia-tri cho GITHUB_OUTPUT: patched, tree, commit, wasm như patch_core.py --plan, và với mỗi nền run_windows, run_wasm là mã lượt chạy giữ
gói dùng được, rỗng khi chưa có. --need: có nền nào thiếu thì mã 1 và nói rõ thiếu nền nào, vì sao từng gói đã thấy bị loại.

Hai nền là hai gói riêng và có thể nằm ở hai lượt chạy khác nhau. Một gói chỉ dùng được khi: tên mang đúng cây mã nguồn, chưa hết hạn, đến từ quy trình Core
(chạy riêng, hoặc do Build gọi) của chính kho này, trên nhánh main hay core, và lượt đó thành công. Gói còn sót lại của một lượt hỏng không được dùng, và cũng
không được làm cho việc dựng bị bỏ qua.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patch_core  # noqa: E402

PLATFORMS = {"windows": "windows-x64", "wasm": "wasm"}
MAKERS = (".github/workflows/core.yml", ".github/workflows/build.yml")
BRANCHES = ("main", "core")


class Unreachable(Exception):
    """Không hỏi được GitHub: khác với "không có gói", nên không được coi là phải dựng lại."""


def ask(path):
    r = subprocess.run(["gh", "api", f"repos/{os.environ['GITHUB_REPOSITORY']}/{path}"], capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise Unreachable(f"{path}: {(r.stderr or r.stdout).strip()[:300]}")
    return json.loads(r.stdout)


def refused(artifact, run, repo, this):
    """Vì sao gói này không dùng được, rỗng khi dùng được."""
    if artifact.get("expired"):
        return "đã hết hạn"
    if str(run.get("path", "")).split("@")[0] not in MAKERS:
        return f"đến từ {run.get('path')}"
    if (run.get("head_repository") or {}).get("full_name") != repo:
        return "đến từ kho khác"
    if run.get("head_branch") not in BRANCHES:
        return f"dựng từ nhánh {run.get('head_branch')}"
    # Lượt đang chạy chưa có kết luận, nhưng việc dựng lõi của nó đã xong thì mới tới được đây
    if str(run.get("id")) != str(this) and run.get("conclusion") != "success":
        return f"lượt đó kết thúc là {run.get('conclusion') or run.get('status')}"
    return ""


def find(name, repo, this="", api=ask):
    """(mã lượt, [lý do loại từng gói]). Gói mới nhất được xem trước."""
    why = []
    for a in sorted(api(f"actions/artifacts?name={name}&per_page=100").get("artifacts", []), key=lambda a: a.get("created_at", ""), reverse=True):
        number = (a.get("workflow_run") or {}).get("id")
        if a.get("name") != name or not number:
            continue
        reason = "đã hết hạn" if a.get("expired") else refused(a, api(f"actions/runs/{number}"), repo, this)
        if not reason:
            return str(number), why
        why.append(f"lượt {number}: {reason}")
    return "", why


def plan(allowed, repo, this="", api=ask):
    """{khóa: giá trị} cho GITHUB_OUTPUT, và {nền: [lý do]} cho những nền còn thiếu."""
    patched, tree = bool(allowed["patches"]), allowed["tree"]
    wasm = any(p["wasm"] for p in allowed["patches"])
    out, missing = {"patched": patched, "tree": tree, "commit": allowed["core_commit"], "wasm": wasm}, {}
    for key, platform in PLATFORMS.items():
        out[f"run_{key}"] = ""
        if not patched or (key == "wasm" and not wasm):
            continue
        out[f"run_{key}"], why = find(f"core-{platform}-{tree}", repo, this, api)
        if not out[f"run_{key}"]:
            missing[key] = why
    return out, missing


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--this", default="")
    ap.add_argument("--need", action="store_true")
    a = ap.parse_args(argv)
    try:
        out, missing = plan(patch_core.load(), os.environ["GITHUB_REPOSITORY"], a.this)
    except (Unreachable, patch_core.Refused) as e:
        print(f"::error::{e}", file=sys.stderr)
        return 1
    for k, v in out.items():
        print(f"{k}={str(v).lower() if isinstance(v, bool) else v}")
    for key, why in missing.items():
        print(f"::{'error' if a.need else 'notice'}::chưa có gói lõi {PLATFORMS[key]} cho cây {out['tree']}" + (f" ({'; '.join(why)})" if why else ""), file=sys.stderr)
    return 1 if a.need and missing else 0


if __name__ == "__main__":
    sys.exit(main())
