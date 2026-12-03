from __future__ import annotations

import base64
import tempfile
import unittest
from pathlib import Path

from tools import illustrate
from tools.publish import http


class FakeVertex:
    def __init__(self, reply):
        self.reply = reply
        self.calls = []

    def request(self, method, url, headers=None, json=None, data=None, params=None):
        self.calls.append({'url': url, 'headers': headers or {}, 'json': json})
        return http.Response(200, {}, self.reply)


IMAGE_REPLY = {'candidates': [{'content': {'parts': [
    {'inlineData': {'mimeType': 'image/png', 'data': base64.b64encode(b'PNG').decode()}}]}}]}


class IllustrateTest(unittest.TestCase):
    def test_request_should_put_reference_images_before_the_prompt_and_ask_for_9_16(self):
        fake = FakeVertex(IMAGE_REPLY)
        with tempfile.TemporaryDirectory() as tmp:
            ref = Path(tmp) / 'hero.png'
            ref.write_bytes(b'REF')
            path = illustrate.generate(fake, 'scene', Path(tmp) / 'out.png', refs=[ref], token='T')
            self.assertEqual(path.read_bytes(), b'PNG')
        call = fake.calls[0]
        parts = call['json']['contents'][0]['parts']
        self.assertEqual(parts[0]['inlineData'], {'mimeType': 'image/png',
                                                  'data': base64.b64encode(b'REF').decode()})
        self.assertEqual(parts[-1], {'text': 'scene'})
        self.assertEqual(call['json']['generationConfig'],
                         {'responseModalities': ['IMAGE'], 'imageConfig': {'aspectRatio': '9:16'}})
        self.assertEqual(call['headers']['Authorization'], 'Bearer T')
        self.assertEqual(call['url'], illustrate.MODEL_URL)

    def test_reply_without_image_should_raise_and_write_nothing(self):
        fake = FakeVertex({'candidates': [{'finishReason': 'IMAGE_SAFETY',
                                           'content': {'parts': [{'text': 'no'}]}}]})
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'out.png'
            with self.assertRaises(RuntimeError) as caught:
                illustrate.generate(fake, 'x', out, token='T')
            self.assertFalse(out.exists())
        self.assertIn('IMAGE_SAFETY', str(caught.exception))

    def test_scene_prompt_should_carry_hero_scene_and_rules(self):
        prompt = illustrate.scene_prompt('HERO', 'SCENE')
        self.assertIn('HERO', prompt)
        self.assertIn('SCENE', prompt)
        self.assertIn('No text', prompt)
        self.assertIn('not resembling any real person', prompt)
        self.assertIn('Russian', prompt)


if __name__ == '__main__':
    unittest.main()
