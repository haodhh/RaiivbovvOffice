# SPDX-License-Identifier: AGPL-3.0-only
"""Con số 0 chỉ có nghĩa khi nhật ký thật sự ghi được yêu cầu."""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "m0"))
import read_netlog as N  # noqa: E402

TYPES = ["URL_REQUEST_START_JOB", "URL_REQUEST_REDIRECTED", "HOST_RESOLVER_MANAGER_REQUEST", "UDP_CONNECT", "UDP_BYTES_SENT", "TCP_CONNECT_ATTEMPT", "SOCKET_BYTES_SENT", "OTHER"]
CONTROL = "127.0.0.1:5000/doi-chung"


def log(*events, tail=""):
    rows = [json.dumps({"params": p, "source": {"id": i, "type": 1}, "time": str(1000 + n), "type": TYPES.index(t)}, separators=(",", ":")) for n, (t, i, p) in enumerate(events)]
    return '{"constants":{"logEventTypes":' + json.dumps({t: i for i, t in enumerate(TYPES)}) + '},\n"events": [\n' + ",\n".join(rows) + tail


def get(url, i=1):
    return "URL_REQUEST_START_JOB", i, {"url": url, "method": "GET", "traffic_annotation": 7}


class Netlog(unittest.TestCase):
    def check(self, *events, control=CONTROL, **kw):
        found = N.analyze(log(*events, **kw))
        return N.verdict(found, control), found

    def test_empty_log_proves_nothing(self):
        self.assertEqual(self.check()[0][0], "BLOCKED")
        self.assertEqual(self.check(("OTHER", 1, {}))[0][0], "BLOCKED")
        with self.assertRaises(ValueError):
            N.analyze("{}")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(N.main(["khong-co.json"]), 3)

    def test_quiet_app_with_a_seen_control(self):
        (status, _), found = self.check(get(f"http://{CONTROL}"), get("https://127.0.0.1:9/?x"), get("file:///C:/a.html"), get("ascdesktop://x"),
                                        ("HOST_RESOLVER_MANAGER_REQUEST", 2, {"host": "wpad:80"}), ("UDP_CONNECT", 3, {"address": "[2001:4860:4860::8888]:443"}))
        self.assertEqual(status, "PASS")
        self.assertEqual((len(found["local"]), found["wpad"], found["opened"]), (2, 1, ["udp [2001:4860:4860::8888]:443"]))

    def test_every_way_out_is_caught(self):
        seen = get(f"http://{CONTROL}")
        for extra, word in ((get("https://update.example/check"), "update.example"), (("HOST_RESOLVER_MANAGER_REQUEST", 2, {"host": "https://stats.example"}), "stats.example")):
            status, why = self.check(seen, extra)[0]
            self.assertEqual(status, "FAIL")
            self.assertIn(word, why)
        status, why = self.check(seen, ("UDP_CONNECT", 3, {"address": "8.8.8.8:53"}), ("UDP_BYTES_SENT", 3, {"byte_count": 40}))[0]
        self.assertEqual(status, "FAIL")
        self.assertIn("40 byte tới 8.8.8.8:53", why)
        self.assertEqual(self.check(seen, ("TCP_CONNECT_ATTEMPT", 4, {"address": "127.0.0.1:9"}), ("SOCKET_BYTES_SENT", 4, {"byte_count": 10}))[0][0], "PASS")

    def test_names_that_only_look_local(self):
        for url in ("http://localhost.example/", "http://127.0.0.1.example/", "http://wpad.example/x"):
            self.assertEqual(self.check(get(f"http://{CONTROL}"), get(url))[0][0], "FAIL", url)

    def test_half_written_log_is_read(self):
        (status, _), found = self.check(get(f"http://{CONTROL}"), tail=',\n{"params":{"url":"https://a.exam')
        self.assertEqual((status, found["events"]), ("PASS", 1))


if __name__ == "__main__":
    unittest.main()
