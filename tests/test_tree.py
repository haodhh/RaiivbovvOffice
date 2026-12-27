# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "m0"))
import tree as T  # noqa: E402


class Tree(unittest.TestCase):
    def test_same_changed_and_extra(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()) as said:
            d = Path(d)
            for side in "ab":
                (d / side / "sub").mkdir(parents=True)
                (d / side / "sub/x.dll").write_bytes(b"1")
            run = lambda: ([T.main(["list", str(d / s), str(d / f"{s}.json")]) for s in "ab"], T.main(["diff", str(d / "a.json"), str(d / "b.json")]))[1]  # noqa: E731
            self.assertEqual(run(), 0)
            (d / "b/unins000.exe").write_bytes(b"go")
            self.assertEqual(run(), 0, "bộ gỡ chỉ có ở bản cài là bình thường")
            (d / "b/la.dll").write_bytes(b"?")
            self.assertEqual(run(), 1)
            (d / "b/la.dll").unlink()
            (d / "b/sub/x.dll").write_bytes(b"2")
            self.assertEqual(run(), 1)
            self.assertIn("khác nội dung: sub/x.dll", said.getvalue())


if __name__ == "__main__":
    unittest.main()
