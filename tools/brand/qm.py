#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Tạo tệp .qm của Qt từ .ts, như lrelease, không cần cài Qt.

Bản gốc nhúng thẳng các .qm có sẵn trong kho vào chương trình, nên sửa .ts mà không tạo lại .qm thì không có tác dụng.
tests/test_translations.py kiểm bộ này cho ra đúng những gì tệp .qm của Qt chứa.
"""
import re
import struct
from xml.etree import ElementTree
from xml.sax.saxutils import unescape

ParseError = ElementTree.ParseError

MAGIC = bytes.fromhex("3cb86418caef9c95cd211cbf60a1bddd")
HASHES, MESSAGES, CONTEXTS, NUMERUS, LANGUAGE = 0x42, 0x69, 0x2F, 0x88, 0xA7
END, TRANSLATION, SOURCE, CONTEXT, COMMENT = 1, 3, 6, 7, 8


def elf_hash(*parts):
    h = 0
    for part in parts:
        for c in part:
            h = ((h << 4) + c) & 0xFFFFFFFF
            g = h & 0xF0000000
            if g:
                h ^= g >> 24
            h &= ~g & 0xFFFFFFFF
    return h or 1


def plain(text):
    return unescape(text, {"&quot;": '"', "&apos;": "'"})


def read_ts(text, everything=False):
    """[(ngữ cảnh, câu gốc, ghi chú, [bản dịch])] của những câu đã dịch, theo thứ tự trong tệp. everything: cả câu chưa dịch."""
    # da.ts của bản gốc có chú thích kiểu C ngay sau <!DOCTYPE>, làm hỏng cú pháp XML
    text = re.sub(r"(?s)(<!DOCTYPE TS>\s*)/\*.*?\*/", r"\1", text)
    root, out = ElementTree.fromstring(text), []
    for context in root.iter("context"):
        name = context.findtext("name") or ""
        for m in context.iter("message"):
            t = m.find("translation")
            if t is None or t.get("type") in ("obsolete", "vanished") or (t.get("type") == "unfinished" and not everything):
                continue
            forms = [f.text or "" for f in t.iter("numerusform")] or [t.text or ""]
            if any(forms) or everything:
                out.append((name, m.findtext("source") or "", m.findtext("comment") or "", forms))
    return out, root.get("language") or ""


def compile_ts(text, old=b""):
    """old: .qm có sẵn, để giữ lại phần ngôn ngữ và quy tắc số nhiều của nó."""
    other = {tag: part for tag, part in (sections(old) if old else [])}
    messages, _ = read_ts(text)
    plain, chosen = {(c, s) for c, s, note, _ in messages if not note}, {}
    for context, source, comment, forms in messages:
        # Như lrelease: ghi chú chỉ được giữ khi cần để phân biệt hai câu giống nhau
        if comment and context and (context, source) not in plain and (context, source, "") not in chosen:
            comment = ""
        chosen.setdefault((context, source, comment), forms)
    body, table = b"", []
    for (context, source, comment), forms in sorted(chosen.items(), key=lambda m: tuple(x.encode() for x in m[0])):
        table.append((elf_hash(source.encode(), comment.encode()), len(body)))
        for form in forms:
            data = form.encode("utf-16-be", "surrogatepass")
            body += struct.pack(">BI", TRANSLATION, len(data)) + data
        for tag, part in ((COMMENT, comment), (SOURCE, source), (CONTEXT, context)):
            data = part.encode()
            body += struct.pack(">BI", tag, len(data)) + data
        body += struct.pack(">B", END)
    hashes = b"".join(struct.pack(">II", h, at) for h, at in sorted(table))
    parts = ((LANGUAGE, other.get(LANGUAGE)), (HASHES, hashes), (MESSAGES, body), (NUMERUS, other.get(NUMERUS)))
    return MAGIC + b"".join(struct.pack(">BI", tag, len(part)) + part for tag, part in parts if part)


def sections(data):
    if data[:16] != MAGIC:
        raise ValueError("không phải tệp .qm")
    at, out = 16, []
    while at < len(data):
        tag, size = struct.unpack_from(">BI", data, at)
        out.append((tag, data[at + 5:at + 5 + size]))
        at += 5 + size
    return out


def read_qm(data):
    """{(ngữ cảnh, câu gốc, ghi chú): [bản dịch]} như QTranslator tìm thấy qua bảng băm."""
    parts = dict(sections(data))
    table, body, out = parts[HASHES], parts[MESSAGES], {}
    for i in range(0, len(table), 8):
        h, at = struct.unpack_from(">II", table, i)
        entry = {TRANSLATION: [], SOURCE: "", CONTEXT: "", COMMENT: ""}
        while True:
            tag = body[at]
            at += 1
            if tag == END:
                break
            size = struct.unpack_from(">I", body, at)[0]
            size = 0 if size == 0xFFFFFFFF else size                    # không có bản dịch, Qt dùng câu gốc
            part = body[at + 4:at + 4 + size]
            at += 4 + size
            if tag == TRANSLATION:
                entry[tag].append(part.decode("utf-16-be", "surrogatepass"))
            else:
                entry[tag] = part.decode()
        out[(entry[CONTEXT], entry[SOURCE], entry[COMMENT])] = entry[TRANSLATION]
        if entry[SOURCE] and h != elf_hash(entry[SOURCE].encode(), entry[COMMENT].encode()):
            raise ValueError(f"sai mã băm của {entry[SOURCE]!r}")
    return out

