# SPDX-License-Identifier: AGPL-3.0-only
"""Dựng toàn bộ hình thương hiệu RaiivbovvOffice từ một nguồn duy nhất.

    python tools/brand/render_brand.py --fonts <thư mục opensans> [--browser <msedge|chrome>]

Ghi SVG gốc vào brand/svg và mọi tệp thay thế vào brand/files, đúng đường dẫn mà
mã nguồn gốc dùng. Kết quả được lưu trong kho nên máy build không cần chạy lại.
Cần Pillow và một trình duyệt Chromium (dùng để vẽ SVG ra PNG).
"""
import argparse
import html
import io
import math
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from glyphs import Font, text_path  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SVG = ROOT / "brand" / "svg"
FILES = ROOT / "brand" / "files"

GREEN = "#0B5A4C"       # nền trang giấy
DEEP = "#09483E"
MINT = "#C7F5B8"
ORANGE = "#FFB94D"
INK = "#12332D"
PAPER = "#EAF6F2"

LIGHT = dict(page=GREEN, letter=MINT, fold=ORANGE)     # đặt trên nền sáng
DARK = dict(page=MINT, letter=DEEP, fold=ORANGE)       # đặt trên nền tối

PAGE = "M64 12H150L220 82V216A28 28 0 0 1 192 244H64A28 28 0 0 1 36 216V40A28 28 0 0 1 64 12Z"
FOLD = "M150 12L220 82H172A22 22 0 0 1 150 60Z"
# Chữ R vẽ trên lưới 48, đưa về giữa trang giấy
LETTER = "M13 11h13c12 0 14 14 5 18l6 8h-9l-8-12h6c5 0 5-7 0-7H13zM13 22h7v15h-7z"
ICO_SIZES = [16, 20, 24, 28, 30, 32, 36, 40, 48, 56, 60, 64, 72, 80, 96, 256]
HEADER = '<!-- SPDX-License-Identifier: AGPL-3.0-only · RaiivbovvOffice -->'


def mark(colors, x=0.0, y=0.0, size=256.0, letter=4.9, letter_y=94.0):
    k = size / 256
    lx = 128 - 25.0 * letter            # tâm chữ R nằm ở x = 25 trên lưới 48
    return (f'<g transform="translate({x:g} {y:g}) scale({k:g})">'
            f'<path fill="{colors["page"]}" d="{PAGE}"/>'
            f'<path fill="{colors["fold"]}" d="{FOLD}"/>'
            f'<path fill="{colors["letter"]}" fill-rule="evenodd" '
            f'transform="translate({lx:g} {letter_y - 11 * letter:g}) scale({letter:g})" d="{LETTER}"/></g>')


def svg(w, h, body, vb=None, size=None):
    sw, sh = size or (f"{w:g}", f"{h:g}")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{sw}" height="{sh}" '
            f'viewBox="{vb or f"0 0 {w:g} {h:g}"}">{HEADER}{body}</svg>\n')


def wordmark(fonts, x, baseline, size, strong, soft):
    a, x1 = text_path(fonts["semibold"], "Raiivbovv", x, baseline, size)
    b, x2 = text_path(fonts["light"], "Office", x1, baseline, size)
    return f'<path fill="{strong}" d="{a}"/><path fill="{soft}" d="{b}"/>', x2


def lockup(fonts, height, colors, strong, soft, pad=0.0, text_scale=0.62):
    """Biểu tượng đứng trước tên; trả về (thân SVG, bề rộng)."""
    m = height - 2 * pad
    body = mark(colors, pad - m * 0.10, pad, m)
    size = height * text_scale
    words, x2 = wordmark(fonts, pad + m * 0.92, height / 2 + size * 0.36, size, strong, soft)
    return body + words, x2 + pad


def wizard(fonts, colors, back, strong, soft, line):
    w, h = 164, 314
    words, x2 = wordmark(fonts, 0, 0, 16.5, strong, soft)
    body = f'<rect width="{w}" height="{h}" fill="{back}"/>'
    # Các dòng kẻ gợi trang giấy, nhạt dần xuống dưới
    for i, y in enumerate(range(196, 300, 15)):
        body += f'<rect x="24" y="{y}" width="{116 - (i % 3) * 22}" height="4" rx="2" fill="{line}" opacity="{max(0.15, 0.75 - i * 0.1):.2f}"/>'
    body += mark(colors, 34, 40, 96)
    body += f'<g transform="translate({(w - x2) / 2:.2f} 166)">{words}</g>'
    return svg(w, h, body)


class Renderer:
    """Gom mọi hình vào một lần chụp để chỉ mở trình duyệt một lần."""

    def __init__(self, browser):
        self.browser, self.jobs = browser, []

    def add(self, source, w, h, done):
        self.jobs.append((source, w, h, done))

    def run(self):
        width, x, y, row, places = 2048, 0, 0, 0, []
        for s, w, h, done in sorted(self.jobs, key=lambda j: -j[2]):
            if x + w > width:
                x, y, row = 0, y + row + 4, 0
            places.append((s, w, h, done, x, y))
            x, row = x + w + 4, max(row, h)
        height = y + row
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            tags = []
            for i, (s, w, h, _, px, py) in enumerate(places):
                (tmp / f"{i}.svg").write_text(s, encoding="utf-8")
                tags.append(f'<img src="{i}.svg" style="left:{px}px;top:{py}px;width:{w}px;height:{h}px">')
            (tmp / "all.html").write_text(
                "<!doctype html><meta charset=utf-8><style>html,body{margin:0;background:transparent}"
                "img{position:absolute;display:block}</style>" + "".join(tags), encoding="utf-8")
            shot = tmp / "all.png"
            subprocess.run([self.browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                            "--disable-sync", "--disable-features=msImplicitSignin",
                            f"--user-data-dir={tmp / 'profile'}", "--force-device-scale-factor=1",
                            "--default-background-color=00000000", f"--window-size={width},{height}",
                            "--virtual-time-budget=4000", f"--screenshot={shot}", (tmp / "all.html").as_uri()],
                           check=True, capture_output=True, timeout=90)
            sheet = Image.open(io.BytesIO(shot.read_bytes())).convert("RGBA")
        if sheet.size[0] < width or sheet.size[1] < height:
            raise SystemExit(f"screenshot is {sheet.size}, needed {(width, height)}")
        for s, w, h, done, px, py in places:
            im = sheet.crop((px, py, px + w, py + h))
            if im.getextrema()[3][1] == 0:
                raise SystemExit(f"an image rendered empty ({w}x{h})")
            done(im)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fonts", required=True, type=Path)
    ap.add_argument("--browser", default=r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
    a = ap.parse_args()
    fonts = {"semibold": Font(a.fonts / "OpenSans-Semibold.ttf"), "light": Font(a.fonts / "OpenSans-Regular.ttf")}
    r = Renderer(a.browser)

    def png(rel):
        def done(im):
            p = FILES / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            im.save(p, optimize=True)
        return done

    def ico(source_for, rels):
        got = {}

        def add(size):
            def done(im):
                got[size] = im
                if len(got) == len(ICO_SIZES):
                    big = got[256]
                    for rel in rels:
                        p = FILES / rel
                        p.parent.mkdir(parents=True, exist_ok=True)
                        big.save(p, format="ICO", sizes=[(s, s) for s in ICO_SIZES],
                                 append_images=[got[s] for s in ICO_SIZES if s != 256])
            r.add(source_for(size), size, size, done)
        for s in ICO_SIZES:
            add(s)

    app = svg(256, 256, mark(LIGHT))
    app_dark = svg(256, 256, mark(DARK))
    small = svg(256, 256, mark(LIGHT, letter=5.9, letter_y=78))          # chữ to hơn cho cỡ nhỏ
    write(SVG / "app-icon.svg", app)
    write(SVG / "app-icon-dark.svg", app_dark)
    write(SVG / "app-icon-small.svg", small)

    cross = ('<circle cx="190" cy="190" r="62" fill="#fff"/><circle cx="190" cy="190" r="54" fill="#D93636"/>'
             '<path d="M168 168L212 212M212 168L168 212" stroke="#fff" stroke-width="15" stroke-linecap="round"/>')
    desk = "desktop-apps/win-linux"
    pick = lambda s: small if s <= 32 else app  # noqa: E731
    ico(pick, [f"{desk}/res/icons/desktopeditors-eo.ico", f"{desk}/res/icons/desktopeditors.ico",
               f"{desk}/extras/projicons/res/icons/desktopeditors.ico", f"{desk}/extras/projicons/res/icons/menu.ico",
               f"{desk}/extras/update-daemon/res/icons/desktopeditors.ico"])
    ico(lambda s: svg(256, 256, mark(LIGHT) + cross), [f"{desk}/extras/projicons/res/icons/uninstall.ico"])

    # Nút chính trên thanh thẻ và hộp thoại
    for name, colors in (("app-icon-eo", LIGHT), ("app-icon-eo-dark", DARK)):
        write(FILES / f"{desk}/res/icons/{name}.svg",
              svg(24, 24, mark(colors, letter=5.9, letter_y=78), vb="0 0 256 256"))
    # Trang Giới thiệu của trang chủ
    for name, colors in (("idx-logo-light-eo", LIGHT), ("idx-logo-dark-eo", DARK)):
        write(FILES / f"desktop-apps/common/loginpage/res/img/{name}.svg",
              svg(24, 24, mark(colors, letter=5.9, letter_y=78), vb="0 0 256 256"))

    # Logo có chữ trên khung cửa sổ, cao 20 px
    for theme, colors, strong, soft in (("light", LIGHT, INK, INK), ("dark", DARK, "#F2FBF8", "#D3E6E0")):
        body, w = lockup(fonts, 20, colors, strong, soft)
        w = math.ceil(w)
        source = svg(w, 20, body)
        write(FILES / f"{desk}/res/icons/logo-{theme}-eo.svg", source)
        for scale, suffix in ((1, ""), (1.25, "@1.25x"), (1.5, "@1.5x"), (1.75, "@1.75x")):
            r.add(source, round(w * scale), round(20 * scale), png(f"{desk}/res/icons/logo-{theme}-eo{suffix}.png"))

    # Các trình soạn thảo: màn hình chờ, trang nhúng, mục Giới thiệu
    theme_dir = "web-apps/theme/raiivbovv/assets/img"
    for name, colors, strong, soft in (("dark-logo_s", LIGHT, INK, INK), ("eo_logo_light", LIGHT, INK, INK),
                                       ("header-logo_s", DARK, "#FFFFFF", "#DCEBE6"), ("eo_logo_dark", DARK, "#FFFFFF", "#DCEBE6")):
        body, w = lockup(fonts, 49, colors, strong, soft, pad=2)
        write(FILES / f"{theme_dir}/header/{name}.svg", svg(math.ceil(w), 49, body, size=("100%", "100%")))
    body, w = lockup(fonts, 49, DARK, "#FFFFFF", "#DCEBE6", pad=2)
    write(FILES / f"{theme_dir}/embed/logo.svg", svg(math.ceil(w), 49, body, size=("100%", "100%")))
    for name, colors, strong, soft in (("logo", LIGHT, INK, INK), ("logo-dark", DARK, "#FFFFFF", "#DCEBE6")):
        body, w = lockup(fonts, 125, colors, strong, soft, pad=6, text_scale=0.52)
        source = svg(math.ceil(w), 125, body, size=("100%", "100%"))
        write(FILES / f"{theme_dir}/about/{name}.svg", source)
        write(SVG / f"wordmark-{'light' if name == 'logo' else 'dark'}.svg", svg(math.ceil(w), 125, body))

    # Màn hình khởi động (500 x 250)
    words, x2 = wordmark(fonts, 0, 0, 38, INK, INK)
    splash = (f'<rect width="500" height="250" fill="#fff"/><rect y="244" width="500" height="6" fill="{GREEN}"/>'
              + mark(LIGHT, 36, 69, 112) + f'<g transform="translate(158 139)">{words}</g>')
    write(FILES / f"{desk}/res/icons/splash-eo.svg", svg(500, 250, splash))

    # Trình cài đặt
    light = wizard(fonts, LIGHT, PAPER, INK, INK, GREEN)
    dark = wizard(fonts, DARK, "#12241F", "#F2FBF8", "#D3E6E0", MINT)
    write(SVG / "wizard-light.svg", light)
    write(SVG / "wizard-dark.svg", dark)
    inno = "desktop-apps/package/inno/res"
    for variant, source, square in (("Light", light, app), ("Dark", dark, app_dark)):
        for w, h in ((416, 797), (366, 700), (315, 604), (290, 556), (240, 459), (202, 386), (164, 314)):
            stretched = source.replace(f'width="164" height="314" viewBox', f'width="{w}" height="{h}" preserveAspectRatio="none" viewBox', 1)
            r.add(stretched, w, h, png(f"{inno}/WizImage-{variant}-{w}x{h}.png"))
        for s in (147, 129, 112, 103, 85, 71, 58):
            r.add(square, s, s, png(f"{inno}/WizSmallImage-{variant}-{s}x{s}.png"))

    r.run()
    print(f"{sum(1 for p in FILES.rglob('*') if p.is_file())} files in {html.escape(str(FILES))}")


if __name__ == "__main__":
    main()
