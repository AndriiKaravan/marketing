"""Voice-over for Reels/Shorts with sentence timing.

Final voice — ElevenLabs (owner, 03.12: one voice per product, model v4); Google Cloud TTS is the
fallback; `say -v Lesya` only for drafts.
"""
from __future__ import annotations

import base64
import html
import subprocess
from pathlib import Path

from tools.publish.secrets import gcloud_env

ENDPOINT = 'https://texttospeech.googleapis.com/v1beta1/text:synthesize'
PROJECT = 'ks-hub-reports'
VOICES = {'uk': ('uk-UA', 'uk-UA-Standard-A'), 'en': ('en-US', 'en-US-Neural2-F')}

ELEVEN_URL = 'https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps'
ELEVEN_KEY_SECRET = 'elevenlabs-api-key'
ELEVEN_MODEL = 'eleven_v4'
# The product's narrator is also its hero's voice, so how-to videos and stories sound the same.
ELEVEN_VOICES = {'duval': 'B31Kx7rXmNnYqp1QWHR2',     # Volodymyr — «Степанович»
                 'medvibe': '2o2uQnlGaNuV3ObRpxXt'}   # Anna Stepanenko — the daughter


def build_ssml(sentences: list[str], aliases: dict[str, str] | None = None) -> str:
    """SSML with a mark per sentence; [aliases] fix how a word is read (MedVibe → «Медвайб»)."""
    def speak(text: str) -> str:
        text = html.escape(text, quote=False)
        for word, alias in (aliases or {}).items():
            text = text.replace(html.escape(word, quote=False),
                                f'<sub alias="{html.escape(alias)}">{html.escape(word, quote=False)}</sub>')
        return text
    body = ''.join(f'<mark name="s{i}"/>{speak(s)} ' for i, s in enumerate(sentences))
    return f'<speak>{body}</speak>'


def cues_from_timepoints(sentences: list[str], timepoints: list[tuple[str, float]],
                         total: float) -> list[tuple[float, float, str]]:
    starts = dict(timepoints)
    times = [starts[f's{i}'] for i in range(len(sentences))] + [total]
    return [(times[i], times[i + 1], s) for i, s in enumerate(sentences)]


def estimate_cues(sentences: list[str], total: float) -> list[tuple[float, float, str]]:
    """Timing by text length, for draft voices that give no marks."""
    weights = [len(s) for s in sentences]
    cues, start = [], 0.0
    for sentence, weight in zip(sentences, weights):
        end = round(start + total * weight / sum(weights), 3)
        cues.append((round(start, 3), end, sentence))
        start = end
    return cues


def _access_token(runner=subprocess.run) -> str:
    result = runner(['gcloud', 'auth', 'print-access-token'], capture_output=True, text=True,
                    env=gcloud_env())
    if result.returncode != 0:
        raise RuntimeError('gcloud auth print-access-token failed')
    return result.stdout.strip()


def synthesize(transport, sentences: list[str], lang: str, out: Path,
               token: str | None = None, aliases: dict[str, str] | None = None
               ) -> list[tuple[str, float]]:
    """Writes an MP3 to [out]; returns sentence marks with their start seconds."""
    language, voice = VOICES[lang]
    body = transport.request('POST', ENDPOINT, headers={
        'Authorization': f'Bearer {token or _access_token()}', 'x-goog-user-project': PROJECT},
        json={'input': {'ssml': build_ssml(sentences, aliases)},
              'voice': {'languageCode': language, 'name': voice},
              'audioConfig': {'audioEncoding': 'MP3', 'speakingRate': 1.05},
              'enableTimePointing': ['SSML_MARK']}).body
    Path(out).write_bytes(base64.b64decode(body['audioContent']))
    return [(p['markName'], float(p['timeSeconds'])) for p in body.get('timepoints', [])]


def draft_voice(sentences: list[str], out: Path, voice: str = 'Lesya') -> Path:
    aiff = Path(out).with_suffix('.aiff')
    subprocess.run(['say', '-v', voice, '-o', str(aiff), ' '.join(sentences)], check=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(aiff), str(out)], check=True)
    aiff.unlink()
    return Path(out)


def eleven_synthesize(transport, sentences: list[str], voice: str, out: Path, key: str,
                      aliases: dict[str, str] | None = None, lang: str = 'uk',
                      model: str = ELEVEN_MODEL) -> list[tuple[str, float]]:
    """Writes an MP3 to [out]; returns (s<i>, start seconds) per sentence from character timing."""
    spoken = []
    for sentence in sentences:
        for word, alias in (aliases or {}).items():
            sentence = sentence.replace(word, alias)
        spoken.append(sentence)
    text = ' '.join(spoken)
    body = transport.request('POST', ELEVEN_URL.format(voice=voice), headers={'xi-api-key': key},
                             json={'text': text, 'model_id': model, 'language_code': lang}).body
    Path(out).write_bytes(base64.b64decode(body['audio_base64']))
    starts = body['alignment']['character_start_times_seconds']
    ends = body['alignment']['character_end_times_seconds']
    marks, offset = [('s0', 0.0)], len(spoken[0]) + 1
    for i, sentence in enumerate(spoken[1:], start=1):
        first = min(offset, len(starts) - 1)
        last = first - 2  # the previous sentence's final character
        # ElevenLabs stretches final punctuation over the whole pause, so its middle is the middle
        # of the pause; cutting at the next letter clipped its onset, heard twice («аа», «ггрейн»).
        if spoken[i - 1][-1] in '.?!…':
            cut = (starts[last] + ends[last]) / 2
        else:
            cut = (ends[last] + starts[first]) / 2
        marks.append((f's{i}', round(cut, 3)))
        offset += len(sentence) + 1
    return marks
