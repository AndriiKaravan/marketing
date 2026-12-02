"""Facebook Page cover for Karavan Studio: python3 content/facebook-cover/build.py

1640x924 (mobile shows all of it); desktop shows the centre band 1640x624, and the page
avatar covers the bottom-left, so everything that matters sits in the centre band.
"""
from __future__ import annotations

import html
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from tools.cards import LOGO, _page, render_html  # noqa: E402

W, H = 1640, 924
BAND = (150, 774)          # desktop-visible rows
ICONS = ['duval', 'medvibe', 'commandvibe', 'smartfuel']
TITLE = 'Застосунки для всіх платформ, сайти й пристрої'
SUB = 'karavanstudio.dev'


def page() -> str:
    icons = ''.join(f'<img src="{(ROOT / "assets" / "app-icons" / f"{n}.png").as_uri()}">' for n in ICONS)
    body = (f'<div class="wrap"><div class="brand"><img src="{LOGO.as_uri()}"><span>Karavan Studio</span></div>'
            f'<div class="title">{html.escape(TITLE)}</div>'
            f'<div class="icons">{icons}</div><div class="sub">{html.escape(SUB)}</div></div>')
    css = (f'.wrap{{position:absolute;left:0;right:0;top:{BAND[0]}px;height:{BAND[1] - BAND[0]}px;display:flex;'
           'flex-direction:column;align-items:center;justify-content:center;gap:30px;text-align:center}'
           '.brand{display:flex;align-items:center;gap:16px;font-weight:800;font-size:40px}'
           '.brand img{width:64px;height:64px}'
           '.title{font-size:72px;font-weight:800;line-height:1.08;letter-spacing:-1px;max-width:1180px}'
           '.icons{display:flex;gap:30px}.icons img{width:112px;height:112px;border-radius:24%;'
           'box-shadow:0 8px 24px rgba(19,27,46,.18)}'
           '.sub{font-size:30px;color:#475169}')
    return _page(body, (W, H), css)


def preview(cover: Path, out: Path) -> Path:
    """Shows what desktop crops away and where the avatar sits."""
    im = Image.open(cover).convert('RGB')
    shade = Image.new('RGB', (W, H), (0, 0, 0))
    mask = Image.new('L', (W, H), 110)
    ImageDraw.Draw(mask).rectangle((0, BAND[0], W, BAND[1]), fill=0)
    im = Image.composite(shade, im, mask)
    d = ImageDraw.Draw(im)
    d.ellipse((60, BAND[1] - 150, 300, BAND[1] + 90), outline=(255, 255, 255), width=6)
    im.save(out)
    return out


if __name__ == '__main__':
    cover = render_html(page(), HERE / 'facebook_cover_1640x924.png', (W, H))
    print(cover)
    print(preview(cover, HERE / 'preview_crop_and_avatar.png'))
