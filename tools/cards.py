"""Brand cards for Karavan Studio posts: HTML/CSS rendered to PNG by headless Chrome.

Style follows the CommandVibe redesign (light glass, pastel blobs).
CLI: python3 tools/cards.py content/<post>/cards.json
"""
from __future__ import annotations

import html
import json
import math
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
    count, current = 1, 0
    for word in text.split():
        length = len(word)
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


def _page(body: str, size: tuple[int, int], extra_css: str = '') -> str:
    w, h = size
    b1, b2, b3 = BLOBS
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
html,body{{margin:0;width:{w}px;height:{h}px;overflow:hidden}}
body{{background:{BACKGROUND};font-family:{FONT};color:{TEXT};position:relative}}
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


def _brand() -> str:
    return f'<div class="brand"><img src="{LOGO.as_uri()}">Karavan Studio</div>'


def quote_html(text: str, byline: str, size: tuple[int, int]) -> str:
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
    return _page(body, size, css)


def phone_html(shot: Path, headline: str, size: tuple[int, int], product: str | None) -> str:
    w, h = size
    top = round(h * 0.27)
    with Image.open(shot) as im:
        sw, sh = screen_box(im.size, round(w * 0.62), h - top - 40)
    font = fit_font_size(headline, 76, 46, w - 140, 2)
    chip = f'<span class="chip">{html.escape(product)}</span>' if product else ''
    body = f"""<div class="head">{chip}<div class="headline">{html.escape(headline)}</div></div>
<div class="phone"><img src="{shot.resolve().as_uri()}"></div>
<div class="logo">{_brand()}</div>"""
    css = f""".head{{position:absolute;left:70px;right:70px;top:64px}}
.headline{{margin-top:22px;font-size:{font}px;font-weight:800;line-height:1.12;letter-spacing:-0.5px;text-wrap:balance}}
.phone{{position:absolute;left:50%;transform:translateX(-50%);top:{top}px;width:{sw}px;height:{sh}px;
padding:14px;background:#131B2E;border-radius:56px;
box-shadow:0 4px 10px rgba(19,27,46,.15),0 40px 90px rgba(19,27,46,.28)}}
.phone img{{width:{sw}px;height:{sh}px;border-radius:42px;display:block;object-fit:contain;background:#fff}}
.logo{{position:absolute;right:50px;bottom:36px;transform:scale(.8);transform-origin:right bottom}}"""
    return _page(body, size, css)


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


def render_html(page: str, out: Path, size: tuple[int, int]) -> Path:
    """Renders [page] to a PNG of exactly [size] pixels."""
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
             f'--screenshot={shot}', src.as_uri()],
            check=True, capture_output=True, timeout=60)
        with Image.open(shot) as im:
            im.convert('RGB').crop((0, 0, w, h)).save(out)
    return out


def phone_slide(shot: Path, headline: str, out: Path, size: tuple[int, int] = (1080, 1350),
                product: str | None = None) -> Path:
    return render_html(phone_html(Path(shot), headline, size, product), out, size)


def quote_card(text: str, out: Path, size: tuple[int, int] = (1080, 1080),
               byline: str = '') -> Path:
    return render_html(quote_html(text, byline, size), out, size)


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
                                       slide.get('product')))
        elif kind == 'quote':
            outputs.append(quote_card(slide['text'], out, size, slide.get('byline', '')))
        elif kind == 'before_after':
            outputs.append(before_after(slide['before'], slide['after'], slide['title'], out, size,
                                        tuple(slide.get('labels', ('До', 'Після')))))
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
