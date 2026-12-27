# SPDX-License-Identifier: AGPL-3.0-only
"""In các phần (section) của một tệp PPTX: [[tên, [thứ tự trang trong bài, từ 1]], ...]. python sections.py <tệp>"""
import json
import sys
import zipfile
from xml.etree import ElementTree

P, P14 = "{http://schemas.openxmlformats.org/presentationml/2006/main}", "{http://schemas.microsoft.com/office/powerpoint/2010/main}"


def sections(path):
    with zipfile.ZipFile(path) as z:
        root = ElementTree.fromstring(z.read("ppt/presentation.xml"))
    order = [s.get("id") for s in root.iter(P + "sldId")]
    return [[s.get("name"), [order.index(i.get("id")) + 1 if i.get("id") in order else 0 for i in s.iter(P14 + "sldId")]] for s in root.iter(P14 + "section")]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(sections(sys.argv[1]), ensure_ascii=False))
