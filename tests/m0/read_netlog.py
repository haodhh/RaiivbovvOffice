#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Liệt kê mọi địa chỉ mạng trong nhật ký của Chromium: python tests/m0/read_netlog.py <netlog.json>

Đọc được cả tệp đang ghi dở. Bỏ qua file:, data:, blob: và địa chỉ ngay trên máy này.
"""
import collections
import json
import re
import sys


def main(path):
    sys.stdout.reconfigure(encoding="utf-8")
    text = open(path, encoding="utf-8", errors="replace").read()
    names = {v: k for k, v in json.loads(re.search(r'"logEventTypes":(\{.*?\})', text)[1]).items()}
    urls, hosts, tags = collections.Counter(), collections.Counter(), collections.defaultdict(set)
    first = {}
    for line in text.split("\n"):
        line = line.strip().rstrip(",")
        if not line.startswith('{"'):
            continue
        try:
            e = json.loads(line)
        except ValueError:
            continue
        p = e.get("params") or {}
        kind = names.get(e.get("type"), "")
        url = p.get("url") or ""
        if url and not re.match(r"(file|data|blob|devtools|chrome|ascdesktop|about)|https?://(127\.0\.0\.1|localhost|\[::1\])", url):
            if kind in ("URL_REQUEST_START_JOB", "URL_REQUEST_REDIRECTED") and p.get("method"):
                urls[f"{p['method']} {url[:170]}"] += 1
                first.setdefault(url[:170], int(e.get("time", 0)))
                if p.get("traffic_annotation"):
                    tags[url[:170]].add(p["traffic_annotation"])
        host = p.get("host") or p.get("hostname")
        if host and kind.startswith("HOST_RESOLVER"):
            hosts[str(host)] += 1
    start = min(first.values(), default=0)
    print(f"{sum(urls.values())} yêu cầu ra ngoài, {len(hosts)} tên máy được hỏi")
    for u, n in urls.most_common():
        key = u.split(" ", 1)[1]
        print(f"  {n}x +{(first[key] - start) / 1000:.1f}s {u} {sorted(tags[key]) or ''}")
    for h, n in hosts.most_common(40):
        print(f"  tên máy: {h} ({n})")


if __name__ == "__main__":
    main(sys.argv[1])
