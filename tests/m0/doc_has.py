#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Tệp có đọc được trọn vẹn, còn đủ chữ đã gõ, và còn nguyên mọi thứ khác không.

    python tests/m0/doc_has.py <tệp> <dấu> ...           chỉ xem đọc được không và còn đủ dấu không
    python tests/m0/doc_has.py --whole <yêu cầu.json>    so cả tài liệu với bản trước: {"file", "base", "typed": [từng chuỗi đã gõ], "first": bản trước là tệp mẫu}

In một dòng JSON {readable, missing, changed, reason}. Tệp còn mở được và còn chữ vừa gõ vẫn có thể đã mất một bảng, một công thức
hay một ảnh, nên kiểu thứ hai bỏ đúng những chuỗi đã gõ ra rồi so phần còn lại với bản trước: từng đoạn, từng ô, từng phần trong gói
DOCX, XLSX, PPTX, từng byte của ảnh. PDF được so theo dòng chữ, cỡ trang, số đối tượng và ảnh của từng trang.
Phép so từng phần cần bản trước do chính ứng dụng ghi ra, vì lần lưu đầu nó viết lại tệp theo cách của nó. Riêng lần đầu đó (first)
thì so với tệp mẫu bằng bộ đọc nội dung: từng đoạn, bảng, ô, công thức, đầu trang, trang chiếu, ảnh.
"""
import difflib
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import typing_kit  # noqa: E402

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
# Ghi giờ lưu, đếm chữ, chỗ đang xem, ô đang chọn: đổi theo từng lần lưu, không phải nội dung
VOLATILE_PARTS = ("ppt/viewProps.xml", "xl/calcChain.xml", "docProps/thumbnail.jpeg")
VOLATILE_TAGS = {"modified", "revision", "lastModifiedBy", "TotalTime", "Pages", "Words", "Characters", "CharactersWithSpaces", "Lines", "Paragraphs", "selection", "dimension"}
VOLATILE_KEYS = {"paraId", "textId", "rsidR", "rsidRPr", "rsidP", "rsidRDefault", "rsidTr", "topLeftCell", "activeTab", "count", "uniqueCount", "spans"}


def name(tag):
    return tag.rsplit("}", 1)[-1]


def plain(e, ids):
    """Một phần tử thành chuỗi so được: thứ tự thuộc tính cố định, bỏ những thứ đổi theo từng lần lưu, mã ngẫu nhiên thay bằng số thứ tự."""
    tag = name(e.tag)
    if tag in VOLATILE_TAGS or (tag == "highlight" and set(e.attrib.values()) == {"none"}):
        return ""
    keys = []
    for k, v in sorted(e.attrib.items()):
        if name(k) in VOLATILE_KEYS:
            continue
        if (tag == "cNvPr" and k == "id") or name(k) in ("spid", "creationId") or (tag == "fld" and k == "id") or re.fullmatch(r"\{[0-9A-F-]{36}\}", v):
            v = f"#{ids.setdefault(v, len(ids) + 1)}"
        keys.append(f"{name(k)}={v}")
    inner = "".join(plain(c, ids) for c in e)
    text = e.text or ""
    if not text.strip() and tag not in ("t", "delText"):
        text = ""
    # Thẻ rỗng không mang gì, như <w:pBdr></w:pBdr>
    if not keys and not inner and not text and tag in ("rPr", "pPr", "pBdr", "ind", "r", "endParaRPr", "footnotePr", "endnotePr"):
        return ""
    return f"<{tag}{' ' if keys else ''}{' '.join(keys)}>{text}{inner}</>"


def joined_runs(p, ids):
    """Đoạn văn: các mẩu chữ liền nhau có cùng kiểu là một. Ứng dụng tự cắt đoạn dài thành nhiều mẩu, mỗi lần lưu mỗi khác."""
    out, last = [], None
    for c in p:
        if name(c.tag) != "r":
            x = plain(c, ids)
            if x:
                out.append(x)
                last = None
            continue
        props = next((plain(x, ids) for x in c if name(x.tag) == "rPr"), "")
        for x in c:
            if name(x.tag) == "rPr":
                continue
            if name(x.tag) == "t" and last is not None and last[0] == props:
                last[1] += x.text or ""
                out[-1] = f"[{props}]{last[1]}"
            elif name(x.tag) == "t":
                last = [props, x.text or ""]
                out.append(f"[{props}]{last[1]}")
            else:
                out.append(f"[{props}]{plain(x, ids)}")
                last = None
    return "".join(out)


class Typed:
    """Những chuỗi đã gõ, gặp trọn vẹn cái nào thì đánh dấu cái đó."""

    def __init__(self, texts):
        self.left, self.all = list(texts), set(texts)

    def take(self, text):
        if text in self.all:
            if text in self.left:
                self.left.remove(text)
            return True
        return False


def blocks(root, typed, ids):
    """DOCX: mỗi đoạn và mỗi dòng bảng một chuỗi, theo thứ tự trong thân văn bản."""
    out = []

    def walk(parent, where):
        for e in parent:
            tag = name(e.tag)
            if tag == "p":
                text = "".join(t.text or "" for t in e.iter(W + "t"))
                if typed.take(text):
                    continue
                props = next((plain(c, ids) for c in e if name(c.tag) == "pPr"), "")
                # Kiểu chữ của dấu xuống đoạn đổi khi con trỏ đi qua, không ai thấy
                props = re.sub(r"<rPr>.*?</>(?=</>$)", "", props)
                inner = ET.Element("p")
                inner.extend(c for c in e if name(c.tag) != "pPr")
                out.append(f"{where}{props}{joined_runs(inner, ids)}")
            elif tag == "tbl":
                for part in e:
                    if name(part.tag) != "tr":
                        out.append(f"{where}bảng {plain(part, ids)}")
                for i, row in enumerate(e.findall(W + "tr"), 1):
                    for j, cell in enumerate(row.findall(W + "tc"), 1):
                        out.append(f"{where}ô {i}.{j} {''.join(plain(c, ids) for c in cell if name(c.tag) == 'tcPr')}")
                        walk(cell, f"{where}ô {i}.{j}: ")
            else:
                x = plain(e, ids)
                if x:
                    out.append(where + x)
    walk(root, "")
    return out


def slide(root, typed, ids):
    for body in root.iter():
        for p in [c for c in body if c.tag == A + "p"]:
            if typed.take("".join(t.text or "" for t in p.iter(A + "t"))):
                body.remove(p)
    # Cắt ở từng khung và từng đoạn, để lời báo chỉ đúng chỗ khác
    return re.split(r"(?=<(?:sp|p|pic|graphicFrame|grpSp|cxnSp)[ >])", plain(root, ids))


def cells(root, strings, typed, ids):
    """XLSX: mỗi ô một chuỗi, chữ dùng chung được thay bằng chính nó. Dòng chỉ có ô vừa gõ thì bỏ cả dòng."""
    out, data = [], root.find(S + "sheetData")
    for row in data:
        kept = []
        for c in row:
            v, kind = c.find(S + "v"), c.get("t")
            value = v.text if v is not None else "".join(t.text or "" for t in c.iter(S + "t"))
            if kind == "s" and value is not None:
                value, kind = strings[int(value)], "chữ"
            if kind in ("chữ", "inlineStr", "str") and typed.take(value):
                continue
            f = c.find(S + "f")
            kept.append(f"{c.get('r')} kiểu={c.get('s', '0')} loại={kind or 'số'} giá trị={value!r} công thức={plain(f, ids) if f is not None else ''}")
        if kept or not len(row):
            out.append(f"dòng {row.get('r')} " + " ".join(f"{k}={v}" for k, v in sorted(row.attrib.items()) if name(k) not in VOLATILE_KEYS and k != "r"))
        out += kept
    data.clear()
    return out + [plain(e, ids) for e in root]


def digest(path, texts):
    """{phần: [từng mảnh]} của một gói OOXML, đã bỏ những chuỗi vừa gõ. Kèm những chuỗi không thấy trọn vẹn."""
    typed, out = Typed(texts), {}
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if not n.endswith("/") and n not in VOLATILE_PARTS]
        strings = [("".join(t.text or "" for t in si.iter(S + "t"))) for si in ET.fromstring(z.read("xl/sharedStrings.xml"))] if "xl/sharedStrings.xml" in names else []
        for n in sorted(names):
            if n == "xl/sharedStrings.xml":
                continue
            data = z.read(n)
            if not n.endswith((".xml", ".rels", ".vml")):
                out[n] = [f"{len(data)} byte, sha256 {hashlib.sha256(data).hexdigest()}"]
                continue
            root, ids = ET.fromstring(data), {}                      # mã của khung chữ chỉ có nghĩa trong một trang
            if n == "word/document.xml":
                out[n] = blocks(root.find(W + "body"), typed, ids)
            elif n.startswith("xl/worksheets/sheet"):
                out[n] = cells(root, strings, typed, ids)
            elif n.startswith("ppt/slides/slide"):
                out[n] = slide(root, typed, ids)
            elif n.endswith(".rels") or n == "[Content_Types].xml":
                out[n] = sorted(plain(c, ids) for c in root)
            else:
                out[n] = [x for x in (plain(c, ids) for c in root) if x]
    return out, typed.left


def pictures(resources, seen=()):
    """Mã băm của từng ảnh mà một trang dùng, kể cả ảnh nằm trong mẫu vẽ. Lấy dữ liệu như nằm trong tệp, không giải nén."""
    out = []
    for o in ((resources or {}).get("/XObject") or {}).values():
        ref, o = getattr(o, "idnum", None), o.get_object()
        if o.get("/Subtype") == "/Image":
            out.append(hashlib.sha256(o._data).hexdigest())
        elif o.get("/Subtype") == "/Form" and ref not in seen and "/Resources" in o:
            out += pictures(o["/Resources"].get_object(), (*seen, ref))
    return out


def pdf(path, texts):
    import pypdf
    import pypdfium2
    doc, pages, squeeze = pypdfium2.PdfDocument(str(path)), [], lambda t: re.sub(r"\s+", "", t)
    try:
        for page in doc:
            kinds = {}
            for o in page.get_objects():
                kinds[o.type] = kinds.get(o.type, 0) + 1
            pages.append({"lines": [x for x in map(str.strip, page.get_textpage().get_text_bounded().splitlines()) if x], "size": [round(v, 1) for v in page.get_size()], "objects": kinds})
    finally:
        doc.close()
    reader = pypdf.PdfReader(str(path))
    for page, r in zip(pages, reader.pages):
        page["images"] = sorted(pictures(r.get("/Resources").get_object() if r.get("/Resources") else {}))
        page["notes"] = sorted(str(a.get_object().get("/Subtype")) for a in r.get("/Annots") or [])
    whole = squeeze("".join(x for p in pages for x in p["lines"]))
    return pages, [t for t in texts if squeeze(t) not in whole]


def pdf_changes(before, after, texts):
    out, typed = [], re.sub(r"\s+", "", "".join(texts))
    if len(before) != len(after):
        return [f"{len(before)} trang thành {len(after)} trang"]
    for i, (a, b) in enumerate(zip(before, after), 1):
        if a["size"] != b["size"]:
            out.append(f"trang {i}: cỡ {a['size']} thành {b['size']}")
        if a["images"] != b["images"]:
            out.append(f"trang {i}: {len(a['images'])} ảnh thành {len(b['images'])} ảnh, hoặc ảnh đã khác")
        if a["notes"] != b["notes"]:
            out.append(f"trang {i}: ghi chú và ô điền {a['notes']} thành {b['notes']}")
        # Chữ thêm vào có thể thành nhiều đối tượng, còn hình, nét vẽ và ảnh thì không được bớt đi hay thêm ra
        for kind in sorted(set(a["objects"]) | set(b["objects"])):
            x, y = a["objects"].get(kind, 0), b["objects"].get(kind, 0)
            if y < x or (kind != 1 and y != x):
                out.append(f"trang {i}: đối tượng loại {kind} từ {x} thành {y}")
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a["lines"], b["lines"], autojunk=False).get_opcodes():
            lost = [x for x in a["lines"][i1:i2] if op in ("delete", "replace") and re.sub(r"\s+", "", x) not in typed]
            more = [x for x in b["lines"][j1:j2] if op in ("insert", "replace") and re.sub(r"\s+", "", x) not in typed]
            if lost or more:
                out.append(f"trang {i}: “{' '.join(lost)[:120]}” thành “{' '.join(more)[:120]}”")
    return out


def changes(before, after):
    out = [f"mất phần {n}" for n in before if n not in after] + [f"có thêm phần {n}" for n in after if n not in before]
    for n in before:
        if n in after and before[n] != after[n]:
            for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, before[n], after[n], autojunk=False).get_opcodes():
                if op != "equal":
                    out.append(f"{n}: “{' '.join(before[n][i1:i2])[:220]}” thành “{' '.join(after[n][j1:j2])[:220]}”")
    return out


def from_sample(path, sample, typed):
    import content
    left, a, b = Typed(typed), content.read(sample), content.read(path)
    if b["kind"] == "text":
        b["blocks"] = [x for x in b["blocks"] if not (x[0] == "p" and left.take(x[1]))]
    elif b["kind"] == "sheet":
        for s in b["sheets"]:
            s["cells"] = {r: c for r, c in s["cells"].items() if not (c["value"] and c["value"][0] == "text" and left.take(c["value"][1]))}
    else:
        b["slides"] = [[t for t in s if not left.take(t)] for s in b["slides"]]
    return [f"{where}: {content.show(x)[:200]} thành {content.show(y)[:200]}" for where, x, y in content.differences(a, b)] + content.package_faults(path), left.left


def whole(path, base, typed, first=False):
    """So với bản trước. Chuỗi nào đã có ở bản trước thì cũng được bỏ ra ở đó."""
    path, base = Path(path), Path(base)
    try:
        if path.suffix.lower() == ".pdf":
            old, _ = pdf(base, [])
            new, missing = pdf(path, typed)
            found = pdf_changes(old, new, typed)
        else:
            with zipfile.ZipFile(path) as z:
                if broken := z.testzip():
                    return {"readable": False, "missing": list(typed), "changed": [], "reason": f"hỏng phần {broken}"}
            if first:
                found, missing = from_sample(path, base, typed)
            else:
                old, _ = digest(base, typed)
                new, missing = digest(path, typed)
                found = changes(old, new)
    except Exception as e:
        return {"readable": False, "missing": list(typed), "changed": [], "reason": f"{type(e).__name__}: {e}"}
    return {"readable": True, "missing": [m[:40] for m in missing], "changed": found[:12], "reason": None}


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
    if len(sys.argv) < 2 or (sys.argv[1] == "--whole" and len(sys.argv) != 3):
        print(__doc__)
        sys.exit(2)
    if sys.argv[1] == "--whole":
        ask = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
        print(json.dumps(whole(ask["file"], ask["base"], ask["typed"], ask.get("first", False)), ensure_ascii=False))
    else:
        print(json.dumps(check(sys.argv[1], sys.argv[2:]), ensure_ascii=False))
