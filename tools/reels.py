"""Reels/Shorts from the owner's screen recordings: 9:16, burned-in captions, voice + quiet music.

Local ffmpeg has no libass/drawtext, so captions are transparent PNG overlays.
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFont

WIDTH, HEIGHT = 1080, 1920
MAX_SECONDS = 60
FONT = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'
MUSIC_DB = -20
# Safe zone for 9:16 (checked on iPhone in YouTube Shorts and Instagram Reels, 02.12):
# the top ~13 % sits under the notch and the platform header, the bottom ~24 % under
# the account name and caption, the right edge under the action buttons.
CAPTION_Y = (250, 480)
CONTENT_Y = (510, 1450)
CONTENT_X = (120, 960)
# Phone layout (owner, 02.12): header = app icon left, headline centred, studio mark right,
# starting at the iPhone safe area (~130 of 1920); then the app in a phone bezel with a clean
# status bar (time 9:41, no Samsung/USB icons). The screen keeps the recording's aspect
# without the Android button bar, so the tab bar fits and nothing is cut.
HEADER_Y = (130, 270)
HEADER_X = (136, 944)
# Level with the headline's first line and 10 px further in than before (owner 03.12): this keeps them
# clear of TikTok's back and search buttons, which sit around y 225–295.
ICON_CENTER = (78, 171)     # app icon 68 px
MARK_CENTER = (1002, 171)   # studio mark 56 px
BEZEL = 16
SCREEN_RADIUS = 64
# Owner 02.12: the Samsung switched to gesture navigation; its thin bar stays in frame (was 135 px of buttons).
NAV_BAR = 0
# x, y, w, h (even for yuv420p); 726/1572 ≈ 1080/2340 = the whole gesture-nav recording.
PHONE_SCREEN = (177, 301, 726, 1572)
STATUS_H = 64               # 90 source px of status bar scaled to the screen width


def _wrap(draw, text: str, font, max_w: int) -> list[str]:
    lines, current = [], ''
    for word in text.split():
        trial = f'{current} {word}'.strip()
        if draw.textlength(trial, font=font) <= max_w or not current:
            current = trial
        else:
            lines.append(current)
            current = word
    return lines + [current] if current else lines


def render_caption(text: str, out: Path, size: int = 62, position: str = 'lower') -> Path:
    """Caption block: 'top' = its own band above the app (safe layout), 'lower' = over the video."""
    image = Image.new('RGBA', (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(FONT, size)
    lines = _wrap(draw, text, font, WIDTH - 200)
    line_h = round(size * 1.25)
    box_h = line_h * len(lines) + 60
    if position == 'header':
        return _header_caption(text, out)
    if position == 'top':
        top = (CAPTION_Y[0] + CAPTION_Y[1]) // 2 - box_h // 2
    else:
        top = round(HEIGHT * 0.72) - box_h // 2
    draw.rounded_rectangle((70, top, WIDTH - 70, top + box_h), radius=28, fill=(19, 27, 46, 200))
    for i, line in enumerate(lines):
        w = draw.textlength(line, font=font)
        draw.text(((WIDTH - w) / 2, top + 30 + i * line_h), line, font=font, fill=(255, 255, 255, 255))
    image.save(out)
    return Path(out)


def cut(src: Path, out: Path, cues: list[tuple[float, float, str]], voice: Path | None = None,
        music: Path | None = None, max_s: float = MAX_SECONDS, caption_position: str = 'lower') -> Path:
    if max_s > MAX_SECONDS:
        raise ValueError(f'Reels/Shorts are capped at {MAX_SECONDS} s')
    with tempfile.TemporaryDirectory() as tmp:
        inputs = ['-i', str(src)]
        captions = []
        for i, (_, _, text) in enumerate(cues):
            captions.append(render_caption(text, Path(tmp) / f'c{i}.png', position=caption_position))
            inputs += ['-i', str(captions[-1])]
        graph = [f'[0:v]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease,'
                 f'pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2:color=0xF4F6FA,setsar=1,fps=30[v0]']
        last = 'v0'
        for i, (start, end, _) in enumerate(cues):
            graph.append(f"[{last}][{i + 1}:v]overlay=0:0:enable='between(t,{start},{end})'[v{i + 1}]")
            last = f'v{i + 1}'
        audio_map = []
        next_input = len(cues) + 1
        if voice:
            inputs += ['-i', str(voice)]
            voice_idx, next_input = next_input, next_input + 1
            if music:
                inputs += ['-stream_loop', '-1', '-i', str(music)]
                graph.append(f'[{next_input}:a]volume={MUSIC_DB}dB[m];'
                             f'[{voice_idx}:a][m]amix=inputs=2:duration=first:normalize=0[a]')
                audio_map = ['-map', '[a]']
            else:
                audio_map = ['-map', f'{voice_idx}:a']
        cmd = ['ffmpeg', '-v', 'error', '-y', *inputs, '-filter_complex', ';'.join(graph),
               '-map', f'[{last}]', *audio_map, '-t', str(max_s), '-c:v', 'libx264',
               '-pix_fmt', 'yuv420p', '-preset', 'medium', '-crf', '20', '-c:a', 'aac',
               '-b:a', '160k', '-movflags', '+faststart', str(out)]
        subprocess.run(cmd, check=True, capture_output=True)
    return Path(out)


def _vertical(extra: str = '', pad: str = 'F4F6FA') -> str:
    return (f'{extra}scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease,'
            f'pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2:color=0x{pad},setsar=1,fps=30')


_TAGS = 'format=yuv420p,setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709'


def _encode(args: list[str], out: Path) -> Path:
    # Parts must share colour tags: a change at a join re-inits filters and drops still captions.
    # Tags are set by a filter: the -color_* output options crash ffmpeg 9.0.2 on overlay graphs.
    args = list(args)
    for flag in ('-vf', '-filter_complex'):
        if flag in args:
            i = args.index(flag) + 1
            args[i] = f'{args[i]},{_TAGS}'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *args, '-an', '-c:v', 'libx264',
                    '-pix_fmt', 'yuv420p', '-preset', 'medium', '-crf', '18', str(out)],
                   check=True, capture_output=True)
    return Path(out)


def clip(src: Path, out: Path, start: float, length: float, duration: float,
         crop_top: int = 0, pad: str = 'F4F6FA') -> Path:
    """[length] seconds of [src] from [start], retimed to last [duration]; status bar cropped."""
    crop = f'crop=iw:ih-{crop_top}:0:{crop_top},' if crop_top else ''
    # Phone recordings skip frames while the screen is still; constant fps from the stream
    # start fills those gaps with the previous frame before the cut, so no time is lost.
    timing = (f'fps=30,trim=start={start}:duration={length},setpts=PTS-STARTPTS,'
              f'setpts={duration / length:.5f}*PTS,')
    return _encode(['-i', str(src), '-vf', _vertical(timing + crop, pad), '-t', str(duration)], out)


def still(image: Path, out: Path, duration: float, pad: str = 'F4F6FA') -> Path:
    return _encode(['-loop', '1', '-t', str(duration), '-i', str(image), '-vf',
                    _vertical(pad=pad)], out)


def concat(parts: list[Path], out: Path) -> Path:
    with tempfile.TemporaryDirectory() as tmp:
        listing = Path(tmp) / 'parts.txt'
        listing.write_text(''.join(f"file '{Path(p).resolve()}'\n" for p in parts))
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i',
                        str(listing), '-c', 'copy', str(out)], check=True, capture_output=True)
    return Path(out)


def place_voice(voice: Path, marks: list[float], starts: list[float], out: Path) -> Path:
    """Cuts [voice] at sentence [marks] and moves each sentence to its timeline [starts]."""
    graph, labels = [], []
    for i, mark in enumerate(marks):
        end = f':end={marks[i + 1]}' if i + 1 < len(marks) else ''
        delay = round(starts[i] * 1000)
        graph.append(f'[0:a]atrim=start={mark}{end},asetpts=PTS-STARTPTS,'
                     f'adelay={delay}|{delay}[s{i}]')
        labels.append(f'[s{i}]')
    graph.append(f'{"".join(labels)}amix=inputs={len(marks)}:duration=longest:normalize=0[a]')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(voice), '-filter_complex',
                    ';'.join(graph), '-map', '[a]', '-c:a', 'aac', '-b:a', '160k', str(out)],
                   check=True, capture_output=True)
    return Path(out)


def caption_chunks(text: str, start: float, end: float,
                   max_words: int = 5) -> list[tuple[float, float, str]]:
    """Splits one spoken sentence into short on-screen phrases timed by their length."""
    words = text.split()
    count = -(-len(words) // max_words)
    # Even groups: 6 words read as 3 + 3, never 5 + a lonely last word.
    bounds = [round(i * len(words) / count) for i in range(count + 1)]
    groups = [' '.join(words[a:b]) for a, b in zip(bounds, bounds[1:])]
    total = sum(len(g) for g in groups)
    cues, t = [], start
    for i, group in enumerate(groups):
        nxt = end if i == len(groups) - 1 else t + (end - start) * len(group) / total
        cues.append((t, nxt, group))
        t = nxt
    return cues


def framed_clip(src: Path, out: Path, start: float, length: float, duration: float,
                focus: tuple[int, int], pad: str = 'F4F6FA') -> Path:
    """Rows [focus] of the recording, enlarged into the safe content box; edges stay background."""
    y0, y1 = focus
    box_w, box_h = CONTENT_X[1] - CONTENT_X[0], CONTENT_Y[1] - CONTENT_Y[0]
    graph = (f'fps=30,trim=start={start}:duration={length},setpts=PTS-STARTPTS,'
             f'setpts={duration / length:.5f}*PTS,crop=iw:{y1 - y0}:0:{y0},'
             f'scale={box_w}:{box_h}:force_original_aspect_ratio=decrease,'
             f"pad={WIDTH}:{HEIGHT}:{CONTENT_X[0]}+({box_w}-iw)/2:{CONTENT_Y[0]}+({box_h}-ih)/2:"
             f'color=0x{pad},setsar=1,fps=30')
    return _encode(['-i', str(src), '-vf', graph, '-t', str(duration)], out)


def _header_caption(text: str, out: Path, size: int = 58) -> Path:
    """Headline between the app icon and the studio mark, centred over the phone, top-aligned."""
    image = Image.new('RGBA', (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    # Shrink until the headline fits two lines: a third line would run under the phone.
    while True:
        font = ImageFont.truetype(FONT, size)
        lines = _wrap(draw, text, font, HEADER_X[1] - HEADER_X[0])
        if len(lines) <= 2 or size <= 40:
            break
        size -= 2
    line_h = round(size * 1.16)
    # Top-aligned, not centred: the first line must stay level with the icons for one or two lines.
    top = HEADER_Y[0] + 3
    for i, line in enumerate(lines):
        w = draw.textlength(line, font=font)
        draw.text(((WIDTH - w) / 2, top + i * line_h), line, font=font, fill=(19, 27, 46, 255))
    image.save(out)
    return Path(out)


_SIGNAL = ('<svg width="34" height="22" viewBox="0 0 34 22"><rect x="0" y="14" width="6" height="8" rx="1.5"/>'
           '<rect x="9" y="10" width="6" height="12" rx="1.5"/><rect x="18" y="5" width="6" height="17" rx="1.5"/>'
           '<rect x="27" y="0" width="6" height="22" rx="1.5"/></svg>')
_PLANE = ('<svg width="28" height="28" viewBox="0 0 24 24"><path d="M21 16v-2l-8-5V3.5a1.5 1.5 0 0 0-3 0V9l-8 5v2'
          'l8-2.5V19l-2 1.5V22l3.5-1 3.5 1v-1.5L13 19v-5.5l8 2.5z"/></svg>')
_WIFI = ('<svg width="30" height="22" viewBox="0 0 30 22"><path d="M15 21l4.2-5.2a6 6 0 0 0-8.4 0zM15 4a16 16 0 0 0'
         '-11.3 4.7l3 3a11.8 11.8 0 0 1 16.6 0l3-3A16 16 0 0 0 15 4z"/></svg>')
_BATTERY = ('<svg width="46" height="22" viewBox="0 0 46 22"><rect x="1" y="1" width="38" height="20" rx="6" '
            'fill="none" stroke="#131B2E" stroke-width="2" opacity=".45"/><rect x="4" y="4" width="32" height="14" '
            'rx="3.5"/><rect x="41" y="7" width="3.5" height="8" rx="1.5" opacity=".45"/></svg>')


def phone_layers(icon: Path, palette: str, out_dir: Path, status_bg: str = '#F6F9FB',
                 airplane: bool = False) -> tuple[Path, Path]:
    """Background (product colours, app icon, studio mark, phone shadow) and the top layer:
    bezel with a rounded screen hole and a clean status bar ([airplane] shows the plane icon)."""
    from tools import cards
    x, y, w, h = PHONE_SCREEN
    ox, oy, ow, oh = x - BEZEL, y - BEZEL, w + 2 * BEZEL, h + 2 * BEZEL
    radius = SCREEN_RADIUS + BEZEL
    (ix, iy), (mx, my) = ICON_CENTER, MARK_CENTER
    bg_body = (f'<img class="app" src="{Path(icon).resolve().as_uri()}">'
               f'<img class="mark" src="{cards.LOGO.as_uri()}"><div class="shadow"></div>')
    bg_css = (f'.app{{position:absolute;left:{ix - 34}px;top:{iy - 34}px;width:68px;height:68px;border-radius:22%;'
              f'box-shadow:0 4px 14px rgba(19,27,46,.18)}}'
              f'.mark{{position:absolute;left:{mx - 28}px;top:{my - 28}px;width:56px;height:56px}}'
              f'.shadow{{position:absolute;left:{ox}px;top:{oy}px;width:{ow}px;height:{oh}px;border-radius:{radius}px;'
              f'box-shadow:0 30px 80px rgba(19,27,46,.35)}}')
    network = _PLANE if airplane else _SIGNAL + _WIFI
    ring_page = ('<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;width:1080px;'
                 'height:1920px;background:transparent;position:relative;overflow:hidden;'
                 "font-family:-apple-system,'SF Pro Display','Helvetica Neue',Arial,sans-serif}"
                 f'.b{{position:absolute;left:{ox}px;top:{oy}px;width:{ow}px;height:{oh}px;box-sizing:border-box;'
                 f'border:{BEZEL}px solid #131B2E;border-radius:{radius}px}}'
                 f'.sb{{position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{STATUS_H}px;background:{status_bg};'
                 f'border-radius:{SCREEN_RADIUS}px {SCREEN_RADIUS}px 0 0;'
                 'display:flex;justify-content:space-between;align-items:center;padding:6px 50px 0 62px;'
                 'box-sizing:border-box;fill:#131B2E}'
                 '.t{font-size:30px;font-weight:700;color:#131B2E;letter-spacing:-0.3px}'
                 '.ic{display:flex;gap:10px;align-items:center}</style></head><body>'
                 # The bezel is painted after the status bar so its rounded inner edge covers the bar's corners.
                 f'<div class="sb"><span class="t">9:41</span><span class="ic">{network}{_BATTERY}</span></div>'
                 '<div class="b"></div></body></html>')
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    bg = cards.render_html(cards._page(bg_body, (WIDTH, HEIGHT), bg_css, palette), out_dir / 'phone_bg.png',
                           (WIDTH, HEIGHT))
    ring = Image.open(cards.render_html(ring_page, out_dir / 'phone_ring.png', (WIDTH, HEIGHT),
                                        transparent=True)).convert('RGBA')
    # Top layer = background + bezel with a rounded screen hole (no square video corners),
    # plus the status bar clipped to that same rounded screen.
    screen = Image.new('L', (WIDTH, HEIGHT), 0)
    ImageDraw.Draw(screen).rounded_rectangle((x, y, x + w - 1, y + h - 1), radius=SCREEN_RADIUS, fill=255)
    top = Image.open(bg).convert('RGBA')
    top.alpha_composite(ring)
    alpha = Image.eval(screen, lambda v: 255 - v)
    bar = Image.new('L', (WIDTH, HEIGHT), 0)
    ImageDraw.Draw(bar).rectangle((x, y, x + w - 1, y + STATUS_H - 1), fill=255)
    top.putalpha(Image.composite(Image.new('L', (WIDTH, HEIGHT), 255), alpha,
                                 Image.composite(bar, Image.new('L', (WIDTH, HEIGHT), 0), screen)))
    out = out_dir / ('phone_top_air.png' if airplane else 'phone_top.png')
    top.save(out)
    return bg, out


SCENE_BAND = 300  # product-colour band behind the header on illustrated scenes


def scene_overlay(icon: Path, palette: str, out: Path) -> Path:
    """Header for illustrated scenes: opaque product colour fading out at SCENE_BAND, app icon, studio mark."""
    from tools import cards
    colour = ImageColor.getrgb(cards.PALETTES[palette]['background'])
    image = Image.new('RGBA', (WIDTH, HEIGHT), (0, 0, 0, 0))
    fade_from = SCENE_BAND - 80
    for y in range(SCENE_BAND):
        alpha = 255 if y < fade_from else round(255 * (SCENE_BAND - y) / (SCENE_BAND - fade_from))
        ImageDraw.Draw(image).line([(0, y), (WIDTH, y)], fill=(*colour, alpha))
    app = Image.open(icon).convert('RGBA').resize((68, 68), Image.LANCZOS)
    mask = Image.new('L', (68, 68), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, 67, 67), radius=15, fill=255)
    # Composite, not paste: paste would copy the icon's transparent corners into the opaque band.
    app.putalpha(ImageChops.multiply(app.getchannel('A'), mask))
    image.alpha_composite(app, (ICON_CENTER[0] - 34, ICON_CENTER[1] - 34))
    mark = Image.open(cards.LOGO).convert('RGBA').resize((56, 56), Image.LANCZOS)
    image.alpha_composite(mark, (MARK_CENTER[0] - 28, MARK_CENTER[1] - 28))
    image.save(out)
    return Path(out)


def ken_burns(image: Path, out: Path, duration: float, zoom: tuple[float, float] = (1.0, 1.12),
              pan: tuple[float, float] = (0.0, 0.0), overlay: Path | None = None) -> Path:
    """A still turned into a moving 1080x1920 clip; [pan] drifts toward an edge (-1..1) as it zooms."""
    frames = max(1, round(duration * 30))
    step = f'on/{max(1, frames - 1)}'
    z = f'{zoom[0]}+({zoom[1] - zoom[0]})*{step}'
    # Cover-scale at 2x first: zoompan on a frame-sized source jitters by whole pixels.
    graph = (f'[0:v]scale={2 * WIDTH}:{2 * HEIGHT}:force_original_aspect_ratio=increase,'
             f'crop={2 * WIDTH}:{2 * HEIGHT},'
             f"zoompan=z='{z}':x='(iw-iw/zoom)/2*(1+{pan[0]}*{step})':"
             f"y='(ih-ih/zoom)/2*(1+{pan[1]}*{step})':d={frames}:s={WIDTH}x{HEIGHT}:fps=30")
    inputs = ['-i', str(image)]
    if overlay:
        # The chain ends unlabelled: _encode appends the colour tags to its last filter.
        inputs += ['-i', str(overlay)]
        graph = graph.replace(':fps=30', ':fps=30[v];[v][1:v]overlay=0:0', 1)
    return _encode([*inputs, '-filter_complex', graph, '-t', str(duration)], out)


def phone_clip(src: Path, out: Path, start: float, length: float, duration: float,
               bg: Path, bezel: Path, crop_top: int = 0, crop_bottom: int = NAV_BAR) -> Path:
    """The whole app screen inside the phone bezel over the product background."""
    x, y, w, h = PHONE_SCREEN
    crop = (f'crop=iw:ih-{crop_top + crop_bottom}:0:{crop_top},'
            if crop_top or crop_bottom else '')
    src_w, src_h = (int(v) for v in subprocess.run(
        ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height',
         '-of', 'csv=p=0', str(src)], capture_output=True, text=True, check=True).stdout.strip().split(','))
    fit_h = round(w * (src_h - crop_top - crop_bottom) / src_w / 2) * 2
    if fit_h >= h:
        # Fill the screen width; a taller recording (status bar kept) loses rows at the bottom.
        fit = f'scale={w}:{fit_h},crop={w}:{h}:0:0,setsar=1[s];'
    else:
        # A recording shortened by a cut button bar is wider than the screen: fit the width (never
        # lose the right edge) and stretch its last rows into the gap, like a gesture-nav strip.
        fit = (f'scale={w}:{fit_h},setsar=1,split[m][e];[e]crop={w}:2:0:{fit_h - 2},'
               f'scale={w}:{h - fit_h},setsar=1[g];[m][g]vstack[s];')
    graph = (f'[1:v]fps=30,trim=start={start}:duration={length},setpts=PTS-STARTPTS,'
             f'setpts={duration / length:.5f}*PTS,{crop}{fit}'
             f'[0:v][s]overlay={x}:{y}[a];[a][2:v]overlay=0:0,fps=30')
    return _encode(['-loop', '1', '-i', str(bg), '-i', str(src), '-loop', '1', '-i', str(bezel),
                    '-filter_complex', graph, '-t', str(duration)], out)
