# SPDX-License-Identifier: AGPL-3.0-only
"""Mã hóa PDF viết bằng Python thuần, chỉ để tạo tệp mẫu có mật khẩu. Không dùng cho việc bảo mật thật."""
import hashlib

PAD = bytes.fromhex("28BF4E5E4E758A4164004E56FFFA01082E2E00B6D0683E802F0CA9FE6453697A")


def rc4(key, data):
    s, j, out = list(range(256)), 0, bytearray()
    for i in range(256):
        j = (j + s[i] + key[i % len(key)]) & 255
        s[i], s[j] = s[j], s[i]
    i = j = 0
    for c in data:
        i = (i + 1) & 255
        j = (j + s[i]) & 255
        s[i], s[j] = s[j], s[i]
        out.append(c ^ s[(s[i] + s[j]) & 255])
    return bytes(out)


def _boxes():
    exp, log, x = [0] * 512, [0] * 256, 1
    for i in range(255):
        exp[i], log[x] = x, i
        x ^= (x << 1) ^ (0x11B if x & 0x80 else 0)
        x &= 0xFF if x < 256 else 0x1FF
    for i in range(255, 512):
        exp[i] = exp[i - 255]
    box = []
    for i in range(256):
        v = exp[255 - log[i]] if i else 0
        w = v
        for k in range(1, 5):
            w ^= ((v << k) | (v >> (8 - k))) & 255
        box.append(w ^ 0x63)
    return box


SBOX = _boxes()


def _double(a):
    return ((a << 1) ^ (0x1B if a & 0x80 else 0)) & 255


def aes_cbc(key, iv, data):
    """Mã hóa AES-CBC, data đã đủ khối 16 byte."""
    nk, rounds = len(key) // 4, len(key) // 4 + 6
    w, rcon = [list(key[4 * i:4 * i + 4]) for i in range(nk)], 1
    for i in range(nk, 4 * (rounds + 1)):
        t = list(w[i - 1])
        if i % nk == 0:
            t = [SBOX[b] for b in t[1:] + t[:1]]
            t[0] ^= rcon
            rcon = _double(rcon)
        elif nk > 6 and i % nk == 4:
            t = [SBOX[b] for b in t]
        w.append([a ^ b for a, b in zip(w[i - nk], t)])
    keys = [sum(w[4 * r:4 * r + 4], []) for r in range(rounds + 1)]
    out, last = bytearray(), iv
    for at in range(0, len(data), 16):
        s = [a ^ b ^ k for a, b, k in zip(data[at:at + 16], last, keys[0])]
        for r in range(1, rounds + 1):
            s = [SBOX[s[(i + 4 * (i % 4)) % 16]] for i in range(16)]
            if r < rounds:
                mixed = []
                for c in range(0, 16, 4):
                    a = s[c:c + 4]
                    t = a[0] ^ a[1] ^ a[2] ^ a[3]
                    mixed += [a[i] ^ t ^ _double(a[i] ^ a[(i + 1) % 4]) for i in range(4)]
                s = mixed
            s = [a ^ k for a, k in zip(s, keys[r])]
        last = bytes(s)
        out += last
    return bytes(out)


def pad(data):
    n = 16 - len(data) % 16
    return data + bytes([n]) * n


class Rc4:
    """V2 R3, khóa 128 bit."""

    def __init__(self, user, owner, rights, ident):
        a, b = ((p.encode("latin-1") + PAD)[:32] for p in (user, owner or user))
        k = hashlib.md5(b).digest()
        for _ in range(50):
            k = hashlib.md5(k).digest()
        o = a
        for i in range(20):
            o = rc4(bytes(x ^ i for x in k), o)
        key = hashlib.md5(a + o + (rights & 0xFFFFFFFF).to_bytes(4, "little") + ident).digest()
        for _ in range(50):
            key = hashlib.md5(key).digest()
        u = hashlib.md5(PAD + ident).digest()
        for i in range(20):
            u = rc4(bytes(x ^ i for x in key), u)
        self.key = key
        self.entry = f"<< /Filter /Standard /V 2 /R 3 /Length 128 /P {rights} /O <{o.hex()}> /U <{(u + bytes(16)).hex()}> >>"

    def lock(self, n, data):
        return rc4(hashlib.md5(self.key + n.to_bytes(3, "little") + b"\0\0").digest()[:16], data)


def _hash(password, salt, extra=b""):
    k, i = hashlib.sha256(password + salt + extra).digest(), 0
    while True:
        e = aes_cbc(k[:16], k[16:32], (password + k + extra) * 64)
        k = (hashlib.sha256, hashlib.sha384, hashlib.sha512)[sum(e[:16]) % 3](e).digest()
        i += 1
        if i >= 64 and e[-1] <= i - 32:
            return k[:32]


class Aes256:
    """V5 R6, AES 256 bit, như Acrobat và WPS đời mới."""

    def __init__(self, user, owner, rights, ident):
        seed = lambda t, n: hashlib.sha256(ident + t).digest()[:n]  # noqa: E731
        self.key = seed(b"khoa", 32)
        a, b = user.encode("utf-8"), (owner or user).encode("utf-8")
        us, ks, os_, kos = (seed(t, 8) for t in (b"1", b"2", b"3", b"4"))
        u = _hash(a, us) + us + ks
        ue = aes_cbc(_hash(a, ks), bytes(16), self.key)
        o = _hash(b, os_, u) + os_ + kos
        oe = aes_cbc(_hash(b, kos, u), bytes(16), self.key)
        perms = (rights & 0xFFFFFFFF).to_bytes(4, "little") + b"\xff\xff\xff\xffTadb" + seed(b"5", 4)
        self.entry = (f"<< /Filter /Standard /V 5 /R 6 /Length 256 /P {rights} /O <{o.hex()}> /U <{u.hex()}> /OE <{oe.hex()}> /UE <{ue.hex()}> /Perms <{aes_cbc(self.key, bytes(16), perms).hex()}> /EncryptMetadata true "
                      "/CF << /StdCF << /AuthEvent /DocOpen /CFM /AESV3 /Length 32 >> >> /StmF /StdCF /StrF /StdCF >>")
        self.seed = seed

    def lock(self, n, data):
        iv = self.seed(b"iv" + n.to_bytes(4, "little"), 16)
        return iv + aes_cbc(self.key, iv, pad(data))
