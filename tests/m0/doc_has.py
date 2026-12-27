#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Tệp có đọc được trọn vẹn và còn đủ các dấu đã gõ không.

    python tests/m0/doc_has.py <tệp> <dấu> ...

In một dòng JSON {readable, missing, reason}. DOCX, XLSX, PPTX được kiểm từng phần trong gói; PDF đọc bằng hai thư viện.
"""
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import typing_kit  # noqa: E402


def check(path, marks):
    path = Path(path)
    try:
        if path.suffix.lower() == ".pdf":
            from pypdf import PdfReader
            text = "\n".join(t for _, t in typing_kit.places(path)) + "\n".join(p.extract_text() for p in PdfReader(str(path)).pages)
        else:
            with zipfile.ZipFile(path) as z:
                broken = z.testzip()
            if broken:
                return {"readable": False, "missing": list(marks), "reason": f"hỏng phần {broken}"}
            text = "\n".join(t for _, t in typing_kit.places(path))
    except Exception as e:
        return {"readable": False, "missing": list(marks), "reason": f"{type(e).__name__}: {e}"}
    return {"readable": True, "missing": [m for m in marks if m not in text], "reason": None}


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    print(json.dumps(check(sys.argv[1], sys.argv[2:]), ensure_ascii=False))
