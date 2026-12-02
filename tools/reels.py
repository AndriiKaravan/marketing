"""Reels/Shorts from the owner's screen recordings: 9:16, burned-in captions, voice + quiet music.

Local ffmpeg has no libass/drawtext, so captions are transparent PNG overlays.
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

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
# Phone layout (owner's choice 02.12): chip at the platform header line, headline caption,
# then the whole app screen in a phone bezel; the bezel matches the screen's aspect so nothing is cut.
# Top margin = iPhone safe area (notch / Dynamic Island + clock, ~130 of 1920), owner 02.12.
CHIP_Y = 130
HEADER_Y = (196, 366)
BEZEL = 16
SCREEN_RADIUS = 64
# x, y, w, h (even for yuv420p); 756/1482 ≈ 1080/2115 = recording minus status bar (90) and Android button bar (135).
PHONE_SCREEN = (162, 391, 756, 1482)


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
    """Headline-style caption between the product chip and the phone, centred over the phone."""
    image = Image.new('RGBA', (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(FONT, size)
    lines = _wrap(draw, text, font, WIDTH - 140)
    line_h = round(size * 1.18)
    top = HEADER_Y[0] + (HEADER_Y[1] - HEADER_Y[0] - line_h * len(lines)) // 2
    for i, line in enumerate(lines):
        w = draw.textlength(line, font=font)
        draw.text(((WIDTH - w) / 2, top + i * line_h), line, font=font, fill=(19, 27, 46, 255))
    image.save(out)
    return Path(out)


def phone_layers(product: str, palette: str, out_dir: Path) -> tuple[Path, Path]:
    """Background (product colours, chip, studio mark, phone shadow) and a bezel with a screen hole."""
    from tools import cards
    x, y, w, h = PHONE_SCREEN
    ox, oy, ow, oh = x - BEZEL, y - BEZEL, w + 2 * BEZEL, h + 2 * BEZEL
    accent = cards.PALETTES[palette]['accent']
    bg_body = (f'<div class="head"><img class="mark" src="{cards.LOGO.as_uri()}">'
               f'<div class="chip">{product}</div></div><div class="shadow"></div>')
    bg_css = (f'.head{{position:absolute;left:0;right:0;top:{CHIP_Y}px;display:flex;justify-content:center;'
              f'align-items:center;gap:14px}}'
              f'.chip{{padding:10px 24px;border-radius:999px;'
              f'background:rgba(255,255,255,.75);color:{accent};font-weight:800;font-size:32px}}'
              f'.mark{{width:52px;height:52px}}'
              f'.shadow{{position:absolute;left:{ox}px;top:{oy}px;width:{ow}px;height:{oh}px;border-radius:{SCREEN_RADIUS + BEZEL}px;'
              f'box-shadow:0 30px 80px rgba(19,27,46,.35)}}')
    bezel_page = ('<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;width:1080px;'
                  'height:1920px;background:transparent;position:relative;overflow:hidden}'
                  f'.b{{position:absolute;left:{ox}px;top:{oy}px;width:{ow}px;height:{oh}px;box-sizing:border-box;'
                  f'border:{BEZEL}px solid #131B2E;border-radius:{SCREEN_RADIUS + BEZEL}px}}</style></head><body><div class="b"></div>'
                  '</body></html>')
    out_dir = Path(out_dir)
    bg = cards.render_html(cards._page(bg_body, (WIDTH, HEIGHT), bg_css, palette), out_dir / 'phone_bg.png',
                           (WIDTH, HEIGHT))
    ring = cards.render_html(bezel_page, out_dir / 'phone_ring.png', (WIDTH, HEIGHT), transparent=True)
    # Top layer = background + bezel with a rounded screen hole, so the video's square corners never show.
    top = Image.open(bg).convert('RGBA')
    top.alpha_composite(Image.open(ring).convert('RGBA'))
    hole = Image.new('L', (WIDTH, HEIGHT), 255)
    ImageDraw.Draw(hole).rounded_rectangle((x, y, x + w - 1, y + h - 1), radius=SCREEN_RADIUS, fill=0)
    top.putalpha(hole)
    bezel = out_dir / 'phone_top.png'
    top.save(bezel)
    return bg, bezel


def phone_clip(src: Path, out: Path, start: float, length: float, duration: float,
               bg: Path, bezel: Path, crop_top: int = 90, crop_bottom: int = 135) -> Path:
    """The whole app screen inside the phone bezel over the product background."""
    x, y, w, h = PHONE_SCREEN
    crop = (f'crop=iw:ih-{crop_top + crop_bottom}:0:{crop_top},'
            if crop_top or crop_bottom else '')
    graph = (f'[1:v]fps=30,trim=start={start}:duration={length},setpts=PTS-STARTPTS,'
             f'setpts={duration / length:.5f}*PTS,{crop}'
             # Fill the screen width; a taller recording (status bar kept) loses rows at the bottom.
             f'scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}:0:0,setsar=1[s];'
             f'[0:v][s]overlay={x}:{y}[a];[a][2:v]overlay=0:0,fps=30')
    return _encode(['-loop', '1', '-i', str(bg), '-i', str(src), '-loop', '1', '-i', str(bezel),
                    '-filter_complex', graph, '-t', str(duration)], out)
