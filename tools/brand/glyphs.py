# SPDX-License-Identifier: AGPL-3.0-only
"""Đọc nét chữ từ tệp TrueType để logo không phụ thuộc phông cài trên máy.

Chỉ hỗ trợ phần cần cho logo: bảng cmap kiểu 4, glyf đơn và ghép, không kerning.
"""
import struct


class Font:
    def __init__(self, path):
        self.d = open(path, "rb").read()
        n = struct.unpack(">H", self.d[4:6])[0]
        self.t = {}
        for i in range(n):
            tag, _, off, length = struct.unpack(">4sIII", self.d[12 + 16 * i:28 + 16 * i])
            self.t[tag.decode()] = (off, length)
        head = self.t["head"][0]
        self.upem = self._u16(head + 18)
        self.long_loca = self._u16(head + 50) == 1
        self.n_hmetrics = self._u16(self.t["hhea"][0] + 34)
        self.cmap = self._read_cmap()

    def _u16(self, o):
        return struct.unpack(">H", self.d[o:o + 2])[0]

    def _i16(self, o):
        return struct.unpack(">h", self.d[o:o + 2])[0]

    def _read_cmap(self):
        base = self.t["cmap"][0]
        for i in range(self._u16(base + 2)):
            pid, _, off = struct.unpack(">HHI", self.d[base + 4 + 8 * i:base + 12 + 8 * i])
            o = base + off
            if pid in (0, 3) and self._u16(o) == 4:
                seg = self._u16(o + 6) // 2
                end, start = o + 14, o + 16 + 2 * seg
                delta, rng = start + 2 * seg, start + 4 * seg
                table = {}
                for s in range(seg):
                    first, last = self._u16(start + 2 * s), self._u16(end + 2 * s)
                    for c in range(first, last + 1):
                        if c == 0xFFFF:
                            continue
                        r = self._u16(rng + 2 * s)
                        if r == 0:
                            g = (c + self._u16(delta + 2 * s)) & 0xFFFF
                        else:
                            g = self._u16(rng + 2 * s + r + 2 * (c - first))
                            if g:
                                g = (g + self._u16(delta + 2 * s)) & 0xFFFF
                        if g:
                            table[c] = g
                return table
        raise ValueError("font has no format 4 cmap")

    def advance(self, gid):
        return self._u16(self.t["hmtx"][0] + 4 * min(gid, self.n_hmetrics - 1))

    def _offset(self, gid):
        loca = self.t["loca"][0]
        if self.long_loca:
            a, b = struct.unpack(">II", self.d[loca + 4 * gid:loca + 4 * gid + 8])
        else:
            a, b = (2 * self._u16(loca + 2 * gid), 2 * self._u16(loca + 2 * gid + 2))
        return self.t["glyf"][0] + a, b - a

    def contours(self, gid):
        o, length = self._offset(gid)
        if not length:
            return []
        n = self._i16(o)
        p = o + 10
        if n < 0:                                   # glyph ghép
            out = []
            while True:
                flags, sub = self._u16(p), self._u16(p + 2)
                p += 4
                if flags & 1:
                    dx, dy = self._i16(p), self._i16(p + 2)
                    p += 4
                else:
                    dx, dy = struct.unpack(">bb", self.d[p:p + 2])
                    p += 2
                if flags & 0xC8:
                    raise ValueError("scaled composite glyphs are not supported")
                out += [[(x + dx, y + dy, on) for x, y, on in c] for c in self.contours(sub)]
                if not flags & 0x20:
                    return out
        ends = [self._u16(p + 2 * i) for i in range(n)]
        p += 2 * n
        p += 2 + self._u16(p)
        total = ends[-1] + 1
        flags = []
        while len(flags) < total:
            f = self.d[p]
            p += 1
            flags.append(f)
            if f & 8:
                flags += [f] * self.d[p]
                p += 1
        coords = []
        for short, same in ((2, 16), (4, 32)):
            v, vals = 0, []
            for f in flags:
                if f & short:
                    v += self.d[p] if f & same else -self.d[p]
                    p += 1
                elif not f & same:
                    v += self._i16(p)
                    p += 2
                vals.append(v)
            coords.append(vals)
        pts = [(x, y, bool(f & 1)) for x, y, f in zip(coords[0], coords[1], flags)]
        out, s = [], 0
        for e in ends:
            out.append(pts[s:e + 1])
            s = e + 1
        return out


def text_path(font, text, x, baseline, size):
    """Trả về (path SVG, x kết thúc) cho một dòng chữ."""
    k = size / font.upem
    out = []

    def pt(px, py):
        return f"{x + px * k:.2f} {baseline - py * k:.2f}"

    for ch in text:
        gid = font.cmap[ord(ch)]
        for c in font.contours(gid):
            if not c[0][2]:                         # bắt đầu bằng điểm nằm trên nét
                c = c[1:] + c[:1] if c[1][2] else [((c[0][0] + c[-1][0]) / 2, (c[0][1] + c[-1][1]) / 2, True)] + c
            seg = [f"M{pt(*c[0][:2])}"]
            ring = c[1:] + c[:1]
            i = 0
            while i < len(ring):
                px, py, on = ring[i]
                if on:
                    seg.append(f"L{pt(px, py)}")
                else:
                    nx, ny, non = ring[(i + 1) % len(ring)]
                    if non:
                        i += 1
                    else:
                        nx, ny = (px + nx) / 2, (py + ny) / 2
                    seg.append(f"Q{pt(px, py)} {pt(nx, ny)}")
                i += 1
            out.append("".join(seg) + "Z")
        x += font.advance(gid) * k
    return "".join(out), x
