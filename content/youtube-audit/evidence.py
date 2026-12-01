"""Evidence files for the YouTube API audit form, section 6.

python3 content/youtube-audit/evidence.py
"""
from __future__ import annotations

import html
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.cards import CHROME, FONT, render_html  # noqa: E402

OUT = Path(__file__).resolve().parent
SIZE = (1600, 1000)
SOURCES = ['tools/publish/cli.py', 'tools/publish/youtube.py', 'tools/publish/setup.py',
           'tools/publish/secrets.py', 'tools/publish/http.py', 'tools/package.py']

CSS = (f'html,body{{margin:0;width:{SIZE[0]}px;height:{SIZE[1]}px;background:#FFFFFF;'
       f'font-family:{FONT};color:#131B2E}}'
       'h1{position:absolute;left:60px;top:40px;margin:0;font-size:40px}'
       '.sub{position:absolute;left:60px;top:98px;font-size:22px;color:#55607A}'
       '.box{position:absolute;border:3px solid #4B39C9;border-radius:18px;background:#F4F2FD;'
       'padding:18px 22px;box-sizing:border-box;font-size:21px;line-height:1.35}'
       '.box b{display:block;font-size:24px;margin-bottom:6px}'
       '.g{border-color:#8E97AB;background:#F4F6FA}'
       '.y{border-color:#D93025;background:#FDECEA}'
       '.note{position:absolute;left:60px;bottom:36px;font-size:20px;color:#55607A}'
       'svg{position:absolute;left:0;top:0}')


def _arrow(x1, y1, x2, y2, label='', dy=-16):
    mid = ((x1 + x2) / 2, (y1 + y2) / 2 + dy)
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#131B2E" stroke-width="3" '
            f'marker-end="url(#a)"/>'
            + (f'<text x="{mid[0]}" y="{mid[1]}" font-size="18" text-anchor="middle" '
               f'fill="#131B2E" stroke="#FFFFFF" stroke-width="8" paint-order="stroke">{html.escape(label)}</text>' if label else ''))


def _svg(lines: str) -> str:
    return (f'<svg width="{SIZE[0]}" height="{SIZE[1]}"><defs><marker id="a" markerWidth="12" '
            'markerHeight="12" refX="10" refY="6" orient="auto"><path d="M0,0 L12,6 L0,12 z" '
            f'fill="#131B2E"/></marker></defs>{lines}</svg>')


def _box(x, y, w, h, title, body, cls=''):
    return (f'<div class="box {cls}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">'
            f'<b>{title}</b>{body}</div>')


def architecture() -> str:
    boxes = ''.join([
        _box(60, 170, 360, 250, "Channel owner's Mac",
             'Internal command-line tool<br><code>tools.publish</code> (Python).<br>'
             'Run by hand by the channel owner only. No server, no other users.'),
        _box(620, 170, 400, 250, 'Google Cloud Secret Manager',
             'Project <code>ks-hub-reports</code><br>• OAuth client (installed app)<br>'
             '• Refresh token of our own channel<br>Never stored in files or logs.', 'g'),
        _box(1180, 170, 360, 250, 'Google OAuth 2.0',
             '<code>oauth2.googleapis.com</code><br>Refresh token → short-lived access '
             'token for each upload.', 'g'),
        _box(620, 600, 400, 250, 'YouTube Data API v3',
             '<code>videos.insert</code> (resumable)<br>'
             '<code>channels.list?mine=true</code> — setup only, to confirm the channel.', 'y'),
        _box(1180, 600, 360, 250, 'YouTube channel',
             'Karavan Studio<br>@KaravanStudioDev<br><code>UCbKvTSXV5owWKFo9v-mtZ1A</code>'
             '<br>Our own channel only.', 'y'),
        _box(60, 600, 360, 250, 'Local post package',
             'Our own video (mp4), title, description, and the owner\'s approval line bound to '
             'the content hash.', 'g'),
    ])
    lines = (_arrow(420, 290, 615, 290, 'read secrets')
             + _arrow(1020, 290, 1175, 290, 'refresh token')
             + _arrow(240, 600, 240, 425, 'read package')
             + _arrow(330, 420, 615, 690, 'upload with access token', dy=40)
             + _arrow(1020, 725, 1175, 725, 'video'))
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>'
            '<h1>Karavan Studio Publisher — architecture</h1>'
            '<div class="sub">Internal tool that uploads only our own videos to our own '
            'YouTube channel</div>'
            f'{_svg(lines)}{boxes}'
            '<div class="note">Scopes: youtube.upload, youtube.readonly (channel check only). '
            'Google Cloud project ks-hub-reports (304660520525). About 2–3 uploads per week.</div>'
            '</body></html>')


def user_flow() -> str:
    steps = [
        ('1 · Prepare', 'Video, title and description in a post package.'),
        ('2 · Owner approves', 'Owner reviews the video and text; an approval line bound to '
                               'the content hash is written.'),
        ('3 · Dry run', 'The tool prints the exact request it would send. Nothing is sent.'),
        ('4 · Publish', 'Owner runs the command with --publish and --confirm-id &lt;post id&gt;.'),
        ('5 · Upload', 'Access token from the refresh token → videos.insert (resumable).'),
        ('6 · On the channel', 'The video appears on Karavan Studio. The video id is logged so '
                               'it is never uploaded twice.'),
    ]
    boxes, lines = '', ''
    for i, (title, body) in enumerate(steps):
        x = 60 + (i % 3) * 510
        y = 180 if i < 3 else 540
        boxes += _box(x, y, 450, 200, title, body, 'y' if i in (4, 5) else '')
        if i in (0, 1, 3, 4):
            lines += _arrow(x + 450, y + 100, x + 505, y + 100)
    lines += _arrow(1300, 380, 290, 535)
    setup = _box(60, 830, 1480, 130, 'One-time setup',
                 'Owner signs in on the Google consent screen → the tool checks channels.list'
                 '?mine=true and saves the refresh token only if the channel is '
                 'UCbKvTSXV5owWKFo9v-mtZ1A.', 'g')
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}'
            '.box{height:auto}</style></head><body>'
            '<h1>Karavan Studio Publisher — user flow</h1>'
            '<div class="sub">One user: the channel owner. Every upload is approved by hand.</div>'
            f'{_svg(lines)}{boxes}{setup}</body></html>')


def _print_pdf(page: str, out: Path) -> Path:
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / 'page.html'
        src.write_text(page, encoding='utf-8')
        subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--no-pdf-header-footer',
                        '--allow-file-access-from-files', f'--user-data-dir={tmp}/profile',
                        f'--print-to-pdf={out}', src.as_uri()],
                       check=True, capture_output=True, timeout=120)
    return out


DOC_CSS = ('body{font-family:-apple-system,Helvetica,sans-serif;margin:40px;color:#131B2E;'
           'font-size:14px;line-height:1.5}h1{font-size:22px}h2{font-size:16px;margin-top:24px}'
           'img{max-width:100%;border:1px solid #C9CEDA;margin:8px 0;page-break-inside:avoid}')


def terms_pdf(out: Path) -> Path:
    page = (f'<!doctype html><html><head><meta charset="utf-8"><style>{DOC_CSS}</style></head><body>'
            '<h1>Karavan Studio Publisher — terms of use</h1>'
            '<p>Karavan Studio Publisher is an internal command-line tool of Karavan Studio '
            '(https://karavanstudio.dev). It is used only by the owner of the Karavan Studio YouTube '
            'channel (@KaravanStudioDev, UCbKvTSXV5owWKFo9v-mtZ1A) to upload the studio\'s own videos '
            'to that channel. It is not distributed, sold or offered to anyone else, so it has no '
            'end users and no separate end-user terms of service.</p>'
            '<h2>Rules the tool follows</h2><ul>'
            '<li>Use of YouTube API Services is subject to the YouTube API Services Terms of Service '
            '(https://developers.google.com/youtube/terms/api-services-terms-of-service) and the YouTube '
            'Terms of Service (https://www.youtube.com/t/terms).</li>'
            '<li>Only videos we own are uploaded, and only after the channel owner approves each one.</li>'
            '<li>No data of other YouTube users, videos or channels is accessed or stored.</li>'
            '<li>Personal data handling is described in our privacy policy: '
            'https://karavanstudio.dev/en/site-privacy.html (section 11, YouTube API Services), which '
            'links to the Google Privacy Policy (https://policies.google.com/privacy).</li>'
            '<li>Access can be revoked at any time at '
            'https://security.google.com/settings/security/permissions.</li></ul>'
            '</body></html>')
    return _print_pdf(page, out)


def conditional_pdf(out: Path, screencast: str, video_id: str = '') -> Path:
    shots = sorted((OUT / 'shots').glob('*.png')) if (OUT / 'shots').exists() else []
    figures = ''.join(f'<h2>{html.escape(p.stem.replace("-", " "))}</h2><img src="{p.as_uri()}">'
                      for p in shots)
    link = (f'<p><b>End-to-end screencast:</b> <a href="{html.escape(screencast)}">'
            f'{html.escape(screencast)}</a> — sign-in on the Google consent screen, channel check, '
            'dry run, real upload of a demo Short, and the uploaded video in YouTube Studio.</p>'
            if screencast else '')
    if video_id:
        link += (f'<p><b>Video uploaded by the tool in the screencast:</b> id {html.escape(video_id)} '
                 '(private, because the project is not audited yet).</p>')
    page = (f'<!doctype html><html><head><meta charset="utf-8"><style>{DOC_CSS}</style></head><body>'
            '<h1>Karavan Studio Publisher — OAuth flow and upload evidence</h1>'
            f'{link}'
            + ('<p>Screenshots below: OAuth consent screen with scopes, the tool confirming the '
               'channel, and where access can be revoked.</p>' if shots else '')
            + '<p>Access can be revoked at any time at '
            'https://security.google.com/settings/security/permissions. '
            'The complete upload script is in upload-script.pdf.</p>'
            f'{figures}</body></html>')
    return _print_pdf(page, out)


def source_pdf(out: Path, screencast: str = '') -> Path:
    parts = []
    for rel in SOURCES:
        code = html.escape((ROOT / rel).read_text(encoding='utf-8'))
        parts.append(f'<h2>{rel}</h2><pre>{code}</pre>')
    page = ('<!doctype html><html><head><meta charset="utf-8"><style>'
            'body{font-family:-apple-system,Helvetica,sans-serif;margin:28px;color:#131B2E}'
            'h1{font-size:20px}h2{font-size:14px;margin-top:22px;page-break-before:auto}'
            'pre{font-family:Menlo,monospace;font-size:8.5px;white-space:pre-wrap;'
            'border-left:3px solid #4B39C9;padding-left:10px}</style></head><body>'
            '<h1>Karavan Studio Publisher — complete upload script</h1>'
            '<p>Entry point: <code>python3 -m tools.publish.cli &lt;post dir&gt; --network youtube '
            '--publish --confirm-id &lt;post id&gt;</code>. One-time sign-in: '
            '<code>python3 -m tools.publish.setup youtube</code>. Secrets are read from Google '
            'Cloud Secret Manager at run time; none are in this code.</p>'
            + (f'<p><b>End-to-end screencast:</b> <a href="{html.escape(screencast)}">'
               f'{html.escape(screencast)}</a></p>' if screencast else '')
            + ''.join(parts) + '</body></html>')
    return _print_pdf(page, out)


if __name__ == '__main__':
    print(render_html(architecture(), OUT / 'architecture-diagram.png', SIZE))
    print(render_html(user_flow(), OUT / 'user-flow-diagram.png', SIZE))
    print(source_pdf(OUT / 'upload-script.pdf', sys.argv[1] if len(sys.argv) > 1 else ''))
    print(terms_pdf(OUT / 'terms-of-service.pdf'))
    # Pass the unlisted screencast URL as the first argument once it exists.
    print(conditional_pdf(OUT / 'oauth-and-upload-evidence.pdf', sys.argv[1] if len(sys.argv) > 1 else '',
                          sys.argv[2] if len(sys.argv) > 2 else ''))
