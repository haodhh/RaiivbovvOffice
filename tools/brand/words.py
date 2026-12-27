#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Bổ sung từ điển chính tả tiếng Việt.

    python tools/brand/words.py <vi_VN.dic> [câu cần thử]

Từ điển gốc chỉ viết "hoá, xoá, khoá, huỷ, tuỳ". Hầu hết người Việt gõ "hóa, xóa, khóa, hủy, tùy", nên hóa đơn nào cũng bị gạch đỏ. Hai cách viết đều đúng:
fill() giữ mọi từ gốc, thêm cách viết thứ hai cho từng từ và thêm những từ trong brand/words/vi_VN.txt. apply_brand.py gọi hàm này.
"""
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from translations import new_tones  # noqa: E402

DIC = "dictionaries/vi_VN/vi_VN.dic"
WORD = re.compile(r"[^\W_]+(?:['-][^\W_]+)*")


class Unknown(Exception):
    pass


def extra():
    text = (ROOT / "brand" / "words" / "vi_VN.txt").read_text(encoding="utf-8")
    out = [w for line in text.splitlines() if not line.startswith("#") for w in line.split()]
    bad = [w for w in out if not WORD.fullmatch(w) or unicodedata.normalize("NFC", w) != w]
    if bad:
        raise Unknown(f"brand/words/vi_VN.txt: {', '.join(bad)}")
    return out


def extend(dic):
    """Trả về từ điển mới. Dòng đầu của tệp .dic là số từ."""
    head, *lines = dic.replace("\r\n", "\n").rstrip("\n").split("\n")
    if not head.strip().isdigit() or not lines:
        raise Unknown("vi_VN.dic: dòng đầu không phải số từ")
    if any("/" in line for line in lines):
        raise Unknown("vi_VN.dic: từ nay có luật biến hình, cách bổ sung phải viết lại")
    words = dict.fromkeys(line.strip() for line in lines if line.strip())
    second = [w for w in map(new_tones, words) if w not in words]
    if len(second) < 60:
        raise Unknown(f"vi_VN.dic: chỉ có {len(second)} từ cần cách viết thứ hai, từ điển gốc đã đổi")
    words.update(dict.fromkeys(second))
    words.update(dict.fromkeys(extra()))
    return f"{len(words)}\n" + "\n".join(words) + "\n", len(second), len(words)


def fill(tree, log=print):
    before = tree.read(DIC)
    text, second, total = extend(before)
    tree.write_text(DIC, text)
    log(f"  words  Vietnamese dictionary: {total} words, {second} of them the other way to place the tone")


def unknown(dic, text):
    """Những từ mà trình kiểm chính tả sẽ gạch đỏ, theo cách Hunspell đọc chữ hoa: viết hoa cả từ hay chữ đầu thì tra dạng chữ thường."""
    words = {w.strip() for w in dic.split("\n")[1:]}
    return [w for w in WORD.findall(unicodedata.normalize("NFC", text))
            if not (w in words or w.lower() in words and (w.isupper() or w[0].isupper() and w[1:].islower() or w.islower()) or w.isdigit())]


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.stdout.reconfigure(encoding="utf-8")
    new, second, total = extend(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print(f"{total} từ, thêm {second} cách đặt dấu")
    if len(sys.argv) > 2:
        print("gạch đỏ:", ", ".join(unknown(new, " ".join(sys.argv[2:]))) or "không có")
