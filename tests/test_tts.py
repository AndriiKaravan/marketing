from __future__ import annotations

import base64
import tempfile
import unittest
from pathlib import Path

from tools import tts
from tools.publish import http


class FakeEleven:
    """Answers like /with-timestamps: one start time per input character, 0.1 s apart."""

    def __init__(self):
        self.calls = []

    def request(self, method, url, headers=None, json=None, data=None, params=None):
        self.calls.append({'url': url, 'headers': headers or {}, 'json': json})
        text = json['text']
        return http.Response(200, {}, {
            'audio_base64': base64.b64encode(b'MP3DATA').decode(),
            'alignment': {'characters': list(text),
                          'character_start_times_seconds': [i * 0.1 for i in range(len(text))],
                          'character_end_times_seconds': [i * 0.1 + 0.1 for i in range(len(text))]}})


class ElevenLabsTest(unittest.TestCase):
    def test_should_write_audio_and_mark_each_sentence_start(self):
        transport = FakeEleven()
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'voice.mp3'
            marks = tts.eleven_synthesize(transport, ['Мам, привіт.', 'MedVibe нагадає.'], 'VOICE', out,
                                          key='KEY', aliases={'MedVibe': 'Медвайб'})
            self.assertEqual(out.read_bytes(), b'MP3DATA')
        call = transport.calls[0]
        self.assertTrue(call['url'].endswith('/v1/text-to-speech/VOICE/with-timestamps'))
        self.assertEqual(call['headers']['xi-api-key'], 'KEY')
        self.assertEqual(call['json']['text'], 'Мам, привіт. Медвайб нагадає.')
        self.assertEqual(call['json']['model_id'], 'eleven_v4')
        self.assertEqual(call['json']['language_code'], 'uk')
        # ElevenLabs stretches the final «.» over the whole pause (here 1.1–1.2 s), so its middle is
        # the middle of the pause. Cutting at the next letter clipped its onset («аа», «ггрейн»).
        self.assertEqual(marks, [('s0', 0.0), ('s1', 1.15)])

    def test_audio_tags_should_not_shift_sentence_marks(self):
        transport = FakeEleven()
        with tempfile.TemporaryDirectory() as tmp:
            marks = tts.eleven_synthesize(transport, ['[sighs] Знову завтра.', 'А тут уже є.'], 'V',
                                          Path(tmp) / 'v.mp3', key='K')
        # «.» of «[sighs] Знову завтра.» spans 2.0–2.1 s.
        self.assertEqual(marks, [('s0', 0.0), ('s1', 2.05)])

    def test_sentence_without_final_punctuation_should_cut_between_words(self):
        transport = FakeEleven()
        with tempfile.TemporaryDirectory() as tmp:
            marks = tts.eleven_synthesize(transport, ['Знову завтра', 'А тут є'], 'V', Path(tmp) / 'v.mp3', key='K')
        # «а» ends at 1.2 s, «А» starts at 1.3 s.
        self.assertEqual(marks, [('s0', 0.0), ('s1', 1.25)])

    def test_cast_should_name_each_product_voice(self):
        self.assertEqual(tts.ELEVEN_VOICES['duval'], 'B31Kx7rXmNnYqp1QWHR2')
        self.assertEqual(tts.ELEVEN_VOICES['medvibe'], '2o2uQnlGaNuV3ObRpxXt')


if __name__ == '__main__':
    unittest.main()
