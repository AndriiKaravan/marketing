from __future__ import annotations

import base64
import json
import unittest
from pathlib import Path

from tools.ads import ops
from tools.ads.changes import Change

FIXTURES = Path(__file__).parent / 'fixtures' / 'ads'
CID = '6403449378'
MV = 'App MedVibe Android'
GC = 'App GC Android'


def _rows(name: str) -> list[dict]:
    return [r for chunk in json.loads((FIXTURES / f'{name}.json').read_text()) for r in chunk.get('results', [])]


def _state() -> ops.AccountState:
    return ops.parse_state(CID, {'ads': _rows('state'), 'assets': _rows('assets'), 'criteria': _rows('criteria')})


def _build(*operations) -> list[dict]:
    return ops.build(Change(id='t', root=FIXTURES, operations=list(operations)), _state(),
                     read_bytes=lambda path: b'PNG' + path.name.encode())


def _ad_updates(result: list[dict]) -> list[dict]:
    return [o['adOperation'] for o in result if 'adOperation' in o]


class OpsTest(unittest.TestCase):
    def test_state_should_hold_both_campaigns_with_their_ads(self):
        state = _state()
        self.assertEqual(len(state.campaigns[MV].ads), 1)
        self.assertEqual(len(state.campaigns[MV].ads[0].app_ad['headlines']), 5)
        self.assertTrue(state.campaigns[GC].criteria)

    def test_remove_then_add_headlines_should_emit_one_update_with_final_list(self):
        result = _build({'type': 'remove_assets', 'campaign': MV, 'headlines': ['MedVibe: ліки та фітнес']},
                        {'type': 'add_assets', 'campaign': MV, 'headlines': ['Ліки для мами й тата вчасно']})
        updates = _ad_updates(result)
        self.assertEqual(len(updates), 1)
        texts = [h['text'] for h in updates[0]['update']['appAd']['headlines']]
        self.assertNotIn('MedVibe: ліки та фітнес', texts)
        self.assertEqual(texts[-1], 'Ліки для мами й тата вчасно')
        self.assertEqual(updates[0]['updateMask'], 'app_ad.headlines')

    def test_sixth_headline_should_raise(self):
        with self.assertRaisesRegex(ValueError, 'headlines'):
            _build({'type': 'add_assets', 'campaign': MV, 'headlines': ['Шостий']})

    def test_remove_missing_text_should_raise(self):
        with self.assertRaisesRegex(ValueError, 'Немає такого'):
            _build({'type': 'remove_assets', 'campaign': MV, 'descriptions': ['Немає такого']})

    def test_image_should_become_temp_asset_before_the_ad_update(self):
        result = _build({'type': 'add_assets', 'campaign': GC, 'images': ['x.png']})
        create = result[0]['assetOperation']['create']
        self.assertEqual(create['resourceName'], f'customers/{CID}/assets/-1')
        self.assertEqual(create['imageAsset']['data'], base64.b64encode(b'PNGx.png').decode())
        images = [i['asset'] for i in _ad_updates(result)[0]['update']['appAd']['images']]
        self.assertEqual(images[-1], f'customers/{CID}/assets/-1')

    def test_remove_image_by_name_should_drop_its_asset(self):
        name = 'ad_fitness_real_9x16_1788356982301_1:1.jpg'
        resource = next(r for r, a in _state().assets.items() if a.name == name)
        update = _ad_updates(_build({'type': 'remove_assets', 'campaign': MV, 'images': [name]}))[0]
        self.assertNotIn(resource, [i['asset'] for i in update['update']['appAd']['images']])
        self.assertEqual(update['updateMask'], 'app_ad.images')

    def test_youtube_video_should_become_asset(self):
        result = _build({'type': 'add_assets', 'campaign': MV, 'youtube': ['Ttahdl9cpvs']})
        self.assertEqual(result[0]['assetOperation']['create']['youtubeVideoAsset'], {'youtubeVideoId': 'Ttahdl9cpvs'})
        self.assertEqual(_ad_updates(result)[0]['updateMask'], 'app_ad.youtube_videos')

    def test_known_youtube_video_should_reuse_its_asset(self):
        result = _build({'type': 'add_assets', 'campaign': MV, 'youtube': ['wODpIpbZpT4']})
        self.assertFalse(any('assetOperation' in o for o in result))

    def test_create_campaign_should_emit_budget_then_campaign_in_micros(self):
        result = _build({'type': 'create_campaign', 'name': 'App GC PL', 'app_id': 'com.amlltd.duval',
                         'store': 'GOOGLE_APP_STORE', 'goal': 'installs', 'conversion_action': None,
                         'geo': [2616], 'languages': [1030], 'daily_budget_usd': 5.0, 'target_cpa_usd': 0.3,
                         'status': 'PAUSED', 'assets': {'headlines': ['A'], 'descriptions': ['B']}})
        self.assertEqual(result[0]['campaignBudgetOperation']['create']['amountMicros'], '5000000')
        campaign = result[1]['campaignOperation']['create']
        self.assertEqual(campaign['campaignBudget'], result[0]['campaignBudgetOperation']['create']['resourceName'])
        self.assertEqual(campaign['targetCpa'], {'targetCpaMicros': '300000'})
        self.assertEqual(campaign['status'], 'PAUSED')
        self.assertEqual(campaign['appCampaignSetting']['biddingStrategyGoalType'],
                         'OPTIMIZE_INSTALLS_TARGET_INSTALL_COST')
        kinds = [next(iter(o)) for o in result]
        self.assertEqual(kinds[-1], 'adGroupAdOperation')
        self.assertEqual(kinds.count('campaignCriterionOperation'), 2)

    def test_set_languages_should_remove_extra_and_add_missing(self):
        result = _build({'type': 'set_languages', 'campaign': MV, 'ids': [1036, 1000]})
        removes = [o['campaignCriterionOperation']['remove'] for o in result
                   if 'remove' in o['campaignCriterionOperation']]
        creates = [o['campaignCriterionOperation']['create'] for o in result
                   if 'create' in o['campaignCriterionOperation']]
        self.assertEqual(removes, [f'customers/{CID}/campaignCriteria/24126863460~1031'])
        self.assertEqual([c['language']['languageConstant'] for c in creates], ['languageConstants/1000'])

    def test_status_operations_should_target_the_campaign(self):
        result = _build({'type': 'pause', 'campaign': GC}, {'type': 'enable', 'campaign': MV},
                        {'type': 'remove_campaign', 'campaign': GC})
        self.assertEqual(result[0]['campaignOperation']['update']['status'], 'PAUSED')
        self.assertEqual(result[1]['campaignOperation']['update']['status'], 'ENABLED')
        self.assertEqual(result[0]['campaignOperation']['updateMask'], 'status')
        self.assertTrue(result[2]['campaignOperation']['remove'].endswith('/campaigns/' +
                                                                         _state().campaigns[GC].resource.split('/')[-1]))

    def test_money_operations_should_use_micros(self):
        result = _build({'type': 'set_budget', 'campaign': GC, 'daily_budget_usd': 7.5},
                        {'type': 'set_target', 'campaign': GC, 'target_cpa_usd': 0.25})
        self.assertEqual(result[0]['campaignBudgetOperation']['update']['amountMicros'], '7500000')
        self.assertEqual(result[1]['campaignOperation']['update']['targetCpa'], {'targetCpaMicros': '250000'})

    def test_unknown_campaign_should_raise_value_error(self):
        with self.assertRaisesRegex(ValueError, 'Nope'):
            _build({'type': 'pause', 'campaign': 'Nope'})


if __name__ == '__main__':
    unittest.main()
