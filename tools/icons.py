"""CommandVibe app icon variants: iOS, Android adaptive layers, web, and home-screen previews.

python3 -m tools.icons content/commandvibe-icon
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

from tools.cards import _SPARKLE, FONT, render_html

SIZE = 1024
NAVY = '#131B2E'
ACCENT = '#4B39C9'
ACCENT_LIGHT = '#6B4CE0'
BLOBS = ('#F6B8D4', '#B7DDF5', '#FBD98B')
# Android adaptive icons can be cropped to the central 66 %; glyphs stay within ~60 %.
SAFE = 0.60


def _sparkle(size: float, colour: str) -> str:
    return (f'<svg viewBox="0 0 24 24" width="{size:.0f}" height="{size:.0f}">'
            f'<path fill="{colour}" d="{_SPARKLE}"/></svg>')


def _viewfinder(size: float, colour: str) -> str:
    """Four camera-frame corners around a sparkle: the daily photo task."""
    s, t, arm = size, size * 0.075, size * 0.26
    corners = ''.join(
        f'<path d="M{x0} {y0 + dy * arm} L{x0} {y0} L{x0 + dx * arm} {y0}" fill="none" '
        f'stroke="{colour}" stroke-width="{t:.0f}" stroke-linecap="round" stroke-linejoin="round"/>'
        for x0, y0, dx, dy in ((t, t, 1, 1), (s - t, t, -1, 1), (t, s - t, 1, -1), (s - t, s - t, -1, -1)))
    inner = s * 0.5
    off = (s - inner) / 2
    return (f'<svg viewBox="0 0 {s:.0f} {s:.0f}" width="{s:.0f}" height="{s:.0f}">{corners}'
            f'<g transform="translate({off:.0f} {off:.0f}) scale({inner / 24:.4f})">'
            f'<path fill="{colour}" d="{_SPARKLE}"/></g></svg>')


def _blobs_css(size: int) -> str:
    b1, b2, b3 = BLOBS
    return (f'background:#F4F6FA;'
            f'background-image:radial-gradient(circle at 18% 20%, {b1} 0, transparent 55%),'
            f'radial-gradient(circle at 85% 55%, {b2} 0, transparent 55%),'
            f'radial-gradient(circle at 35% 95%, {b3} 0, transparent 50%)')


VARIANTS = {
    'sparkle': {
        'title': 'A · Сяйво — знак з рейла',
        'background': f'background:{NAVY}',
        'glyph': lambda size, mono=False: _sparkle(size, '#FFFFFF'),
        'glyph_scale': 0.62,
    },
    'glass': {
        'title': 'B · Скло — пастель і сяйво',
        'background': _blobs_css(SIZE),
        'glyph': lambda size, mono=False: (
            _sparkle(size, '#FFFFFF') if mono else
            f'<div style="width:{size:.0f}px;height:{size:.0f}px;border-radius:{size * 0.24:.0f}px;'
            f'background:rgba(255,255,255,.6);border:{size * 0.012:.0f}px solid rgba(255,255,255,.95);'
            f'box-shadow:0 {size * 0.04:.0f}px {size * 0.12:.0f}px rgba(19,27,46,.18);display:flex;'
            f'align-items:center;justify-content:center">{_sparkle(size * 0.66, ACCENT)}</div>'),
        'glyph_scale': 0.66,
    },
    'viewfinder': {
        'title': 'C · Видошукач — фото-завдання',
        'background': f'background:linear-gradient(145deg,{ACCENT_LIGHT},{ACCENT})',
        'glyph': lambda size, mono=False: _viewfinder(size, '#FFFFFF'),
        'glyph_scale': 0.64,
    },
}


def _page(size: int, background: str, glyph: str) -> str:
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>html,body{{margin:0;width:{size}px;'
            f'height:{size}px;overflow:hidden;background:transparent;position:relative}}.bg{{position:absolute;inset:0;{background}}}'
            f'.g{{position:absolute;inset:0;display:flex;align-items:center;justify-content:center}}</style>'
            f'</head><body>{f"<div class=bg></div>" if background else ""}<div class="g">{glyph}</div>'
            f'</body></html>')


def _render(variant: dict, out: Path, *, background: bool, glyph_scale: float | None,
            mono: bool = False, transparent: bool = False) -> Path:
    glyph = variant['glyph'](SIZE * glyph_scale, mono) if glyph_scale else ''
    return render_html(_page(SIZE, variant['background'] if background else '', glyph), out,
                       (SIZE, SIZE), transparent=transparent)


def _resized(src: Path, out: Path, size: int) -> Path:
    with Image.open(src) as im:
        im.resize((size, size), Image.LANCZOS).save(out)
    return out


_NEIGHBOURS = (('Телефон', '#34C759'), ('Повідомлення', '#30B0C7'), ('Камера', '#8E8E93'),
               ('Галерея', '#FF9F0A'), ('Календар', '#FF453A'), ('Нотатки', '#FFD60A'),
               ('Погода', '#0A84FF'), ('Музика', '#BF5AF2'), ('Пошта', '#5E5CE6'),
               ('Карти', '#32D74B'), ('Налаштування', '#636366'))


def _preview_html(icon: Path, dark: bool) -> str:
    bg = ('linear-gradient(160deg,#1B2236,#0E121D 60%,#241A3F)' if dark
          else 'linear-gradient(160deg,#EAF0FA,#F7F1F6 55%,#FBF3E2)')
    label = '#F1F4FA' if dark else '#131B2E'
    cells = []
    for i in range(12):
        if i == 5:
            img = f'<img src="{icon.resolve().as_uri()}" class="ic">'
            name = 'CommandVibe'
        else:
            name, colour = _NEIGHBOURS[i if i < 5 else i - 1]
            img = f'<div class="ic" style="background:{colour}"><div class="dot"></div></div>'
        cells.append(f'<div class="cell">{img}<div class="lb">{name}</div></div>')
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>html,body{{margin:0;width:1080px;'
            f'height:1350px;overflow:hidden;background:{bg};font-family:{FONT}}}'
            f'.time{{position:absolute;left:70px;top:46px;font-size:40px;font-weight:600;color:{label}}}'
            f'.grid{{position:absolute;left:70px;right:70px;top:300px;display:grid;'
            f'grid-template-columns:repeat(4,1fr);row-gap:70px}}'
            f'.cell{{display:flex;flex-direction:column;align-items:center;gap:16px}}'
            f'.ic{{width:184px;height:184px;border-radius:30%;display:flex;align-items:center;'
            f'justify-content:center;box-shadow:0 6px 18px rgba(0,0,0,.18)}}'
            f'.dot{{width:76px;height:76px;border-radius:24px;background:rgba(255,255,255,.85)}}'
            f'.lb{{font-size:30px;color:{label};white-space:nowrap}}'
            f'.dock{{position:absolute;left:60px;right:60px;bottom:60px;height:230px;border-radius:70px;'
            f'background:{"rgba(255,255,255,.08)" if dark else "rgba(255,255,255,.55)"}}}</style></head>'
            f'<body><div class="time">10:00</div><div class="grid">{"".join(cells)}</div>'
            f'<div class="dock"></div></body></html>')


def render_variant(name: str, out_dir: Path) -> dict[str, Path]:
    variant = VARIANTS[name]
    out = Path(out_dir) / name
    out.mkdir(parents=True, exist_ok=True)
    files = {
        'ios': _render(variant, out / 'ios_1024.png', background=True, glyph_scale=variant['glyph_scale']),
        'android_foreground': _render(variant, out / 'android_foreground.png', background=False,
                                      glyph_scale=SAFE * variant['glyph_scale'] / max(variant['glyph_scale'], SAFE),
                                      transparent=True),
        'android_background': _render(variant, out / 'android_background.png', background=True,
                                      glyph_scale=None),
        'android_monochrome': _render(variant, out / 'android_monochrome.png', background=False,
                                      glyph_scale=SAFE * 0.9, mono=True, transparent=True),
    }
    files['web_512'] = _resized(files['ios'], out / 'web_icon_512.png', 512)
    files['web_maskable_512'] = _resized(
        _render(variant, out / '_maskable_1024.png', background=True,
                glyph_scale=variant['glyph_scale'] * 0.8), out / 'web_maskable_512.png', 512)
    (out / '_maskable_1024.png').unlink()
    for theme in ('light', 'dark'):
        files[f'preview_{theme}'] = render_html(_preview_html(files['ios'], theme == 'dark'),
                                                out / f'preview_{theme}.png', (1080, 1350))
    return files


if __name__ == '__main__':
    for variant_name in VARIANTS:
        for path in render_variant(variant_name, Path(sys.argv[1])).values():
            print(path)
