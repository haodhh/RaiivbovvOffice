#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Ghép bản dịch của RaiivbovvOffice vào các trình soạn thảo, và kiểm không còn chỗ nào thiếu.

    python tools/brand/translations.py <thư mục DesktopEditors> [--list]

Bản gốc dịch được khoảng một nửa giao diện sang tiếng Việt, nhiều chỗ sai nghĩa. Với mỗi ngôn ngữ có thư mục trong i18n/:
    editors.json       câu tiếng Anh -> bản dịch, cho các khóa mà bản gốc chưa có
    corrections.json   câu tiếng Anh -> bản dịch thay cho bản gốc; null: giữ bản gốc vì câu này đổi nghĩa theo chỗ dùng
    keys.json          khóa -> bản dịch, khi cùng một câu phải dịch khác nhau
    desktop.json       câu tiếng Anh -> bản dịch của hộp thoại và cửa sổ (desktop-apps/win-linux/langs), .qm được tạo lại
    start.json         khóa -> bản dịch của trang chủ
    installer.json     khóa -> bản dịch của bộ cài
apply_brand.py gọi fill() và fill_native() sau khi đổi tên. Thiếu bản dịch hoặc sai chỗ trống ({0}, %1, thẻ HTML) thì dừng.
"""
import collections
import json
import re
import sys
import unicodedata
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qm  # noqa: E402

LANGS, START, INSTALLER = "desktop-apps/win-linux/langs/", "desktop-apps/common/loginpage/", "desktop-apps/package/inno/_messages.iss"
EDITORS = ("documenteditor", "spreadsheeteditor", "presentationeditor", "pdfeditor", "visioeditor")
# Những gì phải có nguyên vẹn trong bản dịch
MARKS = re.compile(r"\{\d+\}|%\d|\$\d|</?[a-zA-Z][^>]*>")
# Câu dịch thêm phần hướng dẫn nên có nhiều thẻ xuống dòng hơn câu gốc
LONGER = re.compile(r"^This file cannot be saved or created\.")

# Thống nhất cách gọi trong phần bản gốc đã dịch: (mẫu, thay bằng)
SAME_WORDS = {
    "vi": [(r"[Ss]iêu liên kết", "liên kết"), (r"[Bb]ình luận", "nhận xét"), (r"(?<![\w.])[Ff]iles?(?!\w|\.\w)", "tệp"), (r"[Tt]ập tin", "tệp"), (r"[Ss]erver", "máy chủ"), (r"[Mm]áy Chủ Tài Liệu", "máy chủ tài liệu"),
           (r"[Đđ]ồng chỉnh sửa", "cùng soạn thảo"), (r"[Dd]rop ?[Cc]ap", "chữ lớn đầu đoạn"), (r"[Aa]uto[Ss]hape", "hình"), (r"(?<!\w)[Tt]hemes?(?!\w)", "chủ đề"), (r"(?<!\w)[Pp]laceholder(?!\w)", "chỗ trống"),
           (r"(?<!\w)[Tt]emplates?(?!\w)", "mẫu"), (r"(?<!\w)[Tt]extures?(?!\w)", "họa tiết"), (r"(?<!\w)[Hh]eaders?(?!\w)", "đầu trang"), (r"(?<!\w)[Ff]ooters?(?!\w)", "chân trang"), (r"[Tt]ải về", "tải xuống"),
           (r"[Nn]hấp( chuột)?( vào)?", "bấm"), (r"[Vv]ui lòng", "hãy"), (r"bản trình bày", "bản trình chiếu"), (r"^[Hh]iển thị", "hiện"), (r"[Pp]hạm vi ô", "vùng ô"), (r"[Kk]ey", "khóa")],
}
# Chữ viết hoa giữa câu mà không phải tên riêng
LOWER = {"vi": re.compile(r"(?<=[^\W\d_] )(Nâng cao|Dữ liệu|Tài liệu|Bảng tính|Trình chiếu|Đối tượng|Văn bản|Thay đổi|Biểu đồ|Hình ảnh|Liên kết|Nội dung|Bảng|Cột|Hàng|Trang|Ô|Đa cấp|Kiểu|Thanh|Trống|Bằng|Tên|Lề|Khung|Hiện|Đoạn|Phương tiện|"
                          r"Ghi chú|Loại|Cảnh báo|Thay thế|Dấu|Số|Giờ|Lưu|In|Theo|Căn|Hoạt hình|Giải|Quy|Định|Lỗi|Bộ|Quản|Nhóm|Phần|Cài|Nhập|Trộn|Cận|Màu|Chữ|Cắt|Dán|Trả lời|Sao|Máy chủ|Mẫu|Chủ đề|Họa tiết|Tệp|Người|"
                          r"Hiển thị|Vị trí|Kích thước|Khoảng|Tất cả|Chọn|Cộng tác|Thời gian|Giá trị|Mặc định|Trục|Nhãn)(?![\w])")}
# Kiểu đặt dấu thanh cũ: tuỳ, khoá. Phần mới dịch viết tùy, khóa. Sau chữ q thì u thuộc về phụ âm: quý, quỳ
OLD_TONES = re.compile(r"(?<![qQ])(uỳ|uý|uỷ|uỹ|uỵ|oà|oá|oả|oã|oạ|oè|oé|oẻ|oẽ|oẹ)(?!\w)", re.I)
TONES = {"\u0300", "\u0301", "\u0303", "\u0309", "\u0323"}


class Missing(Exception):
    pass


def load(lang, name):
    p = ROOT / "i18n" / lang / name
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def new_tones(text):
    """tuỳ -> tùy, khoá -> khóa: chuyển dấu thanh từ nguyên âm sau sang nguyên âm trước."""
    def move(m):
        first, second = m[0]
        base = unicodedata.normalize("NFD", second)
        tone = next(c for c in base if c in TONES)
        return unicodedata.normalize("NFC", first + tone + base.replace(tone, ""))
    return OLD_TONES.sub(move, text)


def tidy(text, lang):
    """Cùng một cách gọi, cùng một kiểu viết hoa và đặt dấu như phần mới dịch."""
    out = new_tones(unicodedata.normalize("NFC", text)) if lang == "vi" else text
    for pattern, word in SAME_WORDS.get(lang, ()):
        out = re.sub(pattern, lambda m: word[0].upper() + word[1:] if m[0][0].isupper() or m.start() == 0 else word, out)
    if lang in LOWER:
        out = LOWER[lang].sub(lambda m: m[0][0].lower() + m[0][1:], out)
        # Chữ thường ở đầu câu khi câu gốc viết hoa
        out = out[:1].upper() + out[1:] if text[:1].isupper() else out
    return out


def problems(source, text, breaks=True):
    """breaks: phải có đúng ngần ấy chỗ xuống dòng; hộp thoại gốc tự xuống dòng nên không cần."""
    a, b = (sorted(m for m in MARKS.findall(t) if breaks or not m.startswith("<br")) for t in (source, text))
    if a != b and not LONGER.match(source):
        return f"khác chỗ trống: {a} và {b}"
    if source.strip() and not text.strip():
        return "trống"
    return None


# Tên quen gọi của từng lệnh: "tên trong giao diện=tên khác,tên khác;...". Vế trái phải đúng chữ trong giao diện thì ô Tìm lệnh mới nhận ra
SYNONYMS = "Common.UI.CommandSearch.textSynonyms"


def names(text):
    return [part.split("=")[0] for part in text.split(";") if part]


def fill(tree, log=print):
    """tree: đối tượng có read(rel), exists(rel), write_text(rel, text), như Tree của apply_brand.py."""
    done = 0
    for lang in sorted(p.name for p in (ROOT / "i18n").iterdir() if p.is_dir()):
        new, fixed, by_key = load(lang, "editors.json"), load(lang, "corrections.json"), load(lang, "keys.json")
        english, had = {}, {}
        for editor in EDITORS:
            folder = f"web-apps/apps/{editor}/main/locale/"
            english[editor] = json.loads(tree.read(folder + "en.json"), object_pairs_hook=collections.OrderedDict)
            had[editor] = json.loads(tree.read(folder + f"{lang}.json"), object_pairs_hook=collections.OrderedDict) if tree.exists(folder + f"{lang}.json") else {}
        # Cùng một câu đã được bản gốc dịch ở trình khác
        elsewhere = collections.defaultdict(collections.Counter)
        for editor in EDITORS:
            for key, source in english[editor].items():
                text = had[editor].get(key)
                if text and text != source:
                    elsewhere[source][tidy(text, lang)] += 1
        bad, used, said, other = [], set(), set(), set()
        for editor in EDITORS:
            out = collections.OrderedDict()
            for key, source in english[editor].items():
                old = had[editor].get(key)
                if key in by_key:
                    text = by_key[key]
                elif old:
                    text = fixed.get(source) or (new.get(source) if source not in fixed else None) or tidy(old, lang)
                else:
                    text = new.get(source) or fixed.get(source) or (elsewhere[source].most_common(1)[0][0] if elsewhere.get(source) else None)
                used.add(source)
                if text is None:
                    bad.append(f"{lang} {key}: chưa dịch {source!r}")
                    continue
                why = problems(source, text)
                if why:
                    bad.append(f"{lang} {key}: {why}: {text!r}")
                out[key] = text
            said |= {text.lower() for text in out.values()}
            other |= {name.lower() for name in names(out.get(SYNONYMS, ""))}
            changed = json.dumps(out, ensure_ascii=False, indent=2) + "\n"
            rel = f"web-apps/apps/{editor}/main/locale/{lang}.json"
            if out and (not tree.exists(rel) or json.loads(tree.read(rel)) != out):
                tree.write_text(rel, changed)
                done += sum(out.get(k) != had[editor].get(k) for k in out)
        bad += [f"{lang}: bản dịch thừa, câu này không còn trong mã gốc: {s!r}" for s in list(new) + list(fixed) if s not in used]
        bad += [f"{lang} {SYNONYMS}: giao diện không có lệnh nào tên {name!r}" for name in sorted(other - said)]
        if bad:
            raise Missing(f"{len(bad)} chỗ trong bản dịch chưa ổn:\n" + "\n".join(bad[:60]))
        log(f"  i18n   {lang}: {sum(map(len, english.values()))} khóa đủ bản dịch")
    return done



def fill_native(tree, log=print):
    """Hộp thoại gốc, trang chủ và bộ cài. .qm của mọi ngôn ngữ được tạo lại, vì tên ứng dụng trong đó cũng đổi."""
    bad = []
    english, _ = qm.read_ts(tree.read(LANGS + "en.ts").lstrip("\ufeff"), True)
    for lang in sorted(p.name for p in (ROOT / "i18n").iterdir() if p.is_dir()):
        words, rel = load(lang, "desktop.json"), f"{LANGS}{lang}.ts"
        text, used = tree.read(rel).lstrip("\ufeff"), set()

        def message(m):
            source = qm.plain(m[2])
            used.add(source)
            old = qm.plain(m[4])
            new = words.get(source) or tidy(old, lang)
            why = problems(source, new, False) if new else None
            if why:
                bad.append(f"{rel} {source!r}: {why}: {new!r}")
            return m[0] if new == old and "unfinished" not in m[3] else f"{m[1]}{m[2]}</source>{m[5]}<translation>{escape(new)}</translation>"
        text = re.sub(r"(<source>)((?:(?!</source>).)*)</source>()()(\s*(?:<(?:comment|extracomment|translatorcomment)>.*?</\w+>\s*)*)<translation([^>]*)>((?:(?!</translation>).)*)</translation>",
                      lambda m: message({0: m[0], 1: m[1], 2: m[2], 3: m[6], 4: m[7], 5: m[5]}) if "<numerusform" not in m[7] else m[0], text, flags=re.S)
        # Câu mà bản gốc chưa đưa vào tệp của ngôn ngữ này
        have = {(c, s) for c, s, _, _ in qm.read_ts(text)[0]}
        for context, source, comment, _ in english:
            if (context, source) in have:
                continue
            new = words.get(source)
            used.add(source)
            if not new:
                bad.append(f"{rel} {context}: chưa dịch {source!r}")
                continue
            note = f"<comment>{escape(comment)}</comment>" if comment else ""
            block = f"    <message>\n        <source>{escape(source)}</source>{note}\n        <translation>{escape(new)}</translation>\n    </message>\n"
            at = text.find(f"<name>{context}</name>")
            at = text.find("</context>", at) if at >= 0 else -1
            text = text[:at] + block + text[at:] if at >= 0 else text.replace("</TS>", f"<context>\n    <name>{context}</name>\n{block}</context>\n</TS>")
            have.add((context, source))
        bad += [f"{lang} desktop.json: thừa {s!r}" for s in words if s not in used]
        tree.write_text(rel, text)

        # Trang chủ
        words, rel = load(lang, "start.json"), f"{START}locale/{lang}.js"
        text, source = tree.read(rel), tree.read(START + "src/locale.js")
        line = r"(?m)^(\s*)(%s)(\s*:\s*)(`(?:[^`\\]|\\.)*`|'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")(\s*,?[ \t]*)$"
        keys = dict((m[2], m[4][1:-1]) for m in re.finditer(line % r"[\w-]+", source))
        added = []
        for key, new in words.items():
            value = "'" + new.replace("\\", "\\\\").replace("'", "\\'") + "'"
            if key not in keys:
                bad.append(f"{lang} start.json: thừa {key!r}")
                continue
            why = problems(keys[key], new)
            if why:
                bad.append(f"{rel} {key}: {why}: {new!r}")
            text, n = re.subn(line % re.escape(key), lambda m: m[1] + m[2] + m[3] + value + m[5], text)
            if not n:
                added.append(f"    {key}: {value},")
        if added:
            at = text.rindex("}")
            text = text[:at].rstrip() + ("" if text[:at].rstrip().endswith((",", "{")) else ",") + "\n" + "\n".join(added) + "\n" + text[at:]
        text = re.sub(line % r"[\w-]+", lambda m: m[1] + m[2] + m[3] + m[4][0] + (m[4][1:-1] if m[2] in words else tidy(m[4][1:-1], lang)) + m[4][-1] + m[5], text)
        now = {m[2] for m in re.finditer(line % r"[\w-]+", text)}
        bad += [f"{rel}: chưa dịch {k} = {keys[k]!r}" for k in keys if k not in now]
        tree.write_text(rel, text)

        # Bộ cài
        words = load(lang, "installer.json")
        if words:
            text = tree.read(INSTALLER)
            for key, new in words.items():
                text, n = re.subn(rf"(?m)^({lang}\.{key}\s*=).*$", lambda m: m[1] + new, text)
                if n != 1:
                    bad.append(f"{INSTALLER}: {lang}.{key} có {n} dòng")
            tree.write_text(INSTALLER, text)
    if bad:
        raise Missing(f"{len(bad)} chỗ trong bản dịch chưa ổn:\n" + "\n".join(bad[:60]))
    count = 0
    for rel in tree.glob(LANGS + "*.ts"):
        binary = rel[:-3] + ".qm"
        old = (tree.root / binary).read_bytes() if (tree.root / binary).is_file() else b""
        try:
            tree.new[binary] = qm.compile_ts(tree.read(rel).lstrip("\ufeff"), old)
            count += 1
        except qm.ParseError:
            log(f"  i18n   {rel}: XML hỏng từ bản gốc, giữ .qm cũ")
    log(f"  i18n   {count} tệp .qm tạo lại")
    return count


def main(argv):
    sys.path.insert(0, str(ROOT / "tools"))
    import apply_brand
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    tree = apply_brand.Tree(Path(argv[0]).resolve())
    try:
        n = fill(tree)
        fill_native(tree)
    except Missing as e:
        print(e)
        return 1
    print(f"{n} khóa có bản dịch mới hoặc sửa lại")
    if "--list" in argv:
        for rel, data in tree.new.items():
            if not rel.endswith(".json"):
                continue
            before, after = json.loads((tree.root / rel).read_text(encoding="utf-8-sig")) if (tree.root / rel).is_file() else {}, json.loads(data)
            for key in after:
                if key in before and before[key] != after[key]:
                    print(f"{key}\n    {before[key]}\n    {after[key]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
