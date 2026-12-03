"""Scene illustrations for the cartoon series: Vertex AI Gemini image with the hero as a reference.

The approved hero picture (assets/heroes/) goes in with every scene so the character stays the same.
"""
from __future__ import annotations

import base64
from pathlib import Path

MODEL_URL = ('https://aiplatform.googleapis.com/v1/projects/ks-hub-reports/locations/global/'
             'publishers/google/models/gemini-2.5-flash-image:generateContent')
PROJECT = 'ks-hub-reports'

STYLE = ('Same warm 2D illustrated animation style as the reference image, soft shading, clean outlines. '
         'Vertical 9:16 frame.')
RULES = ('No text, letters, numbers or logos anywhere in the image; any screen or paper shows only abstract '
         'lines. Fictional character, not resembling any real person. No Russian vehicles, symbols or brands; '
         'vehicles carry no brand marks.')

STEPANOVYCH = ('Keep exactly the same man as in the reference image: Stepanovych, a Ukrainian farmer about 55, '
               'grey moustache, navy cap, checked flannel shirt, dark green quilted vest, jeans.')


def scene_prompt(hero: str, scene: str) -> str:
    return f'{hero} {scene} {STYLE} {RULES}'


def generate(transport, prompt: str, out: Path, refs=(), token: str | None = None) -> Path:
    """Writes the generated PNG to [out]; raises when Gemini answers without an image."""
    if token is None:
        from tools.tts import _access_token
        token = _access_token()
    parts = [{'inlineData': {'mimeType': 'image/png', 'data': base64.b64encode(Path(r).read_bytes()).decode()}}
             for r in refs]
    parts.append({'text': prompt})
    body = transport.request('POST', MODEL_URL, headers={
        'Authorization': f'Bearer {token}', 'x-goog-user-project': PROJECT}, json={
        'contents': [{'role': 'user', 'parts': parts}],
        'generationConfig': {'responseModalities': ['IMAGE'], 'imageConfig': {'aspectRatio': '9:16'}}}).body or {}
    for candidate in body.get('candidates', []):
        for part in candidate.get('content', {}).get('parts', []):
            if 'inlineData' in part:
                Path(out).parent.mkdir(parents=True, exist_ok=True)
                Path(out).write_bytes(base64.b64decode(part['inlineData']['data']))
                return Path(out)
    reasons = [c.get('finishReason', '?') for c in body.get('candidates', [])] or ['no candidates']
    raise RuntimeError(f'no image from Gemini: {", ".join(reasons)}')
