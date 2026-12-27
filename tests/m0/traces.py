#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Tìm những chữ đã cho trong mọi thứ ứng dụng để lại trên đĩa, ở mọi dạng đọc lại được mà không cần mật khẩu.

    python tests/m0/traces.py <yêu cầu.json>        {"words": {"tên": "chữ"}, "places": [{"name", "folder", "since", "skip"}]}
    python tests/m0/traces.py --control <thư mục> <chữ>    viết chữ đó ra thư mục ở từng dạng, để thử xem công cụ này có thấy không

In một dòng JSON {looked, bytes, found: [{place, file, word, how}], unread: [...]}. Chỉ in tên của chữ và chỗ tìm thấy, không in nội dung.
since là mốc giờ tính bằng giây: ở thư mục dùng chung như TEMP chỉ xem tệp đổi sau mốc đó. skip là những thư mục không xem.

Dạng được tìm: UTF-8, UTF-16 và Windows-1258, dấu dựng sẵn hoặc tách rời; \\u trong JSON, &#...; trong HTML, %.. trong địa chỉ; base64; từng chữ
nằm cách đều nhau (trình soạn thảo ghi mỗi chữ một bản ghi). Gói ZIP, gzip, deflate (như trong PDF) và bảng LevelDB được mở ra rồi tìm tiếp.
Chữ để tìm phải là một chuỗi lạ, liền nhau, ít nhất sáu chữ cái: chữ thường gặp thì từ điển và giao diện của ứng dụng cũng có.
"""
import base64
import gzip
import io
import json
import re
import struct
import sys
import unicodedata
import urllib.parse
import zipfile
import zlib
from pathlib import Path

DEEP, MOST = 4, 256 << 20                                # số lớp gói lồng nhau, và số byte tối đa mở ra từ một tệp
ZLIB = re.compile(rb"\x78[\x01\x5e\x9c\xda]")
RUN = re.compile(rb"[A-Za-z0-9+/]{16,}={0,2}")


def forms(word):
    """Mọi dạng byte của một chữ -> tên dạng."""
    out = {}
    for text, mark in dict.fromkeys(((word, ""), (unicodedata.normalize("NFC", word), ""), (unicodedata.normalize("NFD", word), ", dấu tách rời"))):
        for code in ("utf-8", "utf-16-le", "utf-16-be", "cp1258"):
            try:
                raw = text.encode(code)
            except UnicodeEncodeError:
                continue
            out.setdefault(raw, code + mark)
            for skip in range(3):                       # base64 của một đoạn lớn hơn: chữ có thể bắt đầu ở cả ba vị trí
                body = base64.b64encode(b"\0" * skip + raw + b"\0\0")
                out.setdefault(body[-(-skip * 8 // 6):(skip + len(raw)) * 8 // 6], f"base64 của {code}{mark}")
        slashed = json.dumps(text)[1:-1]
        upper = re.sub(r"\\u[0-9a-f]{4}", lambda m: "\\u" + m[0][2:].upper(), slashed)
        for t, how in ((slashed, "\\u trong JSON"), (upper, "\\u trong JSON"),
                       ("".join(c if ord(c) < 128 else f"&#{ord(c)};" for c in text), "&#; trong HTML"),
                       ("".join(c if ord(c) < 128 else f"&#x{ord(c):x};" for c in text), "&#x; trong HTML"),
                       ("".join(c if ord(c) < 128 else f"&#x{ord(c):X};" for c in text), "&#x; trong HTML"),
                       (urllib.parse.quote(text), "%.. trong địa chỉ"), (urllib.parse.quote(text).lower(), "%.. trong địa chỉ"),
                       ("".join(c if ord(c) < 128 else f"\\u{ord(c)}?" for c in text), "\\u trong RTF")):
            out.setdefault(t.encode("ascii"), how + mark)
            out.setdefault(t.encode("utf-16-le"), how + mark + ", UTF-16")
    return {k: v for k, v in out.items() if len(k) >= 6}


def spread(word, widest):
    """Từng chữ cách nhau một khoảng không đổi, mỗi chữ 2 hoặc 4 byte."""
    rules = []
    for text in dict.fromkeys((unicodedata.normalize("NFC", word), unicodedata.normalize("NFD", word))):
        for size, pack in ((4, "<I"), (2, "<H")):
            for step in range(size + (size == 2), widest + 1):
                rules.append(re.compile((b".{%d}" % (step - size)).join(re.escape(struct.pack(pack, ord(c))) for c in text), re.S))
    return rules


def snappy(data):
    """Giải nén một khối Snappy. LevelDB nén từng khối bằng kiểu này."""
    size = shift = i = 0
    while True:
        b = data[i]; i += 1
        size |= (b & 127) << shift; shift += 7
        if b < 128:
            break
    if size > MOST:
        raise ValueError("khối quá lớn")
    out = bytearray()
    while i < len(data):
        tag = data[i]; i += 1
        kind, n = tag & 3, tag >> 2
        if kind == 0:
            if n >= 60:
                more = n - 59
                n = int.from_bytes(data[i:i + more], "little"); i += more
            out += data[i:i + n + 1]; i += n + 1
            continue
        if kind == 1:
            n, back = (n & 7) + 4, (tag >> 5) << 8 | data[i]; i += 1
        else:
            wide = 2 if kind == 2 else 4
            n, back = n + 1, int.from_bytes(data[i:i + wide], "little"); i += wide
        if not 0 < back <= len(out):
            raise ValueError("khối hỏng")
        for _ in range(n):
            out.append(out[-back])
    if len(out) != size:
        raise ValueError("khối thiếu")
    return bytes(out)


def level(data):
    """Các khối của một bảng LevelDB: đọc chân tệp, rồi khối mục lục, rồi từng khối dữ liệu."""
    def number(b, i):
        n = shift = 0
        while True:
            c = b[i]; i += 1
            n |= (c & 127) << shift; shift += 7
            if c < 128:
                return n, i

    def block(at, size):
        raw = data[at:at + size]
        return snappy(raw) if data[at + size] == 1 else raw
    foot = data[-48:]
    _, i = number(foot, 0); _, i = number(foot, i)        # chỗ của khối phụ, không cần
    at, i = number(foot, i); size, i = number(foot, i)
    index, i = block(at, size), 0
    end = len(index) - 4 - 4 * struct.unpack("<I", index[-4:])[0]
    while i < end:
        _, i = number(index, i); tail, i = number(index, i); n, i = number(index, i)
        i += tail
        a, j = number(index, i); s, j = number(index, j)
        i += n
        yield block(a, s)


def inside(data):
    """Những gì mở ra được từ một khối byte: (tên lớp, nội dung)."""
    at = data.find(b"PK\x03\x04")
    if at >= 0:
        try:
            with zipfile.ZipFile(io.BytesIO(data[at:] if at else data)) as z:
                for i in z.infolist():
                    try:
                        if not i.is_dir() and i.file_size <= MOST:
                            yield f"ZIP/{i.filename}", z.read(i)
                    except (RuntimeError, OSError, ValueError, zipfile.BadZipFile, zlib.error, NotImplementedError):
                        continue                         # phần có mật khẩu hoặc hỏng: không đọc được thì không lộ gì
        except (zipfile.BadZipFile, ValueError, OSError):
            pass
    at = data.find(b"\x1f\x8b\x08")
    while at >= 0:
        try:
            yield "gzip", zlib.decompressobj(31).decompress(data[at:], MOST)
        except zlib.error:
            pass
        at = data.find(b"\x1f\x8b\x08", at + 3)
    for m in ZLIB.finditer(data):
        try:
            body = zlib.decompressobj().decompress(data[m.start():], MOST)
        except zlib.error:
            continue
        if len(body) > 16:
            yield "deflate", body
    if data[-8:] == b"\x57\xfb\x80\x8b\x24\x75\x47\xdb":
        try:
            for b in level(data):
                yield "LevelDB", b
        except (IndexError, ValueError, struct.error):
            pass


class Finder:
    def __init__(self, words):
        for name, word in words.items():
            if len(word) < 6 or re.search(r"\s", word):
                raise ValueError(f"chữ {name} phải liền nhau và có ít nhất sáu chữ cái")
        self.forms = {name: forms(word) for name, word in words.items()}
        self.near = {name: spread(word, 48) for name, word in words.items()}
        self.far = {name: spread(word, 160) for name, word in words.items()}
        # Mỗi chữ có vài chữ cái ngoài ASCII: khối không có chữ cái hiếm nhất nào thì khỏi thử các khoảng cách
        self.rare = {name: [struct.pack("<H", max(map(ord, unicodedata.normalize(f, word)))) for f in ("NFC", "NFD")] for name, word in words.items()}

    def look(self, data, path=(), depth=0):
        for name, all_forms in self.forms.items():
            hit = next((how for raw, how in all_forms.items() if raw in data), None)
            if hit is None and any(r in data for r in self.rare[name]):
                hit = "từng chữ cách đều nhau" if any(r.search(data) for r in self.near[name]) else None
            if hit:
                yield name, " > ".join((*path, hit))
        if depth >= DEEP:
            return
        for layer, body in inside(data):
            yield from self.look(body, (*path, layer), depth + 1)
        # Bản ghi thay đổi là nhiều đoạn base64 trong ngoặc kép; gõ từng phím thì mỗi chữ nằm ở một đoạn, các đoạn dài bằng nhau
        runs = []
        for m in RUN.finditer(data):
            body = m[0].rstrip(b"=")
            try:
                runs.append(base64.b64decode(body[:len(body) - (len(body) % 4 == 1)] + b"=" * (-len(body) % 4)))
            except ValueError:
                continue
        if runs:
            joined = b"".join(runs)
            for name in self.forms:
                if any(r in joined for r in self.rare[name]) and any(r.search(joined) for r in self.far[name]):
                    yield name, " > ".join((*path, "base64", "từng chữ cách đều nhau"))


def scan(words, places):
    finder, found, unread, looked, size = Finder(words), [], [], 0, 0
    for p in places:
        root, skip = Path(p["folder"]), [Path(s).resolve() for s in p.get("skip") or ()]
        for f in sorted(root.rglob("*")) if root.is_dir() else ():
            try:
                full = f.resolve()
                if any(s == full or s in full.parents for s in skip) or not f.is_file():
                    continue
                if p.get("since") and f.stat().st_mtime < p["since"]:
                    continue
                data = f.read_bytes()
            except OSError as e:
                unread.append({"place": p["name"], "file": f.relative_to(root).as_posix(), "reason": type(e).__name__})
                continue
            looked, size = looked + 1, size + len(data)
            for name, how in sorted(set(finder.look(data))):
                found.append({"place": p["name"], "file": f.relative_to(root).as_posix(), "word": name, "how": how})
    return {"looked": looked, "bytes": size, "found": found, "unread": unread}


def changes(word, by_key=False):
    """Bản ghi thay đổi như trình soạn thảo ghi: mỗi chữ một mã 32 bit trong một mục có độ dài cố định, cả khối viết bằng base64 trong ngoặc kép."""
    item = [b"\x01" + struct.pack("<IIB", 1, ord(c), 0) for c in word]
    parts = [b"\x4e\0\0\0\x2a\0\0\0" + x + b"\0" * 8 for x in item] if by_key else [b"\x4e\0\0\0\x2a\0\0\0" + b"".join(item)]
    return "".join(f'"{len(x)};{base64.b64encode(x).decode()}",' for x in parts).encode()


def control(folder, word):
    """Mẫu đối chứng: mỗi tệp giấu chữ đó theo một cách. Trả về danh sách tên tệp."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)

    def zipped(name, body):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(name, body)
        return b.getvalue()
    plain = word.encode()
    docx = zipped("word/document.xml", b"<w:t>" + plain + b"</w:t>" + b" " * 500)
    made = {
        "chu.txt": plain, "utf16.bin": b"DOCY;v10;0;" + word.encode("utf-16-le"), "tach-roi.txt": unicodedata.normalize("NFD", word).encode(),
        "goi.docx": docx, "goi-trong-goi.zip": zipped("a/b.docx", docx), "nen.gz": b"rac" + gzip.compress(plain * 3),
        "trang.pdf": b"%PDF-1.7 stream\n" + zlib.compress(b"BT (" + word.encode("utf-16-be") + b") Tj ET") + b"\nendstream",
        "ghi.json": json.dumps({"t": word}).encode(), "trang.html": "".join(f"&#{ord(c)};" if ord(c) > 127 else c for c in word).encode(),
        "changes0.json": changes(word), "changes-tung-phim.json": changes(word, True), "anh.txt": b"data:;base64," + base64.b64encode(b"ab" + plain + b"cd"),
    }
    for name, body in made.items():
        (folder / name).write_bytes(body)
    return sorted(made)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) == 4 and sys.argv[1] == "--control":
        print(json.dumps({"files": control(sys.argv[2], sys.argv[3])}, ensure_ascii=False))
        sys.exit(0)
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    ask = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print(json.dumps(scan(ask["words"], ask["places"]), ensure_ascii=False))
