#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Chấm báo cáo của net_trace.ps1 theo từng giai đoạn của lượt thử.

    python tests/m0/net_check.py <báo cáo.json> <giai đoạn.json>

Giai đoạn: [{"name", "from", "to", "allow": [...]}], thời gian tính bằng mili giây. allow là những địa chỉ hoặc tên máy do chính lượt
thử gọi làm đối chứng. In JSON {controls, phases}. Báo cáo không thấy đối chứng thì không giai đoạn nào được kết luận là yên.
"""
import ipaddress
import json
import re
import sys
from pathlib import Path


def local(address):
    try:
        return ipaddress.ip_address(address.split("%")[0]).is_loopback
    except ValueError:
        return address.lower() in ("localhost", "")


def proxy_search(name):
    """wpad là tên Windows hỏi để tự dò proxy trong mạng nội bộ, theo thiết lập của máy."""
    return re.match(r"(?i)^wpad(\.|$)", name) is not None


def phase(rows, spec):
    allow = set(spec.get("allow") or [])
    inside = [r for r in rows if spec["from"] <= r["t"] <= spec["to"]]
    out = {"name": spec["name"], "seconds": round((spec["to"] - spec["from"]) / 1000), "controls": sorted({f"{r['kind']} {r['to']}" for r in inside if r["to"] in allow or f"{r['to']}:{r['port']}" in allow}),
           "sent": {}, "connected": {}, "names": {}, "wpad": 0, "local": 0}
    for r in inside:
        if r["to"] in allow or f"{r['to']}:{r['port']}" in allow:
            continue
        if r["kind"] == "dns":
            if proxy_search(r["to"]):
                out["wpad"] += 1
            else:
                out["names"][r["to"]] = out["names"].get(r["to"], 0) + 1
        elif local(r["to"]):
            out["local"] += 1
        else:
            key, where = f"{r['process']} {r['kind'][:3]} {r['to']}:{r['port']}", "connected" if r["kind"] == "tcp-noi" else "sent"
            out[where][key] = out[where].get(key, 0) + (r["bytes"] if where == "sent" else 1)
    out["quiet"] = not (out["sent"] or out["connected"] or out["names"])
    return out


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(argv) != 2:
        print(__doc__)
        return 2
    report, specs = (json.loads(Path(p).read_text(encoding="utf-8-sig")) for p in argv)
    rows = report.get("rows") or []
    rows = [rows] if isinstance(rows, dict) else rows
    print(json.dumps({"events": report.get("events", 0), "processes": report.get("processes"), "phases": [phase(rows, s) for s in specs]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
