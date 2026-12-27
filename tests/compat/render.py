#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""So hình từng trang của tệp mà ứng dụng đã lưu với tệp gốc được sửa thẳng trong XML (edit.py), do cùng một bộ vẽ vẽ ra.

    python tests/compat/render.py <thư mục mẫu> <thư mục kết quả của roundtrip.mjs> <kết quả> --with soffice[=đường dẫn] | wps | app=<thư mục cài>
        [--only DOCX-01,XLSX] [--rest "so ở đâu"] [--jobs 4] [--dpi 150]

soffice: LibreOffice đổi hai tệp sang PDF. Nó không chung mã nguồn với ứng dụng, nên nói lên điều người nhận thấy, kể cả những thứ mà bộ chuyển của ứng
dụng vẽ giống nhau vì nó không biết tới, như viền kép. Chiều cao hàng do ứng dụng đo lại có thể khác vài phần mười điểm, nên ở đây không so từng điểm ảnh
mà so từng chữ, vị trí, trang, hình và số nét vẽ. wps: WPS Office đang cài trên máy xuất PDF, so như LibreOffice; đây là điều người dùng WPS thấy. app: bộ chuyển của chính bản đang thử, so từng điểm ảnh.
PDF thì không đổi, PDFium vẽ thẳng. Trang nào khác thì khoanh vùng khác, ghi ở bao-cao.html kèm hai hình cạnh nhau để người duyệt xem.
Kết quả: hinh.json. Mã 1 khi có trang thiếu, thừa, đổi khổ hoặc khác hình, trừ những tệp mà known.json ghi là lỗi đã biết; và khi một tệp phải có bản đã sửa
mà không có: mất sau lần lưu, hoặc vòng thử của nó hỏng. Mẫu chỉ mở, không sửa thì được đếm riêng. Chỉ so một phần bằng --only thì mã là 3, trừ khi --rest nói
phần còn lại được so ở đâu.
"""
import argparse
import io
import json
import re
import subprocess
import sys
import tempfile
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "m0")]
import edit  # noqa: E402
import ledger  # noqa: E402

FAR = 60           # hai điểm ảnh lệch hơn ngần này trên 255 thì tính là khác
ENOUGH = 3         # số điểm khác tối thiểu trong một ô 12x12 để ô đó được khoanh
CELL = 12
ONE = threading.Lock()                                                # PDFium không chạy được trong hai luồng cùng lúc


def with_office(program):
    # Tính lại công thức lúc mở, để số trên giấy là số của công thức chứ không phải số lưu sẵn
    settings = ('<?xml version="1.0" encoding="UTF-8"?><oor:items xmlns:oor="http://openoffice.org/2001/registry"><item oor:path="/org.openoffice.Office.Calc/Formula/Load">'
                '<prop oor:name="OOXMLRecalcMode" oor:op="fuse"><value>0</value></prop></item></oor:items>')

    def convert(sources, out):
        with tempfile.TemporaryDirectory() as home:
            (Path(home) / "user").mkdir()
            (Path(home) / "user" / "registrymodifications.xcu").write_text(settings, encoding="utf-8")
            r = subprocess.run([program, "--headless", "--norestore", f"-env:UserInstallation={Path(home).as_uri()}", "--convert-to", "pdf", "--outdir", str(out), *map(str, sources)],
                               capture_output=True, text=True, timeout=120 + 60 * len(sources))
        return (r.stderr or r.stdout).strip()[-200:]
    return convert


def without_results(data):
    """Bảng tính bỏ kết quả lưu sẵn của công thức. Bộ chuyển của ứng dụng chỉ tính những ô chưa có kết quả, nên làm vậy thì cả hai bản đều được tính lại."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as a, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as b:
        for n in a.namelist():
            part = a.read(n)
            if n.startswith("xl/worksheets/sheet"):
                part = re.sub(rb"(<f\b[^>]*(?:/>|>[^<]*</f>))\s*<v>[^<]*</v>", rb"\1", part)
            b.writestr(n, part)
    return out.getvalue()


def with_app(app):
    import convert_smoke

    def convert(sources, out):
        said = ""
        for s in sources:
            code, _, why = convert_smoke.convert(Path(app).resolve(), s.resolve(), (out / f"{s.stem}.pdf").resolve(), out.resolve(), 300)
            said = said if code == 0 else f"x2t trả mã {code} {why}"
        return said
    return convert


def with_wps():
    one_at_a_time = threading.Lock()

    def convert(sources, out):
        with one_at_a_time, tempfile.TemporaryDirectory() as home:
            ask, told = Path(home) / "hoi.json", Path(home) / "tra-loi.json"
            ask.write_text(json.dumps([[str(s.resolve()), str((out / f"{s.stem}.pdf").resolve())] for s in sources]), encoding="utf-8")
            try:
                r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(HERE / "wps_pdf.ps1"), "-List", str(ask), "-Out", str(told)],
                                   capture_output=True, text=True, errors="replace", timeout=300)
            except subprocess.TimeoutExpired:
                for pid in (told.with_name(told.name + ".pid").read_text().split() if told.with_name(told.name + ".pid").is_file() else ()):
                    subprocess.run(["taskkill", "/F", "/PID", pid], capture_output=True)     # chỉ tiến trình do script này mở
                return "WPS không trả lời trong 300 giây"
            if not told.is_file():
                return (r.stderr or r.stdout).strip()[-300:]
            return "; ".join(filter(None, json.loads(told.read_text(encoding="utf-8"))["files"].values()))
    return convert


def open_pdf(path, password=""):
    import pypdfium2
    doc = pypdfium2.PdfDocument(str(path), password=password or None)
    doc.init_forms()
    return doc


def draw(doc, number, dpi):
    page = doc[number]
    try:
        return tuple(round(v) for v in page.get_size()), page.render(scale=dpi / 72).to_pil().convert("RGB")
    finally:
        page.close()


def draw_page(path, number, dpi):
    """Hình của một trang. Tệp không có trang đó thì là tờ trắng gạch chéo."""
    from PIL import Image, ImageDraw
    with ONE:
        doc = open_pdf(path)
        try:
            if number <= len(doc):
                return draw(doc, number - 1, dpi)[1]
            w, h = doc[0].get_size() if len(doc) else (595, 842)     # không có trang này: tờ trắng cùng khổ, có gạch chéo
            blank = Image.new("RGB", (round(w * dpi / 72), round(h * dpi / 72)), "white")
            pen = ImageDraw.Draw(blank)
            pen.line([(0, 0), blank.size], fill=(220, 30, 30), width=3)
            pen.line([(0, blank.height), (blank.width, 0)], fill=(220, 30, 30), width=3)
            return blank
        finally:
            doc.close()


def areas(a, b, hide=()):
    """Những vùng khác nhau của hai hình cùng cỡ: [(trái, trên, phải, dưới)] theo điểm ảnh. hide: vùng không so."""
    import numpy
    x, y = (numpy.asarray(i, dtype=numpy.int16) for i in (a, b))
    far = numpy.abs(x - y).max(axis=2) > FAR
    for l, t, r, d in hide:
        far[max(0, int(t)):int(d) + 1, max(0, int(l)):int(r) + 1] = False
    # Nét chữ lệch dưới một điểm ảnh không tính: chỗ khác phải khác cả khi cho một trong hai hình xê dịch một điểm
    if far.any():
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            far &= numpy.abs(x - numpy.roll(y, (dy, dx), (0, 1))).max(axis=2) > FAR
    h, w = far.shape
    rows, cols = -(-h // CELL), -(-w // CELL)
    grid = numpy.add.reduceat(numpy.add.reduceat(far, range(0, h, CELL), axis=0, dtype=int), range(0, w, CELL), axis=1) >= ENOUGH
    out, seen = [], numpy.zeros_like(grid)
    for r in range(rows):
        for c in range(cols):
            if not grid[r, c] or seen[r, c]:
                continue
            stack, box = [(r, c)], [c, r, c, r]
            seen[r, c] = True
            while stack:                                              # gộp các ô kề nhau, cho phép cách một ô
                i, j = stack.pop()
                box = [min(box[0], j), min(box[1], i), max(box[2], j), max(box[3], i)]
                for p in range(max(0, i - 2), min(rows, i + 3)):
                    for q in range(max(0, j - 2), min(cols, j + 3)):
                        if grid[p, q] and not seen[p, q]:
                            seen[p, q] = True
                            stack.append((p, q))
            out.append((box[0] * CELL, box[1] * CELL, min(w, (box[2] + 1) * CELL), min(h, (box[3] + 1) * CELL)))
    return out


def compare(want, got, dpi=150, hide=None, password=""):
    """[(trang, chuyện gì, vùng)] và hình của các trang khác. hide: {trang: [vùng theo điểm in]}"""
    found, shown = [], []
    with ONE:
        a, b = open_pdf(want, password), open_pdf(got, password)
    try:
        if len(a) != len(b):
            found.append((0, f"cần {len(a)} trang, thấy {len(b)}", []))
        for i in range(1, min(len(a), len(b)) + 1):                   # từng trang một: vài trăm trang cùng nằm trong bộ nhớ thì quá lớn
            with ONE:
                (size, x), (size2, y) = draw(a, i - 1, dpi), draw(b, i - 1, dpi)
            if size != size2:
                found.append((i, f"khổ trang {size[0]}x{size[1]} thành {size2[0]}x{size2[1]} điểm", []))
                boxes = []
            elif x.tobytes() == y.tobytes():
                continue
            else:
                boxes = areas(x, y, [[v * dpi / 72 for v in box] for box in (hide or {}).get(i, [])])
                if not boxes:
                    continue
                found.append((i, f"khác ở {len(boxes)} vùng", [[round(v * 72 / dpi) for v in box] for box in boxes]))
            if len(shown) < 6:
                shown.append((i, x, y, boxes))
    finally:
        with ONE:
            a.close()
            b.close()
    return found, shown


def words(page):
    """[(chữ, trái, trên, phải, dưới)] của một trang theo thứ tự trong PDF, tính bằng điểm từ góc trên bên trái."""
    text, high, out, open_ = page.get_textpage(), page.get_height(), [], False
    for i in range(text.count_chars()):
        c = text.get_text_range(i, 1)
        if not c or not c.strip():
            open_ = False
            continue
        left, bottom, right, top = text.get_charbox(i)
        box = (left, high - top, right, high - bottom)
        last = out[-1] if open_ else None
        if last and abs(last[4] - box[3]) < 4 and -1 < box[0] - last[3] < 1.5:
            last[0] += c
            last[2], last[3], last[4] = min(last[2], box[1]), box[2], max(last[4], box[3])
        else:
            out.append([c, *box])
        open_ = True
    text.close()
    return [tuple(w) for w in out]


def look(path, password=""):
    """Từng trang: khổ, chữ, khung từng hình, số nét vẽ."""
    import pypdfium2.raw as raw
    pages = []
    with ONE:
        doc = open_pdf(path, password)
        try:
            for number in range(len(doc)):
                page = doc[number]
                high, images, strokes = page.get_height(), [], 0
                for o in page.get_objects(max_depth=6):
                    if o.type == raw.FPDF_PAGEOBJ_IMAGE:
                        left, bottom, right, top = o.get_bounds() if hasattr(o, "get_bounds") else o.get_pos()
                        images.append((left, high - top, right, high - bottom))
                    elif o.type == raw.FPDF_PAGEOBJ_PATH:
                        strokes += raw.FPDFPath_CountSegments(o)
                pages.append({"size": tuple(round(v) for v in page.get_size()), "words": words(page), "images": sorted(images, key=lambda b: (round(b[1]), b[0])), "strokes": strokes})
                page.close()
        finally:
            doc.close()
    return pages


def compare_words(want, got, across, down):
    """So hai bản PDF do cùng một trình ngoài vẽ: [(trang, chuyện gì, vùng)]. across, down: số điểm một chữ được phép xê dịch."""
    import difflib
    a, b, found = look(want), look(got), []
    if len(a) != len(b):
        found.append((0, f"cần {len(a)} trang, thấy {len(b)}", []))
    for i, (x, y) in enumerate(zip(a, b), 1):
        if x["size"] != y["size"]:
            found.append((i, f"khổ trang {x['size'][0]}x{x['size'][1]} thành {y['size'][0]}x{y['size'][1]} điểm", []))
    one, two = ([(w, i) for i, p in enumerate(pages, 1) for w in p["words"]] for pages in (a, b))
    pairs, lost, more = [], [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, [w[0] for w, _ in one], [w[0] for w, _ in two], autojunk=False).get_opcodes():
        if op == "equal":
            pairs += zip(one[i1:i2], two[j1:j2])
        elif "".join(w[0] for w, _ in one[i1:i2]) == "".join(w[0] for w, _ in two[j1:j2]):
            pairs += [(one[i1], two[j1])]                             # cùng chữ, chỉ cắt thành mẩu khác nhau
        else:
            lost += one[i1:i2]
            more += two[j1:j2]
    for name, group in (("mất", lost), ("thừa", more)):
        if group:
            found.append((group[0][1], f"{name} {len(group)} chữ: “{' '.join(w[0] for w, _ in group[:12])}”", [list(map(round, w[1:])) for w, i in group[:3]]))
    moved = [(p, q) for p, q in pairs if p[1] != q[1]]
    if moved:
        found.append((moved[0][0][1], f"{len(moved)} chữ sang trang khác, đầu tiên là “{moved[0][0][0][0]}”", []))
    stay = [(abs(p[0][1] - q[0][1]), abs(p[0][4] - q[0][4]), p) for p, q in pairs if p[1] == q[1]]
    for which, limit, name in ((0, across, "ngang"), (1, down, "dọc")):
        far = [s for s in stay if s[which] > limit]
        if far:
            most = max(far, key=lambda s: s[which])
            found.append((most[2][1], f"{len(far)} chữ lệch {name}, nhiều nhất {most[which]:.1f} điểm ở “{most[2][0][0]}”", [list(map(round, most[2][0][1:]))]))
    for i, (x, y) in enumerate(zip(a, b), 1):
        if len(x["images"]) != len(y["images"]):
            found.append((i, f"{len(x['images'])} hình thành {len(y['images'])}", []))
        else:
            far = [p for p, q in zip(x["images"], y["images"]) if max(abs(p[0] - q[0]), abs(p[2] - q[2])) > across + 1 or max(abs(p[1] - q[1]), abs(p[3] - q[3])) > down + 1]
            if far:
                found.append((i, f"{len(far)} hình lệch chỗ hoặc đổi cỡ", [list(map(round, far[0]))]))
        # Viền kép thành viền đơn, mất nền, mất đường kẻ: số nét giảm hẳn. Một hai nét khác nhau là do cách nối nét
        if abs(x["strokes"] - y["strokes"]) > max(4, 0.12 * max(x["strokes"], y["strokes"])):
            found.append((i, f"{x['strokes']} nét vẽ thành {y['strokes']}", []))
    return found


def pages_of(path):
    with ONE:
        doc = open_pdf(path)
        try:
            return len(doc)
        finally:
            doc.close()


def pictured(found, counts, limit=6):
    """Những trang cần chụp để người duyệt xem: trang có chỗ khác trước, và khi số trang khác nhau thì cả trang cuối của từng bản."""
    pages = sorted({p for p, _, _ in found if p})[:limit - 2 if counts[0] != counts[1] else limit]
    return sorted({*pages, *(counts if counts[0] != counts[1] else ())}) or [1]


def boxes_on(found, page, dpi):
    """Khung của từng chỗ khác trên một trang, đổi từ điểm in ra điểm ảnh."""
    return [[v * dpi / 72 for v in box] for number, _, boxes in found if number == page for box in boxes]


def covered(pdf, answer, times):
    """Chỗ không so trong PDF: {trang: [vùng]}. Gồm chữ mà thao tác sửa thêm vào, và ô điền cùng biểu tượng ghi chú, là những thứ mỗi trình đọc tự vẽ theo
    kiểu của mình. Giá trị của chúng do features.py so."""
    import pypdf
    out, step = {}, answer["edit"]
    r = pypdf.PdfReader(str(pdf), strict=False)
    if r.is_encrypted:
        return out                                                    # các mẫu có mật khẩu không có ô điền
    for i, page in enumerate(r.pages, 1):
        top = float(page.mediabox.top)
        for a in page.get("/Annots", None) or []:
            a = a.get_object()
            if a.get("/Subtype") in ("/Widget", "/Text"):
                x0, y0, x1, y1 = (float(v) for v in a["/Rect"])
                out.setdefault(i, []).append((x0 - 2, top - y1 - 2, x1 + 2, top - y0 + 2))
    for _ in range(times):
        if step and "page" in step:
            x, y = step["at"]
            out.setdefault(step["page"], []).append((x - 6, y - 12, x + 350, y + 40))
        step = step.get("then") if step else None
    return out


def report(rows, out, renderer):
    body = []
    for r in rows:
        if not r["found"]:
            continue
        body.append(f"<h2>{escape(r['id'])} · {escape(r['file'])}</h2><ul>" + "".join(f"<li>{'Trang ' + str(p) + ': ' if p else ''}{escape(what)}</li>" for p, what, _ in r["found"][:12]) + "</ul>")
        body += [f'<figure><figcaption>Trang {p}: chuẩn bên trái, tệp ứng dụng lưu bên phải</figcaption><img src="{n}-chuan.png"><img src="{n}-luu.png"></figure>' for p, n in r["images"]]
    good = sum(not r["found"] for r in rows)
    (out / "bao-cao.html").write_text(f'''<!doctype html><html lang="vi"><meta charset="utf-8"><title>So hình trang</title><style>body{{font:15px/1.5 system-ui;margin:2rem auto;max-width:1100px;padding:0 1rem}}
figure{{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:1rem 0}}figcaption{{grid-column:1/-1;color:#555}}img{{width:100%;border:1px solid #bbb}}</style>
<h1>So hình trang trước và sau khi lưu</h1><p>Bộ vẽ: {escape(renderer)}. {good}/{len(rows)} tệp giống hệt. Vùng khác được khoanh đỏ.</p>{"".join(body)}</html>''', encoding="utf-8", newline="\n")


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("samples", type=Path)
    ap.add_argument("done", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--with", dest="tool", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--rest", default="", help="phần không nằm trong --only được so ở đâu")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--dpi", type=int, default=150)              # thấp hơn thì dấu ngã, dấu nặng của cỡ chữ 12 chỉ còn một hai điểm ảnh
    a = ap.parse_args(argv)
    kind, _, where = a.tool.partition("=")
    convert = with_office(where or "soffice") if kind == "soffice" else with_wps() if kind == "wps" else with_app(where)
    other = kind != "app"                                             # bộ vẽ không chung mã nguồn với ứng dụng: so theo chữ và vị trí
    only = [k for k in a.only.split(",") if k]
    listed = {e["id"]: e for e in json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))["files"]}
    results = json.loads((a.done / "ket-qua.json").read_text(encoding="utf-8"))
    known = json.loads((HERE / "known.json").read_text(encoding="utf-8"))
    a.out.mkdir(parents=True, exist_ok=True)
    work, lost, still, rest = [], [], [], []
    plan, by_id = {f["id"]: f for f in ledger.plan(a.samples)["files"]}, {r["id"]: r for r in results}
    for key, f in plan.items():
        if only and not any(key.startswith(k) for k in only):
            rest.append(key)
            continue
        r = by_id.get(key)
        saved, times = a.done / "tep" / f["file"], sum("diffs" in x for x in r["rounds"]) if r else 0
        if not f["edits"]:
            still.append(key)
        elif not r:
            lost.append((key, f["file"], "vòng thử không chạy tệp này"))
        elif any("error" in x for x in r["rounds"]) or not times:
            lost.append((key, f["file"], "vòng thử hỏng nên không có bản để so"))
        elif not saved.is_file():
            lost.append((key, f["file"], "tệp lưu ra không còn"))
        else:
            work.append((listed[key], saved, times))

    def one(job):
        entry, saved, times = job
        answer = json.loads((a.samples / f"{entry['id']}.json").read_text(encoding="utf-8"))
        folder = a.out / entry["id"]
        folder.mkdir(exist_ok=True)
        row = {"id": entry["id"], "file": entry["file"], "found": [], "images": []}
        try:
            hide, password = {}, ""
            if entry["kind"] == "pdf":
                want, got, password = a.samples / entry["file"], saved, answer["keep"].get("password", {}).get("open", "")
                hide = covered(want, answer, times)
            else:
                src, new = folder / f"chuan.{entry['kind']}", folder / f"luu.{entry['kind']}"
                tidy = without_results if entry["kind"] == "xlsx" and kind == "app" else bytes
                src.write_bytes(tidy(edit.apply((a.samples / entry["file"]).read_bytes(), answer, times)))
                new.write_bytes(tidy(saved.read_bytes()))
                want, got = folder / "chuan.pdf", folder / "luu.pdf"
                for p in (want, got):
                    p.unlink(missing_ok=True)
                said = convert([src, new], folder)
                missing = [p.name for p in (want, got) if not p.is_file()]
                if missing:
                    raise RuntimeError(f"không đổi được {', '.join(missing)}: {said}")
            if other and entry["kind"] != "pdf":
                row["found"] = compare_words(want, got, *((3, 14) if entry["kind"] == "xlsx" else (1.5, 3)))
                row["pages"] = [pages_of(want), pages_of(got)]
                shown = [(p, *(draw_page(f, p, a.dpi) for f in (want, got)), boxes_on(row["found"], p, a.dpi)) for p in pictured(row["found"], row["pages"])] if row["found"] else []
            else:
                row["found"], shown = compare(want, got, a.dpi, hide, password)
                if kind == "app" and entry["kind"] != "pdf":
                    row["pages"] = [pages_of(want), pages_of(got)]
                    have = {p for p, *_ in shown}
                    shown += [(p, *(draw_page(f, p, a.dpi) for f in (want, got)), []) for p in (row["pages"] if row["pages"][0] != row["pages"][1] else ()) if p not in have]
            from PIL import ImageDraw
            for page, x, y, boxes in shown:
                for name, image in (("chuan", x), ("luu", y)):
                    pen = ImageDraw.Draw(image)
                    for box in boxes:
                        pen.rectangle(box, outline=(220, 30, 30), width=2)
                    image.save(a.out / f"{entry['id']}-{page}-{name}.png")
                row["images"].append((page, f"{entry['id']}-{page}"))
        except Exception as e:                                        # một tệp hỏng không được làm mất kết quả của các tệp khác
            row["found"] = [(0, f"{type(e).__name__}: {str(e)[:300]}", [])]
        print(f"{('BIẾT' if entry['id'] in known else 'KHÁC') if row['found'] else 'ĐẠT ':<5} {entry['id']} {entry['file']}" + "".join(f"\n        {'trang ' + str(p) + ': ' if p else ''}{what} {boxes[:3] if boxes else ''}" for p, what, boxes in row["found"][:4]), flush=True)
        return row
    with ThreadPoolExecutor(a.jobs) as pool:
        rows = list(pool.map(one, work))
    for key, file, why in lost:                                       # phải có bản để so mà không có: mất tệp cũng là một kiểu khác
        print(f"KHÁC  {key} {file}\n        {why}")
        rows.append({"id": key, "file": file, "found": [(0, why, [])], "images": []})
    (a.out / "hinh.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    report(rows, a.out, {"soffice": "LibreOffice", "wps": "WPS Office"}.get(kind, "bộ chuyển của ứng dụng"))
    kinds = {}
    for r in rows:
        x = kinds.setdefault(listed[r["id"]]["kind"] + (" phụ" if listed[r["id"]].get("set") else ""), [0, 0])
        x[0] += not r["found"]
        x[1] += 1
    print(f"{sum(not r['found'] for r in rows)}/{len(rows)} tệp vẽ ra giống hệt" + (": " + ", ".join(f"{k.upper()} {x}/{n}" for k, (x, n) in sorted(kinds.items())) if kinds else ""))
    if still:
        print(f"{len(still)} mẫu chỉ mở, không sửa, nên không có bản nào để so: {', '.join(still)}")
    if rest:
        print(f"{len(rest)} mẫu không so ở đây" + (f", {a.rest}" if a.rest else "") + f": {', '.join(rest)}")
    if any(r["found"] and r["id"] not in known for r in rows):
        return 1
    return 3 if not rows or (rest and not a.rest) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
