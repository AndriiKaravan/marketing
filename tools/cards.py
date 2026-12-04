"""Brand cards for Karavan Studio posts: HTML/CSS rendered to PNG by headless Chrome.

Style follows the CommandVibe redesign (light glass, pastel blobs).
CLI: python3 tools/cards.py content/<post>/cards.json
"""
from __future__ import annotations

import html
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
LOGO = ROOT / 'assets' / 'k_icon.png'
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'

BACKGROUND = '#F4F6FA'
BLOBS = ('#F6B8D4', '#B7DDF5', '#FBD98B')
ACCENT = '#4B39C9'
# Same studio layout everywhere; colours follow the product so each app is recognisable (owner, 01.12).
PALETTES = {
    'karavan': {'background': BACKGROUND, 'blobs': BLOBS, 'accent': ACCENT},
    'commandvibe': {'background': BACKGROUND, 'blobs': BLOBS, 'accent': ACCENT},
    'duval': {'background': '#FBF6EC', 'blobs': ('#F6C77D', '#F3DFB0', '#E8B25A'), 'accent': '#D9822B'},
    'medvibe': {'background': '#EEF8F6', 'blobs': ('#9FE3D6', '#C8EEE6', '#7FD1C4'), 'accent': '#2FA89A'},
}
TEXT = '#131B2E'
TEXT_SECONDARY = '#475169'
FONT = "-apple-system, 'SF Pro Display', 'Helvetica Neue', Arial, sans-serif"

# Average glyph width of the bold display font relative to its size;
# Cyrillic runs a little wider than Latin, so this errs on the safe side.
_CHAR_WIDTH = 0.58


def fit_font_size(text: str, max_px: int, min_px: int, box_w: int, lines: int) -> int:
    """Largest font size from [min_px, max_px] at which [text] wraps into [lines] lines."""
    for px in range(max_px, min_px - 1, -2):
        if _wrapped_lines(text, px, box_w) <= lines:
            return px
    return min_px


def _wrapped_lines(text: str, px: int, box_w: int) -> int:
    chars_per_line = max(1, int(box_w / (px * _CHAR_WIDTH)))
    lines_overflow = 10 ** 6
    count, current = 1, 0
    for word in text.split():
        length = len(word)
        if length > chars_per_line:
            # A word wider than the box would overflow, so this size must not fit.
            return lines_overflow
        if current == 0:
            current = length
        elif current + 1 + length <= chars_per_line:
            current += 1 + length
        else:
            count += 1
            current = length
        count += max(0, math.ceil(current / chars_per_line) - 1)
        current = current if current <= chars_per_line else current % chars_per_line
    return count


def screen_box(shot_size: tuple[int, int], max_w: int, max_h: int) -> tuple[int, int]:
    """Size of the screenshot inside the phone frame, aspect ratio preserved."""
    w, h = shot_size
    scale = min(max_w / w, max_h / h)
    return round(w * scale), round(h * scale)


def _page(body: str, size: tuple[int, int], extra_css: str = '', palette: str = 'karavan') -> str:
    w, h = size
    colours = PALETTES[palette]
    b1, b2, b3 = colours['blobs']
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
html,body{{margin:0;width:{w}px;height:{h}px;overflow:hidden}}
body{{background:{colours['background']};font-family:{FONT};color:{TEXT};position:relative}}
.blob{{position:absolute;border-radius:50%;filter:blur(90px);opacity:.85}}
.b1{{background:{b1};width:{w*0.7:.0f}px;height:{w*0.7:.0f}px;left:-{w*0.2:.0f}px;top:-{w*0.15:.0f}px}}
.b2{{background:{b2};width:{w*0.75:.0f}px;height:{w*0.75:.0f}px;right:-{w*0.25:.0f}px;top:{h*0.3:.0f}px}}
.b3{{background:{b3};width:{w*0.55:.0f}px;height:{w*0.55:.0f}px;left:{w*0.1:.0f}px;bottom:-{w*0.25:.0f}px}}
.glass{{background:rgba(255,255,255,.55);backdrop-filter:blur(16px);border:1px solid rgba(255,255,255,.9);
border-radius:20px;box-shadow:0 2px 6px rgba(19,27,46,.06),0 24px 60px rgba(19,27,46,.12)}}
.brand{{display:flex;align-items:center;gap:14px;font-weight:700;font-size:28px;color:{TEXT}}}
.brand img{{width:48px;height:48px}}
.chip{{display:inline-block;padding:10px 22px;border-radius:999px;background:#E6E3FB;color:#2A1F7A;
font-weight:700;font-size:30px}}
{extra_css}
</style></head><body><div class="blob b1"></div><div class="blob b2"></div><div class="blob b3"></div>
{body}</body></html>"""


# Material «auto_awesome» (Apache 2.0) — the mark CommandVibe shows in its own rail.
_SPARKLE = ('M19 9l1.25-2.75L23 5l-2.75-1.25L19 1l-1.25 2.75L15 5l2.75 1.25L19 9zm-7.5.5L9 4 6.5 9.5 1 12'
            'l5.5 2.5L9 20l2.5-5.5L17 12l-5.5-2.5zM19 15l-1.25 2.75L15 19l2.75 1.25L19 23l1.25-2.75L23 19'
            'l-2.75-1.25L19 15z')


def _brand(brand: str = 'karavan') -> str:
    if brand == 'commandvibe':
        mark = (f'<span class="cvmark"><svg viewBox="0 0 24 24" width="28" height="28">'
                f'<path fill="#FFFFFF" d="{_SPARKLE}"/></svg></span>')
        return f'<div class="brand">{mark}CommandVibe</div>'
    return f'<div class="brand"><img src="{LOGO.as_uri()}">Karavan Studio</div>'


_BRAND_CSS = (f'.cvmark{{display:inline-flex;align-items:center;justify-content:center;width:48px;'
              f'height:48px;border-radius:12px;background:{TEXT}}}')


def quote_html(text: str, byline: str, size: tuple[int, int], palette: str = 'karavan') -> str:
    w, h = size
    pad = round(w * 0.08)
    font = fit_font_size(text, round(h * 0.12), round(h * 0.06), w - pad * 4, 4)
    by = f'<span class="by">{html.escape(byline)}</span>' if byline else ''
    body = f"""<div class="glass card">
<div class="quote">{html.escape(text)}</div>
<div class="foot">{_brand()}{by}</div></div>"""
    css = f""".card{{position:absolute;inset:{pad}px;padding:{pad}px;display:flex;flex-direction:column;
justify-content:space-between;box-sizing:border-box}}
.quote{{font-size:{font}px;font-weight:800;line-height:1.15;letter-spacing:-0.5px;text-wrap:balance}}
.foot{{display:flex;justify-content:space-between;align-items:center}}
.by{{color:{TEXT_SECONDARY};font-size:24px}}"""
    return _page(body, size, css, palette)


def end_card_html(name: str, icon: Path, size: tuple[int, int],
                  stores: str = 'Google Play · App Store', palette: str = 'karavan') -> str:
    """Closing frame of a Short: the real app icon helps people find the app in the store."""
    w, h = size
    pad = round(w * 0.08)
    side = round(w * 0.42)
    font = fit_font_size(name, round(w * 0.11), round(w * 0.06), w - pad * 4, 2)
    body = f"""<div class="glass card">
<div class="mid"><img class="icon" src="{Path(icon).resolve().as_uri()}">
<div class="name">{html.escape(name)}</div><div class="stores">{html.escape(stores)}</div></div>
<div class="foot">{_brand()}</div></div>"""
    css = f""".card{{position:absolute;inset:{pad}px;padding:{pad}px;display:flex;flex-direction:column;
justify-content:space-between;box-sizing:border-box}}
.mid{{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:{round(w * 0.04)}px}}
.icon{{width:{side}px;height:{side}px;border-radius:22%;object-fit:cover;
box-shadow:0 {round(w * 0.02)}px {round(w * 0.06)}px rgba(19,27,46,.22)}}
.name{{font-size:{font}px;font-weight:800;letter-spacing:-0.5px;text-align:center}}
.stores{{font-size:{round(w * 0.04)}px;color:{TEXT_SECONDARY}}}
.foot{{display:flex;justify-content:center}}"""
    return _page(body, size, css, palette)


def end_card(name: str, icon: Path, out: Path, size: tuple[int, int] = (1080, 1920),
             palette: str = 'karavan') -> Path:
    return render_html(end_card_html(name, icon, size, palette=palette), out, size)


def og_card_html(title: str, subtitle: str, icon: Path | None, palette: str = 'karavan') -> str:
    """Link preview 1200x630 for LinkedIn/Facebook/Telegram: headline left, app icon right."""
    w, h = 1200, 630
    mark = Path(icon).resolve().as_uri() if icon else LOGO.as_uri()
    font = fit_font_size(title, 84, 52, 640, 2)
    body = f"""<div class="glass card"><div class="text">
<div class="title">{html.escape(title)}</div><div class="sub">{html.escape(subtitle)}</div>
<div class="foot">{_brand()}</div></div><img class="mark" src="{mark}"></div>"""
    css = f""".card{{position:absolute;inset:40px;padding:56px;display:flex;align-items:center;
justify-content:space-between;box-sizing:border-box;gap:48px}}
.text{{display:flex;flex-direction:column;gap:22px;max-width:640px}}
.title{{font-size:{font}px;font-weight:800;line-height:1.08;letter-spacing:-0.5px}}
.sub{{font-size:34px;line-height:1.25;color:{TEXT_SECONDARY}}}
.foot{{margin-top:12px}}
.mark{{width:300px;height:300px;border-radius:22%;object-fit:cover;flex-shrink:0;
box-shadow:0 12px 36px rgba(19,27,46,.22)}}"""
    return _page(body, (w, h), css, palette)


def og_card(title: str, subtitle: str, out: Path, icon: Path | None = None,
            palette: str = 'karavan') -> Path:
    return render_html(og_card_html(title, subtitle, icon, palette), out, (1200, 630))


def flow_html(title: str, steps: list[str], size: tuple[int, int] = (1200, 627),
              palette: str = 'karavan') -> str:
    """A process as numbered glass steps joined by arrows: for technical posts."""
    w, h = size
    k = w / 1200
    accent = PALETTES[palette]['accent']
    boxes = []
    for i, step in enumerate(steps):
        if i:
            boxes.append('<div class="arrow">→</div>')
        boxes.append(f'<div class="glass step"><span class="n">{i + 1}</span>{html.escape(step)}</div>')
    body = (f'<div class="title">{html.escape(title)}</div><div class="row">{"".join(boxes)}</div>'
            f'<div class="foot">{_brand()}</div>')
    css = (f'.title{{position:absolute;left:{round(60*k)}px;right:{round(60*k)}px;top:{round(56*k)}px;'
           f'font-size:{round(52*k)}px;font-weight:800;letter-spacing:-0.5px;line-height:1.1}}'
           f'.row{{position:absolute;left:{round(50*k)}px;right:{round(50*k)}px;top:{round(200*k)}px;'
           f'height:{round(260*k)}px;display:flex;align-items:stretch;gap:{round(12*k)}px}}'
           f'.step{{flex:1;padding:{round(22*k)}px;font-size:{round(27*k)}px;font-weight:700;line-height:1.2;'
           f'display:flex;flex-direction:column;gap:{round(14*k)}px}}'
           f'.n{{flex-shrink:0;width:{round(44*k)}px;height:{round(44*k)}px;border-radius:50%;background:{accent};color:#fff;'
           f'display:flex;align-items:center;justify-content:center;font-size:{round(24*k)}px}}'
           f'.arrow{{align-self:center;font-size:{round(40*k)}px;color:{accent};font-weight:800}}'
           f'.foot{{position:absolute;left:{round(60*k)}px;bottom:{round(40*k)}px}}')
    return _page(body, size, css, palette)


def flow_card(title: str, steps: list[str], out: Path, size: tuple[int, int] = (1200, 627),
              palette: str = 'karavan') -> Path:
    return render_html(flow_html(title, steps, size, palette), out, size)


def _is_tablet(shot_size: tuple[int, int]) -> bool:
    return shot_size[0] / shot_size[1] > 0.6


def device_box(shot_size: tuple[int, int], size: tuple[int, int]) -> tuple[int, int, int, int]:
    """(top, screen width, screen height, bezel) of the device; leaves the bottom strip for the logo."""
    w, h = size
    k = w / 1080
    tablet = _is_tablet(shot_size)
    # The headline block is sized by width, so the device starts right under it on any canvas.
    top = round(380 * k)
    bezel = round(14 * k)
    sw, sh = screen_box(shot_size, round(w * (0.78 if tablet else 0.72)),
                        h - top - 2 * bezel - round(110 * k))
    return top, sw, sh, bezel


# Screenshots whose real status bar (time of shooting, Samsung/USB icons) and Android button bar
# are replaced by a clean bar, as in the Shorts (owner, 02.12): size -> (status bar, bottom bar to crop) px.
_STATUS_BARS = {(1080, 2340): (90, 0)}   # gesture navigation since 02.12: nothing to crop below
_CLEAN_CACHE = ROOT / '.cache' / 'clean'
_BOLD = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'


def clean_status_bar(shot: Path, out_dir: Path = _CLEAN_CACHE) -> Path:
    """A copy of a known phone screenshot with a clean «9:41» status bar and no button bar."""
    from PIL import ImageDraw, ImageFont
    shot = Path(shot)
    with Image.open(shot) as im:
        bars = _STATUS_BARS.get(im.size)
        if not bars:
            return shot
        status, nav = bars
        w, h = im.size
        image = im.convert('RGB').crop((0, 0, w, h - nav))
    background = image.getpixel((w // 2, status + 12))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, w, status - 1), fill=background)
    ink = (19, 27, 46)
    font = ImageFont.truetype(_BOLD, round(status * 0.44))
    draw.text((round(w * 0.07), status // 2), '9:41', font=font, fill=ink, anchor='lm')
    right, mid = w - round(w * 0.06), status // 2
    # battery
    draw.rounded_rectangle((right - 50, mid - 12, right - 6, mid + 12), radius=6, outline=ink, width=3)
    draw.rounded_rectangle((right - 45, mid - 7, right - 11, mid + 7), radius=3, fill=ink)
    draw.rectangle((right - 4, mid - 5, right, mid + 5), fill=ink)
    # wi-fi: three arcs
    cx = right - 80
    for r in (6, 13, 20):
        draw.arc((cx - r, mid + 8 - r, cx + r, mid + 8 + r), 225, 315, fill=ink, width=4)
    # signal bars
    base = right - 140
    for i, bar in enumerate((8, 13, 18, 24)):
        draw.rounded_rectangle((base + i * 9, mid + 12 - bar, base + i * 9 + 6, mid + 12), radius=2, fill=ink)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f'clean_{shot.name}'
    image.save(out)
    return out


def _keep_hyphenated_words(text: str) -> str:
    # «фото-завдання» must not split at the hyphen; U+2011 is a non-breaking hyphen.
    return re.sub(r'(?<=\w)-(?=\w)', '\u2011', text)


def phone_html(shot: Path, headline: str, size: tuple[int, int], product: str | None,
               brand: str = 'karavan', palette: str = 'karavan', align: str = 'left') -> str:
    w, h = size
    k = w / 1080  # every length below is designed at 1080 px wide and scaled
    shot = clean_status_bar(shot)
    with Image.open(shot) as im:
        shot_size = im.size
    tablet = _is_tablet(shot_size)
    top, sw, sh, bezel = device_box(shot_size, size)
    font = round(fit_font_size(headline, 76, 46, 940, 2) * k)
    outer, inner = round((36 if tablet else 56) * k), round((24 if tablet else 42) * k)
    headline = _keep_hyphenated_words(headline)
    chip = f'<span class="chip">{html.escape(product)}</span>' if product else ''
    body = f"""<div class="head">{chip}<div class="headline">{html.escape(headline)}</div></div>
<div class="phone"><img src="{shot.resolve().as_uri()}"></div>
<div class="logo">{_brand(brand)}</div>"""
    css = f"""{_BRAND_CSS}
.head{{position:absolute;left:{round(70*k)}px;right:{round(70*k)}px;top:{round(64*k)}px}}
.head{{text-align:{align}}}
.chip{{display:inline-block;transform:scale({k:.3f});transform-origin:{align} top}}
.headline{{margin-top:{round(22*k)}px;font-size:{font}px;font-weight:800;line-height:1.12;letter-spacing:-0.5px;text-wrap:balance}}
.phone{{position:absolute;left:50%;transform:translateX(-50%);top:{top}px;width:{sw}px;height:{sh}px;
padding:{bezel}px;background:#131B2E;border-radius:{outer}px;
box-shadow:0 4px 10px rgba(19,27,46,.15),0 {round(40*k)}px {round(90*k)}px rgba(19,27,46,.28)}}
.phone img{{width:{sw}px;height:{sh}px;border-radius:{inner}px;display:block;object-fit:contain;background:#fff}}
.logo{{position:absolute;right:{round(50*k)}px;bottom:{round(36*k)}px;transform:scale({0.8*k:.3f});transform-origin:right bottom}}"""
    return _page(body, size, css, palette)


def feature_graphic_html(tagline: str, shot: Path, brand: str = 'commandvibe') -> str:
    """Google Play feature graphic 1024×500: brand and tagline left, a phone cropped at the bottom right."""
    with Image.open(shot) as im:
        sw, sh = screen_box(im.size, 260, 2000)
    font = fit_font_size(tagline, 56, 34, 520, 2)
    body = f"""<div class="left"><div class="big">{_brand(brand)}</div>
<div class="tag">{html.escape(tagline)}</div></div>
<div class="phone"><img src="{shot.resolve().as_uri()}"></div>"""
    css = f"""{_BRAND_CSS}
.left{{position:absolute;left:64px;top:0;bottom:0;width:560px;display:flex;flex-direction:column;justify-content:center;gap:26px}}
.big .brand{{font-size:44px;gap:18px}}
.big .cvmark{{width:72px;height:72px;border-radius:18px}}
.big svg{{width:42px;height:42px}}
.tag{{font-size:{font}px;font-weight:800;line-height:1.12;letter-spacing:-0.5px;text-wrap:balance}}
.phone{{position:absolute;right:90px;top:70px;width:{sw}px;height:{sh}px;padding:10px;background:#131B2E;
border-radius:40px;transform:rotate(-6deg);box-shadow:0 30px 70px rgba(19,27,46,.3)}}
.phone img{{width:{sw}px;height:{sh}px;border-radius:30px;display:block}}"""
    return _page(body, (1024, 500), css)


def feature_graphic(tagline: str, shot: Path, out: Path, brand: str = 'commandvibe') -> Path:
    return render_html(feature_graphic_html(tagline, Path(shot), brand), out, (1024, 500))


def ad_landscape_html(headline: str, shot: Path, product: str, icon: Path, size: tuple[int, int],
                      palette: str = 'karavan', shot_size: tuple[int, int] | None = None) -> str:
    """Google Ads landscape image 1.91:1: icon, name and headline left, phone cropped at the bottom right."""
    w, h = size
    k = w / 1200
    if shot_size is None:
        with Image.open(shot) as im:
            shot_size = im.size
    sw, sh = screen_box(shot_size, round(300 * k), 10 ** 6)
    font = round(fit_font_size(headline, 64, 40, 620, 3) * k)
    body = f"""<div class="left"><div class="prod"><img class="icon" src="{Path(icon).resolve().as_uri()}">
<span>{html.escape(product)}</span></div><div class="tag">{html.escape(headline)}</div></div>
<div class="phone"><img src="{Path(shot).resolve().as_uri()}"></div>"""
    css = f""".left{{position:absolute;left:{round(70*k)}px;top:0;bottom:0;width:{round(660*k)}px;display:flex;
flex-direction:column;justify-content:center;gap:{round(30*k)}px}}
.prod{{display:flex;align-items:center;gap:{round(18*k)}px;font-size:{round(36*k)}px;font-weight:700}}
.icon{{width:{round(76*k)}px;height:{round(76*k)}px;border-radius:22%;box-shadow:0 8px 24px rgba(19,27,46,.18)}}
.tag{{font-size:{font}px;font-weight:800;line-height:1.1;letter-spacing:-0.5px;text-wrap:balance}}
.phone{{position:absolute;right:{round(110*k)}px;top:{round(64*k)}px;width:{sw}px;height:{sh}px;padding:{round(12*k)}px;
background:#131B2E;border-radius:{round(46*k)}px;box-shadow:0 30px 70px rgba(19,27,46,.3)}}
.phone img{{width:{sw}px;height:{sh}px;border-radius:{round(34*k)}px;display:block}}"""
    return _page(body, size, css, palette)


def ad_landscape(headline: str, shot: Path, out: Path, product: str, icon: Path,
                 size: tuple[int, int] = (1200, 628), palette: str = 'karavan') -> Path:
    shot = clean_status_bar(Path(shot))
    return render_html(ad_landscape_html(headline, shot, product, icon, size, palette), out, size)


def before_after_html(before: str, after: str, title: str, size: tuple[int, int],
                      labels: tuple[str, str] = ('До', 'Після')) -> str:
    w, h = size
    font = fit_font_size(max(before, after, key=len), round(h * 0.13), round(h * 0.06), round(w * 0.36), 3)
    body = f"""<div class="title">{html.escape(title)}</div>
<div class="row"><div class="glass box"><div class="lbl">{html.escape(labels[0])}</div><div class="val">{html.escape(before)}</div></div>
<div class="arrow">→</div>
<div class="glass box after"><div class="lbl">{html.escape(labels[1])}</div><div class="val">{html.escape(after)}</div></div></div>
<div class="logo">{_brand()}</div>"""
    css = f""".title{{position:absolute;left:60px;top:44px;right:60px;font-size:{round(h*0.07)}px;font-weight:800}}
.row{{position:absolute;left:60px;right:60px;top:{round(h*0.25)}px;bottom:{round(h*0.2)}px;display:flex;
align-items:stretch;gap:24px}}
.box{{flex:1;padding:28px;display:flex;flex-direction:column;justify-content:center}}
.after{{border:2px solid {ACCENT}}}
.lbl{{color:{TEXT_SECONDARY};font-size:26px;font-weight:600}}
.val{{font-size:{font}px;font-weight:800;line-height:1.1;margin-top:10px}}
.after .val{{color:{ACCENT}}}
.arrow{{align-self:center;font-size:64px;color:{ACCENT};font-weight:800}}
.logo{{position:absolute;right:50px;bottom:30px;transform:scale(.8);transform-origin:right bottom}}"""
    return _page(body, size, css)


def render_html(page: str, out: Path, size: tuple[int, int], transparent: bool = False) -> Path:
    """Renders [page] to a PNG of exactly [size] pixels; [transparent] keeps the alpha channel."""
    if not Path(CHROME).exists():
        raise RuntimeError(f'Google Chrome not found at {CHROME}')
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    w, h = size
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'card.html'
        src.write_text(page, encoding='utf-8')
        # Chrome's window includes no chrome in headless mode but can still
        # come out a few px short; render taller and crop to be exact.
        shot = Path(tmp) / 'shot.png'
        subprocess.run(
            [CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars',
             '--force-device-scale-factor=1', '--allow-file-access-from-files',
             f'--user-data-dir={tmp}/profile', f'--window-size={w},{h + 200}',
             *(['--default-background-color=00000000'] if transparent else []),
             f'--screenshot={shot}', src.as_uri()],
            check=True, capture_output=True, timeout=60)
        with Image.open(shot) as im:
            im.convert('RGBA' if transparent else 'RGB').crop((0, 0, w, h)).save(out)
    return out


def phone_slide(shot: Path, headline: str, out: Path, size: tuple[int, int] = (1080, 1350),
                product: str | None = None, brand: str = 'karavan', palette: str = 'karavan',
                align: str = 'left') -> Path:
    return render_html(phone_html(Path(shot), headline, size, product, brand, palette, align), out, size)


def quote_card(text: str, out: Path, size: tuple[int, int] = (1080, 1080),
               byline: str = '', palette: str = 'karavan') -> Path:
    return render_html(quote_html(text, byline, size, palette), out, size)


def before_after(before: str, after: str, title: str, out: Path,
                 size: tuple[int, int] = (1200, 627),
                 labels: tuple[str, str] = ('До', 'Після')) -> Path:
    return render_html(before_after_html(before, after, title, size, labels), out, size)


def render_spec(spec_path: Path) -> list[Path]:
    """Renders every slide of a post's cards.json; paths in it are relative to the file."""
    spec_path = Path(spec_path).resolve()
    base = spec_path.parent
    outputs = []
    for slide in json.loads(spec_path.read_text(encoding='utf-8')):
        out = base / slide['out']
        size = tuple(slide.get('size', (1080, 1350)))
        kind = slide['kind']
        if kind == 'phone':
            outputs.append(phone_slide((base / slide['screenshot']), slide['headline'], out, size,
                                       slide.get('product'), slide.get('brand', 'karavan'),
                                       slide.get('palette', 'karavan'), slide.get('align', 'left')))
        elif kind == 'feature':
            outputs.append(feature_graphic(slide['tagline'], base / slide['screenshot'], out,
                                           slide.get('brand', 'commandvibe')))
        elif kind == 'ad_landscape':
            outputs.append(ad_landscape(slide['headline'], base / slide['screenshot'], out,
                                        slide['product'], base / slide['icon'],
                                        tuple(slide.get('size', (1200, 628))),
                                        slide.get('palette', 'karavan')))
        elif kind == 'quote':
            outputs.append(quote_card(slide['text'], out, size, slide.get('byline', ''),
                                      slide.get('palette', 'karavan')))
        elif kind == 'before_after':
            outputs.append(before_after(slide['before'], slide['after'], slide['title'], out, size,
                                        tuple(slide.get('labels', ('До', 'Після')))))
        elif kind == 'flow':
            outputs.append(flow_card(slide['title'], slide['steps'], out,
                                     tuple(slide.get('size', (1200, 627))), slide.get('palette', 'karavan')))
        elif kind == 'copy':
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(base / slide['src'], out)
            outputs.append(out)
        else:
            raise ValueError(f'Unknown slide kind: {kind}')
    return outputs


if __name__ == '__main__':
    for path in render_spec(Path(sys.argv[1])):
        print(path)
