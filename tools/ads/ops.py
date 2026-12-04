"""Builds one atomic googleAds:mutate request from a change file and the current account state."""
from __future__ import annotations

import base64
import copy
from dataclasses import dataclass, field
from pathlib import Path

from tools.ads.changes import Change, MAX_MEDIA, MAX_TEXTS

STATE_QUERIES = {
    'ads': ("SELECT campaign.resource_name, campaign.name, campaign.campaign_budget, ad_group.resource_name, "
            "ad_group_ad.resource_name, ad_group_ad.ad.resource_name, ad_group_ad.ad.app_ad.headlines, "
            "ad_group_ad.ad.app_ad.descriptions, ad_group_ad.ad.app_ad.images, ad_group_ad.ad.app_ad.youtube_videos "
            "FROM ad_group_ad WHERE campaign.status != 'REMOVED' AND ad_group_ad.status != 'REMOVED'"),
    'campaigns': ("SELECT campaign.resource_name, campaign.name, campaign.campaign_budget FROM campaign "
                  "WHERE campaign.status != 'REMOVED'"),
    'assets': ("SELECT asset.resource_name, asset.name, asset.type, asset.youtube_video_asset.youtube_video_id "
               "FROM asset WHERE asset.type IN ('IMAGE', 'YOUTUBE_VIDEO')"),
    'criteria': ("SELECT campaign.name, campaign_criterion.resource_name, campaign_criterion.type, "
                 "campaign_criterion.location.geo_target_constant, campaign_criterion.language.language_constant "
                 "FROM campaign_criterion WHERE campaign.status != 'REMOVED' "
                 "AND campaign_criterion.type IN ('LOCATION', 'LANGUAGE')"),
}

_TEXT_FIELDS = {'headlines': 'headlines', 'descriptions': 'descriptions'}
_MEDIA_FIELDS = {'images': 'images', 'youtube': 'youtubeVideos'}
_MASK = {'headlines': 'app_ad.headlines', 'descriptions': 'app_ad.descriptions',
         'images': 'app_ad.images', 'youtubeVideos': 'app_ad.youtube_videos'}
_LIMITS = {'headlines': MAX_TEXTS, 'descriptions': MAX_TEXTS, 'images': MAX_MEDIA, 'youtubeVideos': MAX_MEDIA}
_GOALS = {'installs': 'OPTIMIZE_INSTALLS_TARGET_INSTALL_COST',
          'in_app_action': 'OPTIMIZE_IN_APP_CONVERSIONS_TARGET_CONVERSION_COST'}


@dataclass
class AdInfo:
    resource: str
    app_ad: dict


@dataclass
class Criterion:
    resource: str
    kind: str  # LOCATION or LANGUAGE
    id: int


@dataclass
class CampaignInfo:
    resource: str
    budget_resource: str
    ads: list = field(default_factory=list)
    criteria: list = field(default_factory=list)


@dataclass
class AssetInfo:
    name: str
    video_id: str | None


@dataclass
class AccountState:
    customer: str
    campaigns: dict
    assets: dict


def parse_state(customer: str, results: dict) -> AccountState:
    campaigns: dict = {}
    for row in results.get('campaigns', []) + results.get('ads', []):
        c = row['campaign']
        campaigns.setdefault(c['name'], CampaignInfo(c['resourceName'], c.get('campaignBudget', '')))
    for row in results.get('ads', []):
        ad = row['adGroupAd']['ad']
        campaigns[row['campaign']['name']].ads.append(AdInfo(ad['resourceName'], ad.get('appAd', {})))
    for row in results.get('criteria', []):
        info = campaigns.get(row['campaign']['name'])
        if info is None:
            continue
        crit = row['campaignCriterion']
        constant = (crit.get('location', {}).get('geoTargetConstant')
                    or crit.get('language', {}).get('languageConstant'))
        info.criteria.append(Criterion(crit['resourceName'], crit['type'], int(constant.split('/')[-1])))
    assets = {row['asset']['resourceName']: AssetInfo(row['asset'].get('name', ''),
                                                      row['asset'].get('youtubeVideoAsset', {}).get('youtubeVideoId'))
              for row in results.get('assets', [])}
    return AccountState(customer, campaigns, assets)


class _Builder:
    def __init__(self, change: Change, state: AccountState, read_bytes):
        self.change, self.state, self.read_bytes = change, state, read_bytes
        self.customer = state.customer
        self.out: list[dict] = []
        self.temp = 0
        self.ads: dict = {}  # ad resource -> working copy of app_ad
        self.changed: dict = {}  # ad resource -> set of changed appAd fields

    def temp_name(self, kind: str) -> str:
        self.temp += 1
        return f'customers/{self.customer}/{kind}/-{self.temp}'

    def campaign(self, name: str) -> CampaignInfo:
        if name not in self.state.campaigns:
            raise ValueError(f'unknown campaign {name!r}')
        return self.state.campaigns[name]

    def run(self) -> list[dict]:
        for op in self.change.operations:
            getattr(self, f'op_{op["type"]}')(op)
        for resource, fields in self.ads.items():
            changed = sorted(self.changed[resource], key=list(_MASK).index)
            for name in changed:
                if len(fields[name]) > _LIMITS[name]:
                    raise ValueError(f'{len(fields[name])} {name} on {resource}, max {_LIMITS[name]}')
            update = {'resourceName': resource, 'appAd': {name: fields[name] for name in changed}}
            self.out.append({'adOperation': {'update': update, 'updateMask': ','.join(_MASK[n] for n in changed)}})
        return self.out

    def working_ads(self, campaign: str) -> list[tuple[str, dict]]:
        result = []
        for ad in self.campaign(campaign).ads:
            if ad.resource not in self.ads:
                self.ads[ad.resource] = copy.deepcopy({k: ad.app_ad.get(k, []) for k in _MASK})
                self.changed[ad.resource] = set()
            result.append((ad.resource, self.ads[ad.resource]))
        return result

    def image_asset(self, path: str) -> str:
        name = self.temp_name('assets')
        data = base64.b64encode(self.read_bytes(self.change.root / path)).decode()
        self.out.append({'assetOperation': {'create': {'resourceName': name, 'name': Path(path).name,
                                                       'type': 'IMAGE', 'imageAsset': {'data': data}}}})
        return name

    def video_asset(self, video_id: str) -> str:
        for resource, asset in self.state.assets.items():
            if asset.video_id == video_id:
                return resource
        name = self.temp_name('assets')
        self.out.append({'assetOperation': {'create': {'resourceName': name, 'type': 'YOUTUBE_VIDEO',
                                                       'youtubeVideoAsset': {'youtubeVideoId': video_id}}}})
        return name

    def new_assets(self, op: dict) -> dict:
        return {'headlines': [{'text': t} for t in op.get('headlines', [])],
                'descriptions': [{'text': t} for t in op.get('descriptions', [])],
                'images': [{'asset': self.image_asset(p)} for p in op.get('images', [])],
                'youtubeVideos': [{'asset': self.video_asset(v)} for v in op.get('youtube', [])]}

    def op_add_assets(self, op: dict) -> None:
        added = self.new_assets(op)
        for resource, fields in self.working_ads(op['campaign']):
            for name, items in added.items():
                if items:
                    fields[name] = fields[name] + items
                    self.changed[resource].add(name)

    def op_remove_assets(self, op: dict) -> None:
        for resource, fields in self.working_ads(op['campaign']):
            for key, name in {**_TEXT_FIELDS, **_MEDIA_FIELDS}.items():
                for wanted in op.get(key, []):
                    match = [i for i in fields[name] if self._matches(i, wanted)]
                    if not match:
                        raise ValueError(f'{op["campaign"]}: no {key[:-1]} {wanted!r} to remove')
                    fields[name] = [i for i in fields[name] if not self._matches(i, wanted)]
                    self.changed[resource].add(name)

    def _matches(self, item: dict, wanted: str) -> bool:
        if 'text' in item:
            return item['text'] == wanted
        asset = self.state.assets.get(item['asset'])
        return item['asset'] == wanted or (asset is not None and wanted in (asset.name, asset.video_id))

    def campaign_update(self, name: str, fields: dict, mask: str) -> None:
        update = {'resourceName': self.campaign(name).resource, **fields}
        self.out.append({'campaignOperation': {'update': update, 'updateMask': mask}})

    def op_pause(self, op: dict) -> None:
        self.campaign_update(op['campaign'], {'status': 'PAUSED'}, 'status')

    def op_enable(self, op: dict) -> None:
        self.campaign_update(op['campaign'], {'status': 'ENABLED'}, 'status')

    def op_remove_campaign(self, op: dict) -> None:
        self.out.append({'campaignOperation': {'remove': self.campaign(op['campaign']).resource}})

    def op_set_budget(self, op: dict) -> None:
        update = {'resourceName': self.campaign(op['campaign']).budget_resource,
                  'amountMicros': _micros(op['daily_budget_usd'])}
        self.out.append({'campaignBudgetOperation': {'update': update, 'updateMask': 'amount_micros'}})

    def op_set_target(self, op: dict) -> None:
        self.campaign_update(op['campaign'], {'targetCpa': {'targetCpaMicros': _micros(op['target_cpa_usd'])}},
                             'target_cpa.target_cpa_micros')

    def op_set_geo(self, op: dict) -> None:
        self._set_criteria(op['campaign'], 'LOCATION', op['ids'])

    def op_set_languages(self, op: dict) -> None:
        self._set_criteria(op['campaign'], 'LANGUAGE', op['ids'])

    def _set_criteria(self, name: str, kind: str, ids: list) -> None:
        info = self.campaign(name)
        current = {c.id: c for c in info.criteria if c.kind == kind}
        for cid, crit in current.items():
            if cid not in ids:
                self.out.append({'campaignCriterionOperation': {'remove': crit.resource}})
        for cid in ids:
            if cid not in current:
                self.out.append({'campaignCriterionOperation': {'create': _criterion(info.resource, kind, cid)}})

    def op_create_campaign(self, op: dict) -> None:
        budget = self.temp_name('campaignBudgets')
        self.out.append({'campaignBudgetOperation': {'create': {
            'resourceName': budget, 'name': f'{op["name"]} budget', 'explicitlyShared': False,
            'amountMicros': _micros(op['daily_budget_usd']), 'deliveryMethod': 'STANDARD'}}})
        campaign = self.temp_name('campaigns')
        setting = {'appId': op['app_id'], 'appStore': op['store'], 'biddingStrategyGoalType': _GOALS[op['goal']]}
        body = {'resourceName': campaign, 'name': op['name'], 'status': op.get('status', 'PAUSED'),
                'campaignBudget': budget, 'advertisingChannelType': 'MULTI_CHANNEL',
                'advertisingChannelSubType': 'APP_CAMPAIGN', 'appCampaignSetting': setting,
                'targetCpa': {'targetCpaMicros': _micros(op['target_cpa_usd'])},
                'containsEuPoliticalAdvertising': 'DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING'}
        if op.get('conversion_action'):
            body['selectiveOptimization'] = {'conversionActions': [op['conversion_action']]}
        self.out.append({'campaignOperation': {'create': body}})
        for cid in op.get('geo', []):
            self.out.append({'campaignCriterionOperation': {'create': _criterion(campaign, 'LOCATION', cid)}})
        for cid in op.get('languages', []):
            self.out.append({'campaignCriterionOperation': {'create': _criterion(campaign, 'LANGUAGE', cid)}})
        group = self.temp_name('adGroups')
        self.out.append({'adGroupOperation': {'create': {'resourceName': group, 'name': f'{op["name"]} group',
                                                         'campaign': campaign, 'status': 'ENABLED'}}})
        app_ad = {k: v for k, v in self.new_assets(op.get('assets', {})).items() if v}
        self.out.append({'adGroupAdOperation': {'create': {'adGroup': group, 'status': 'ENABLED',
                                                           'ad': {'appAd': app_ad}}}})


def _criterion(campaign: str, kind: str, cid: int) -> dict:
    if kind == 'LOCATION':
        return {'campaign': campaign, 'location': {'geoTargetConstant': f'geoTargetConstants/{cid}'}}
    return {'campaign': campaign, 'language': {'languageConstant': f'languageConstants/{cid}'}}


def _micros(usd) -> str:
    return str(round(float(usd) * 1_000_000))


def build(change: Change, state: AccountState, read_bytes=Path.read_bytes) -> list[dict]:
    return _Builder(change, state, read_bytes).run()
