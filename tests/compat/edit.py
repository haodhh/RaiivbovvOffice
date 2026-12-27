#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Làm đúng thao tác sửa ghi trong đáp án bằng cách chèn thẳng vào XML, không qua ứng dụng nào.

    python tests/compat/edit.py <tệp> <mã>.json <tệp mới> [--times 1|2]

Tệp này làm chuẩn khi so hình trang: mọi thứ khác giữ nguyên từng byte, nên chỗ nào tệp do ứng dụng lưu vẽ ra khác thì đó là do việc lưu. PDF không sửa
bằng cách này; trang gốc làm chuẩn và phần chữ thêm vào được che đi khi so.
"""
import argparse
import io
import json
import re
import sys
import zipfile
from pathlib import Path
from xml.parsers import expat
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent))
import features  # noqa: E402


class Broken(Exception):
    """Không tìm được chỗ cần sửa."""


class Node:
    __slots__ = ("name", "attrs", "start", "inner", "end", "stop", "kids", "text", "up")

    def __init__(self, name, attrs, start, up):
        self.name, self.attrs, self.start, self.up, self.kids, self.text = name, attrs, start, up, [], ""

    def walk(self, *names):
        for k in self.kids:
            if not names or k.name in names:
                yield k
            yield from k.walk(*names)

    def first(self, *names):
        return next(self.walk(*names), None)


def tree(raw):
    """Cây thẻ kèm vị trí byte: start là đầu thẻ mở, inner là sau thẻ mở, end là đầu thẻ đóng, stop là sau thẻ đóng."""
    p, top = expat.ParserCreate(), Node("", {}, 0, None)
    at = [top]

    def begin(name, attrs):
        n = Node(name, attrs, p.CurrentByteIndex, at[-1])
        n.inner = raw.index(b">", quoted(raw, n.start)) + 1
        at[-1].kids.append(n)
        at.append(n)

    def finish(name):
        n = at.pop()
        n.end = p.CurrentByteIndex
        n.stop = n.inner if raw[n.inner - 2:n.inner] == b"/>" else raw.index(b">", n.end) + 1
        if raw[n.inner - 2:n.inner] == b"/>":
            n.end = n.inner

    def text(data):
        at[-1].text += data
    p.StartElementHandler, p.EndElementHandler, p.CharacterDataHandler = begin, finish, text
    p.Parse(raw, True)
    return top


def quoted(raw, at):
    """Vị trí mà từ đó dấu > đầu tiên là dấu đóng thẻ, dù trong giá trị thuộc tính có dấu >."""
    quote = None
    while True:
        c = raw[at:at + 1]
        if quote:
            quote = None if c == quote else quote
        elif c in (b'"', b"'"):
            quote = c
        elif c == b">":
            return at
        at += 1


def put(raw, *changes):
    """Thay nhiều đoạn (đầu, cuối, chữ mới) cùng lúc."""
    for a, b, new in sorted(changes, key=lambda c: -c[0]):
        raw = raw[:a] + new.encode("utf-8") + raw[b:]
    return raw


def spoken(p, shown=("w:t",)):
    """Chữ của một đoạn như features.py đọc, bỏ chữ nằm trong hình và trong đoạn con."""
    out = []
    for k in p.kids:
        if k.name in ("w:drawing", "w:pict", "w:object", "mc:AlternateContent", "w:p", "w:del", "w:moveFrom"):
            continue
        out.append(k.text if k.name in shown else "\t" if k.name in ("w:tab", "w:ptab") and k.up.name == "w:r" else "\n" if k.name in ("w:br", "w:cr", "a:br") else "-" if k.name == "w:noBreakHyphen" else spoken(k, shown))
    return "".join(out)


def docx(parts, step):
    raw = parts["word/document.xml"]
    want = features.flat(step["after"])
    found = [p for p in tree(raw).walk("w:p") if features.flat(spoken(p)) == want]
    if not found:
        raise Broken(f"không thấy đoạn “{want[:60]}”")
    p = found[0]
    runs = [r for r in p.walk("w:r") if r.first("w:t") and not any(up.name in ("w:drawing", "w:pict", "mc:AlternateContent") for up in ups(r, p))]
    last = runs[-1] if runs else None
    look = next((k for k in last.kids if k.name == "w:rPr"), None) if last else None
    new = f'<w:r>{raw[look.start:look.stop].decode("utf-8") if look else ""}<w:t xml:space="preserve">{escape(step["type"])}</w:t></w:r>'
    # Ngay sau chữ cuối, nếu chữ đó nằm thẳng trong đoạn; còn trong liên kết hay ô điền thì con trỏ cuối đoạn đứng ngoài chúng
    at = last.stop if last and last.up is p else p.end
    if p.end == p.inner and raw[p.inner - 2:p.inner] == b"/>":
        raise Broken("đoạn trống")
    parts["word/document.xml"] = put(raw, (at, at, new))


def ups(node, stop):
    while node.up is not None and node.up is not stop:
        node = node.up
        yield node


def related(parts, owner, kind):
    folder, base = owner.rsplit("/", 1)
    rels = tree(parts[f"{folder}/_rels/{base}.rels"])
    out = {}
    for r in rels.walk("Relationship"):
        if r.attrs["Type"].endswith("/" + kind):
            t = r.attrs["Target"]
            out[r.attrs["Id"]] = t[1:] if t.startswith("/") else resolve(folder, t)
    return out


def resolve(folder, target):
    at = folder.split("/")
    for x in target.split("/"):
        at = at[:-1] if x == ".." else at if x == "." else [*at, x]
    return "/".join(at)


def pptx(parts, step):
    show = tree(parts["ppt/presentation.xml"])
    slides = related(parts, "ppt/presentation.xml", "slide")
    name = slides[[s.attrs["r:id"] for s in show.walk("p:sldId")][step["slide"] - 1]]
    raw = parts[name]
    for shape in tree(raw).walk("p:sp"):
        props = shape.first("p:cNvPr")
        if props is None or props.attrs.get("name") != step["shape"]:
            continue
        p = [k for k in shape.first("p:txBody").kids if k.name == "a:p"][-1]
        runs = [k for k in p.kids if k.name == "a:r"]
        if not runs:
            raise Broken(f"hình “{step['shape']}” chưa có chữ")
        look = next((k for k in runs[-1].kids if k.name == "a:rPr"), None)
        at = runs[-1].stop
        parts[name] = put(raw, (at, at, f'<a:r>{raw[look.start:look.stop].decode("utf-8") if look else ""}<a:t>{escape(step["type"])}</a:t></a:r>'))
        return
    raise Broken(f"không thấy hình “{step['shape']}”")


def split(ref):
    m = re.fullmatch(r"([A-Z]+)(\d+)", ref)
    n = 0
    for c in m[1]:
        n = n * 26 + ord(c) - 64
    return n, int(m[2])


def xlsx(parts, step):
    book = tree(parts["xl/workbook.xml"])
    files = related(parts, "xl/workbook.xml", "worksheet")
    where = {s.attrs["name"]: files[s.attrs["r:id"]] for s in book.walk("sheet") if s.attrs["r:id"] in files}
    values = {k if "!" in k else f"{step['sheet']}!{k}": v for k, v in step["expect"].items() if k != "sums"}
    values.setdefault(f"{step['sheet']}!{step['cell']}", features.typed(step["type"]))
    for sheet in {k.rsplit("!", 1)[0] for k in values}:
        name = where[sheet]
        raw, changes, fresh = parts[name], [], {}
        top = tree(raw)
        rows = {int(r.attrs["r"]): r for r in top.walk("row")}
        for key, value in values.items():
            owner, ref = key.rsplit("!", 1)
            if owner != sheet:
                continue
            row = rows.get(split(ref)[1])
            cell = next((c for c in row.kids if c.attrs.get("r") == ref), None) if row else None
            if value is None:
                if cell is not None and not any(k.name == "f" for k in cell.kids):
                    changes.append((cell.start, cell.stop, f'<c r="{ref}"{style(cell)}/>'))
                continue
            value = value["error"] if isinstance(value, dict) else value        # đáp án ghi giá trị lỗi thành {"error": "#N/A"}
            kind, shown = ("b", int(value)) if isinstance(value, bool) else ("", repr(value) if isinstance(value, float) and not value.is_integer() else int(value)) if isinstance(value, (int, float)) else ("e", value) if re.fullmatch(r"#[A-Z/0!?]+", value) else ("str", value)
            keep = "" if cell is None or key == f"{step['sheet']}!{step['cell']}" else "".join(raw[k.start:k.stop].decode("utf-8") for k in cell.kids if k.name == "f")
            new = f'<c r="{ref}"{style(cell)}{f" t={chr(34)}{kind}{chr(34)}" if kind else ""}{moved(cell) if keep else ""}>{keep}<v>{escape(str(shown))}</v></c>'
            if cell is not None:
                changes.append((cell.start, cell.stop, new))
            elif row is not None:
                after = [c for c in row.kids if split(c.attrs["r"])[0] < split(ref)[0]]
                at = after[-1].stop if after else row.inner
                if row.end == row.inner and raw[row.inner - 2:row.inner] == b"/>":
                    changes.append((row.inner - 2, row.inner, f">{new}</row>"))
                else:
                    changes.append((at, at, new))
            else:
                fresh.setdefault(split(ref)[1], []).append((split(ref)[0], new))
        for n, cells in fresh.items():
            above = [r for k, r in rows.items() if k < n]
            at = max(above, key=lambda r: int(r.attrs["r"])).stop if above else top.first("sheetData").inner
            changes.append((at, at, f'<row r="{n}">{"".join(c for _, c in sorted(cells))}</row>'))
        parts[name] = re.sub(r'<f [^>]*t="array"[^>]*>', lambda m: longer(m[0], sheet, values), put(raw, *changes).decode("utf-8")).encode("utf-8")
    show(parts, where, step["sheet"])
    charts(parts, where)


def longer(formula, sheet, values):
    """Mảng tràn thêm dòng thì vùng ghi trong công thức cũng dài thêm."""
    m = re.search(r' ref="([A-Z]+)(\d+):([A-Z]+)(\d+)"', formula)
    if not m:
        return formula
    last = int(m[4])
    while f"{sheet}!{m[1]}{last + 1}" in values:
        last += 1
    return formula.replace(m[0], f' ref="{m[1]}{m[2]}:{m[3]}{last}"')


def show(parts, where, sheet):
    """Trang tính vừa sửa thành trang đang mở, như khi người dùng gõ vào đó."""
    raw = parts["xl/workbook.xml"]
    top = tree(raw)
    number, view = [s.attrs["name"] for s in top.walk("sheet")].index(sheet), top.first("workbookView")
    if view is not None:
        tag = re.sub(r'\s(activeTab|firstSheet)="\d*"', "", raw[view.start:view.inner].decode("utf-8"))
        parts["xl/workbook.xml"] = put(raw, (view.start, view.inner, tag.replace("<workbookView", f'<workbookView activeTab="{number}"', 1)))
    for name, part in where.items():
        view = tree(parts[part]).first("sheetView")
        if view is not None:
            tag = re.sub(r'\stabSelected="\w*"', "", parts[part][view.start:view.inner].decode("utf-8"))
            parts[part] = put(parts[part], (view.start, view.inner, tag.replace("<sheetView", '<sheetView tabSelected="1"', 1) if name == sheet else tag))


def charts(parts, where):
    """Số vẽ sẵn trong biểu đồ phải theo ô, như khi Excel lưu."""
    seen = {}

    def value(sheet, ref):
        if sheet not in seen:
            seen[sheet] = {c.attrs["r"]: c for c in tree(parts[where[sheet]]).walk("c")}
        cell = seen[sheet].get(ref)
        return next((k.text for k in cell.kids if k.name == "v"), None) if cell is not None and cell.attrs.get("t", "n") == "n" else None
    for name in [n for n in parts if re.fullmatch(r"xl/charts/chart[^/]*\.xml", n)]:
        raw, changes = parts[name], []
        for r in tree(raw).walk("c:numRef"):
            sheet, area = r.first("c:f").text.replace("$", "").rsplit("!", 1)
            sheet = re.sub(r"^'(.*)'$", r"\1", sheet).replace("''", "'")
            m = re.fullmatch(r"([A-Z]+)(\d+):\1(\d+)", area)
            if sheet not in where or not m:
                continue
            for pt in r.walk("c:pt"):
                v, now = pt.first("c:v"), value(sheet, f"{m[1]}{int(m[2]) + int(pt.attrs['idx'])}")
                if now is not None and now != v.text:
                    changes.append((v.inner, v.end, now))
        parts[name] = put(raw, *changes)


def style(cell):
    return f' s="{cell.attrs["s"]}"' if cell is not None and "s" in cell.attrs else ""


def moved(cell):
    return "".join(f' {k}="{v}"' for k, v in cell.attrs.items() if k in ("cm", "vm"))


HANDS = {"docx": docx, "xlsx": xlsx, "pptx": pptx}


def apply(data, answer, times=1):
    """Nội dung tệp sau khi sửa times lần theo đáp án."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        order, parts = z.namelist(), {n: z.read(n) for n in z.namelist()}
    hand = HANDS["docx" if "word/document.xml" in parts else "xlsx" if "xl/workbook.xml" in parts else "pptx"]
    step = answer["edit"]
    for _ in range(times):
        if step:
            hand(parts, step)
            step = step.get("then")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:
        for n in order:
            z.writestr(zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0)), parts[n])
    return out.getvalue()


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("source", type=Path)
    ap.add_argument("answer", type=Path)
    ap.add_argument("target", type=Path)
    ap.add_argument("--times", type=int, default=1)
    a = ap.parse_args(argv)
    a.target.write_bytes(apply(a.source.read_bytes(), json.loads(a.answer.read_text(encoding="utf-8")), a.times))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
