# SPDX-License-Identifier: AGPL-3.0-only
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "m0"))
import net_check as N  # noqa: E402


def row(t, kind, to, port=443, size=0):
    return {"t": t, "process": "editors_helper.exe", "kind": kind, "to": to, "port": port, "bytes": size}


class Phases(unittest.TestCase):
    def test_quiet_only_without_any_way_out(self):
        spec = {"name": "nghỉ", "from": 10, "to": 20, "allow": ["127.0.0.1:5000", "doi-chung.invalid"]}
        calm = [row(12, "tcp-noi", "127.0.0.1", 5000), row(12, "dns", "doi-chung.invalid"), row(13, "tcp-gui", "::1", 9, 40), row(14, "dns", "wpad"), row(14, "dns", "wpad.lan"), row(5, "tcp-gui", "8.8.8.8", 53, 9)]
        p = N.phase(calm, spec)
        self.assertEqual((p["quiet"], p["wpad"], p["local"], len(p["controls"])), (True, 2, 1, 2))
        for bad in (row(15, "tcp-gui", "20.1.2.3", size=10), row(15, "tcp-noi", "2606:4700::1111"), row(15, "udp-gui", "239.255.255.250", 1900, 5), row(15, "dns", "wpad-stats.example"), row(15, "dns", "updates.example")):
            self.assertFalse(N.phase(calm + [bad], spec)["quiet"], bad)


if __name__ == "__main__":
    unittest.main()
