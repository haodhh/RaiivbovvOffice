#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Đọc nhật ký mạng của Chromium và tách từng loại lưu lượng.

    python tests/m0/read_netlog.py <netlog.json> [--control <phần địa chỉ>] [--json]

Đọc được cả tệp đang ghi dở. Bốn loại được đếm riêng:
    yêu cầu web tới máy khác; tên máy đã hỏi; dữ liệu gửi qua TCP hoặc UDP tới máy khác; và những gì ở lại trên máy này.
Mở một cổng UDP mà không gửi byte nào (Chromium thử xem máy có IPv6 không) thì chỉ được nêu, không tính là gửi.
wpad là tên Windows dùng để tự dò proxy trong mạng nội bộ, nêu riêng.

--control: một yêu cầu đối chứng mà lượt thử cố ý gửi tới máy chủ thử trên máy này. Không thấy nó trong nhật ký thì
phép đo không có giá trị, và không được kết luận là 0.
Mã thoát: 0 không có gì ra ngoài, 1 có, 3 nhật ký không dùng được.
"""
import collections
import ipaddress
import json
import re
import sys

OWN = re.compile(r"(file|data|blob|devtools|chrome|chrome-extension|ascdesktop|about):", re.I)


def is_local(host):
    host = host.strip("[]").lower()
    if host in ("localhost", "") or host.endswith(".localhost"):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def host_of(url):
    m = re.match(r"(?:\w+://)?(\[[^\]]+\]|[^/:?#]+)", url)
    return m[1] if m else url


def analyze(text):
    """Trả về bảng đếm của một nhật ký. Ném ValueError khi không phải nhật ký của Chromium."""
    m = re.search(r'"logEventTypes":\s*(\{.*?\})', text)
    if not m:
        raise ValueError("không có bảng loại sự kiện")
    names = {v: k for k, v in json.loads(m[1]).items()}
    out, local, hosts = collections.Counter(), collections.Counter(), collections.Counter()
    tags, first, sockets, events = collections.defaultdict(set), {}, {}, 0
    for line in text.split("\n"):
        line = line.strip().rstrip(",")
        if not line.startswith('{"'):
            continue
        try:
            e = json.loads(line)
        except ValueError:
            continue                                                  # dòng cuối đang ghi dở
        if "type" not in e or "source" not in e:
            continue
        events += 1
        p, kind = e.get("params") or {}, names.get(e["type"], "")
        url = p.get("url") or ""
        if kind in ("URL_REQUEST_START_JOB", "URL_REQUEST_REDIRECTED") and p.get("method") and not OWN.match(url):
            where = local if is_local(host_of(url)) else out
            where[f"{p['method']} {url[:170]}"] += 1
            first.setdefault(url[:170], int(e.get("time", 0)))
            if p.get("traffic_annotation"):
                tags[url[:170]].add(p["traffic_annotation"])
        host = p.get("host") or p.get("hostname")
        if host and kind.startswith("HOST_RESOLVER"):
            hosts[str(host)] += 1
        address = p.get("address")
        if kind in ("UDP_CONNECT", "TCP_CONNECT_ATTEMPT") and isinstance(address, str):
            sockets.setdefault(e["source"]["id"], {"kind": "udp" if kind == "UDP_CONNECT" else "tcp", "sent": 0})["address"] = address
        if kind in ("UDP_BYTES_SENT", "SOCKET_BYTES_SENT", "SSL_SOCKET_BYTES_SENT"):
            s = sockets.setdefault(e["source"]["id"], {"kind": "udp" if kind.startswith("UDP") else "tcp", "sent": 0, "address": "?"})
            s["sent"] += int(p.get("byte_count") or 0)
            if isinstance(address, str):
                s["address"] = address
    far = [s for s in sockets.values() if not is_local(host_of(s.get("address", "?")))]
    start = min(first.values(), default=0)

    def rows(counter):
        return [{"request": u, "count": n, "after": round((first[u.split(" ", 1)[1]] - start) / 1000, 1), "tags": sorted(tags[u.split(" ", 1)[1]])} for u, n in counter.most_common()]
    asked = {h: n for h, n in hosts.items()}
    return {
        "events": events,
        "outside": rows(out),
        "local": rows(local),
        "wpad": sum(n for h, n in asked.items() if host_of(h).lower() == "wpad" or host_of(h).lower().startswith("wpad.")),
        "names": {h: n for h, n in asked.items() if not is_local(host_of(h)) and not re.match(r"(\w+://)?wpad[.:]|^wpad$", h, re.I)},
        "sent": [{"to": s["address"], "kind": s["kind"], "bytes": s["sent"]} for s in far if s["sent"]],
        "opened": sorted({f"{s['kind']} {s['address']}" for s in far if not s["sent"]}),
    }


def verdict(found, control=""):
    """(trạng thái, lý do) theo quy ước của report.py."""
    if not found["events"]:
        return "BLOCKED", "nhật ký mạng không có sự kiện nào"
    if control and not any(control in r["request"] for r in found["local"]):
        return "BLOCKED", "nhật ký không ghi được yêu cầu đối chứng, nên không kết luận được"
    n = sum(r["count"] for r in found["outside"])
    if n or found["names"] or found["sent"]:
        what = [f"{n} yêu cầu ra ngoài, đầu tiên {found['outside'][0]['request']}" if n else "", f"hỏi tên máy {', '.join(list(found['names'])[:3])}" if found["names"] else "",
                f"gửi {found['sent'][0]['bytes']} byte tới {found['sent'][0]['to']}" if found["sent"] else ""]
        return "FAIL", "; ".join(w for w in what if w)
    return "PASS", None


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    argv, control = list(argv), ""
    as_json = "--json" in argv
    if as_json:
        argv.remove("--json")
    if "--control" in argv:
        i = argv.index("--control")
        control = argv[i + 1] if i + 1 < len(argv) else ""
        del argv[i:i + 2]
    if len(argv) != 1:
        print(__doc__)
        return 2
    try:
        found = analyze(open(argv[0], encoding="utf-8", errors="replace").read())
        status, why = verdict(found, control)
    except (OSError, ValueError) as e:
        found, status, why = {}, "BLOCKED", f"không đọc được nhật ký mạng: {e}"
    if as_json:
        print(json.dumps({"status": status, "reason": why, **found}, ensure_ascii=False))
    else:
        print({"PASS": "không có gì ra ngoài", "FAIL": "CÓ LƯU LƯỢNG RA NGOÀI", "BLOCKED": "KHÔNG KẾT LUẬN ĐƯỢC"}[status] + (f": {why}" if why else ""))
        for part, name in (("outside", "yêu cầu ra ngoài"), ("local", "yêu cầu trong máy này")):
            for r in found.get(part, []):
                print(f"  {name}: {r['count']}x +{r['after']}s {r['request']} {r['tags'] or ''}")
        if found:
            print(f"  tên máy đã hỏi: {found['names'] or 'không'}; dò proxy wpad: {found['wpad']} lần")
            print(f"  gửi dữ liệu tới máy khác: {found['sent'] or 'không'}; chỉ mở cổng, không gửi: {found['opened'] or 'không'}")
    return {"PASS": 0, "FAIL": 1, "BLOCKED": 3}[status]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
