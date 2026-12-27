# SPDX-License-Identifier: AGPL-3.0-only
"""Chữ Việt theo hai bảng mã đời cũ, như văn bản gõ bằng .VnTime và VNI-Times lưu trong tệp Word."""
import unicodedata

_TCVN3 = dict(zip("àảãáạăằẳẵắặâầẩẫấậđèẻẽéẹêềểễếệìỉĩíịòỏõóọôồổỗốộơờởỡớợùủũúụưừửữứựỳỷỹýỵĂÂÊÔƠƯĐ",
                  map(chr, [0xB5, 0xB6, 0xB7, 0xB8, 0xB9, 0xA8, 0xBB, 0xBC, 0xBD, 0xBE, 0xC6, 0xA9, 0xC7, 0xC8, 0xC9, 0xCA, 0xCB, 0xAE, 0xCC, 0xCE, 0xCF, 0xD0, 0xD1, 0xAA, 0xD2, 0xD3, 0xD4, 0xD5, 0xD6, 0xD7, 0xD8, 0xDC, 0xDD, 0xDE,
                            0xDF, 0xE1, 0xE2, 0xE3, 0xE4, 0xAB, 0xE5, 0xE6, 0xE7, 0xE8, 0xE9, 0xAC, 0xEA, 0xEB, 0xEC, 0xED, 0xEE, 0xEF, 0xF1, 0xF2, 0xF3, 0xF4, 0xAD, 0xF5, 0xF6, 0xF7, 0xF8, 0xF9, 0xFA, 0xFB, 0xFC, 0xFD, 0xFE, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5, 0xA6, 0xA7])))
_TONE = {"": "", "\u0301": "ù", "\u0300": "ø", "\u0309": "û", "\u0303": "õ", "\u0323": "ï"}
_HAT = {"": "â", "\u0301": "á", "\u0300": "à", "\u0309": "å", "\u0303": "ã", "\u0323": "ä"}
_BREVE = {"": "ê", "\u0301": "é", "\u0300": "è", "\u0309": "ú", "\u0303": "ü", "\u0323": "ë"}
_I = {"\u0301": "í", "\u0300": "ì", "\u0309": "æ", "\u0303": "ó", "\u0323": "ò"}


def tcvn3(text):
    return "".join(_TCVN3.get(c, c) for c in unicodedata.normalize("NFC", text))


def vni(text):
    out = ""
    for c in unicodedata.normalize("NFC", text):
        base, *marks = unicodedata.normalize("NFD", c)
        tone = next((m for m in marks if m in _TONE), "")
        low, shape = base.lower(), next((m for m in marks if m not in _TONE), "")
        if low == "đ":
            new = "ñ"
        elif low == "i" and tone:
            new = _I[tone]
        elif low == "y" and tone == "\u0323":
            new = "î"
        elif shape == "\u0302":
            new = low + _HAT[tone]
        elif shape == "\u0306":
            new = low + _BREVE[tone]
        elif shape == "\u031b":
            new = {"o": "ô", "u": "ö"}[low] + _TONE[tone]
        elif marks and shape == "":
            new = low + _TONE[tone]
        else:
            out += c
            continue
        out += new.upper() if base.isupper() else new
    return out
