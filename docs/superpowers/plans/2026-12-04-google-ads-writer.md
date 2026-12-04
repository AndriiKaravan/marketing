# Google Ads Writer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A CLI in the marketing repo that applies Google Ads changes described in a JSON file — campaigns, App ads, texts, images, YouTube videos, geo, languages, status — with money values allowed only when the owner approved them.

**Architecture:** `ads/changes/<id>.json` → `tools/ads/changes.py` (load + local checks) → `tools/ads/guard.py` (money vs `ads/budgets.json`) → `tools/ads/ops.py` (build one atomic `googleAds:mutate` request) → `tools/ads/client.py` (token by impersonating `ads-writer`, REST v25) → `tools/ads/cli.py` (validateOnly by default, `--apply --confirm-id`). Same shape as `tools/publish`.

**Tech Stack:** Python 3.9 stdlib (`urllib`, `json`, `base64`, `subprocess`), `unittest`, PIL for image checks; reuse `tools/publish/http.py` transports.

**Spec:** `docs/superpowers/specs/2026-12-04-google-ads-writer-design.md`

## Global Constraints
- Customer ID `6403449378`; API base `https://googleads.googleapis.com/v25` in one constant `API_VERSION = 'v25'`.
- Write identity: `ads-writer@ks-hub-reports.iam.gserviceaccount.com`, scope `https://www.googleapis.com/auth/adwords`, token from `gcloud auth print-access-token --impersonate-service-account=… --scopes=…`; no keys or tokens in files or logs.
- Money: daily budget, target CPA/ROAS and any `*_micros` only from `ads/budgets.json` entries with a non-empty `approved`; mismatch → whole file refused.
- App ad limits: ≤ 5 headlines ≤ 30 chars, ≤ 5 descriptions ≤ 90 chars, ≤ 20 images, ≤ 20 videos; image JPG/PNG ≤ 5 MB, ratio 1.91:1, 1:1 or 4:5 (±2 %).
- Exit codes like publish: 0 ok, 1 invalid file, 2 guard refusal, 3 no credentials, 4 API error.
- Code comments minimal, English only; tests in `tests/`, `unittest`, names `test_..._should_...`.

## Review Focus
1. Money slipped inside `create_campaign` (budget or tCPA differing from budgets.json) must be refused, not just `set_budget`.
2. Text over 30/90 chars or a sixth headline must fail locally with the offending text named, before any API call.
3. Re-running an applied file must be refused (exit 2) unless `--reapply`.
4. API rejects one operation → nothing applied (atomic mutate, `partialFailure: false`), error message printed with the field path, exit 4, no `.applied.json`.
5. Deprecated API version → the error names the version and says to bump `API_VERSION`.

---

### Task 1: Change file and local checks

**Files:** Create `tools/ads/__init__.py`, `tools/ads/changes.py`; Test `tests/test_ads_changes.py`

**Interfaces:**
- Produces: `load_change(path: Path) -> Change` (`Change(id: str, root: Path, operations: list[dict])`, `id` = file stem); `validate(change: Change) -> list[str]` (problems; empty = ok). Operation `type` ∈ `create_campaign, add_assets, remove_assets, set_geo, set_languages, pause, enable, remove_campaign, set_budget, set_target`.

Operation shapes (exact keys):
- `add_assets` / `remove_assets`: `{"campaign": str, "headlines": [str], "descriptions": [str], "images": [path], "youtube": [video_id]}` (any subset; paths relative to the change file).
- `create_campaign`: `{"name", "app_id", "store": "GOOGLE_APP_STORE"|"APPLE_APP_STORE", "goal": "installs"|"in_app_action", "conversion_action": resource|null, "geo": [geo_id], "languages": [lang_id], "daily_budget_usd", "target_cpa_usd", "status": "PAUSED"|"ENABLED", "assets": {…same as add_assets…}}`
- `set_geo` / `set_languages`: `{"campaign", "ids": [int]}`; `pause`/`enable`/`remove_campaign`: `{"campaign"}`; `set_budget`: `{"campaign", "daily_budget_usd"}`; `set_target`: `{"campaign", "target_cpa_usd"}`.

- [ ] **Step 1: Failing tests** — `test_unknown_type_should_be_a_problem`; `test_headline_over_30_should_name_the_text` (31-char headline → problem string contains it); `test_sixth_headline_should_be_a_problem` (create_campaign with 6); `test_description_over_90_should_be_a_problem`; `test_missing_image_file_should_be_a_problem`; `test_image_wrong_ratio_should_be_a_problem` (1000×1000 ok, 1000×700 problem); `test_valid_file_should_have_no_problems`.
- [ ] **Step 2:** `python3 -m unittest tests.test_ads_changes` → FAIL (module missing).
- [ ] **Step 3:** Implement `load_change`, `validate` in `tools/ads/changes.py` (PIL for size/ratio, `stat().st_size` ≤ 5 MB).
- [ ] **Step 4:** Same command → OK.
- [ ] **Step 5:** Commit `feat(ads): change file model and local checks`.

### Task 2: Money guard

**Files:** Create `tools/ads/guard.py`, `ads/budgets.json`; Test `tests/test_ads_guard.py`

**Interfaces:**
- Consumes: `Change` (Task 1).
- Produces: `load_budgets(path: Path) -> dict[str, dict]`; `check(change: Change, budgets: dict) -> list[str]` (refusals). `ads/budgets.json`: `{"<campaign name>": {"daily_budget_usd": float, "target_cpa_usd": float|null, "approved": "YYYY-MM-DD owner via hub|window"}}`.

- [ ] **Step 1: Failing tests** — `test_set_budget_without_entry_should_be_refused`; `test_set_budget_with_other_value_should_be_refused` (budgets 5.0, file 6.0); `test_empty_approved_should_be_refused`; `test_create_campaign_with_mismatched_tcpa_should_be_refused`; `test_matching_values_should_pass`; `test_pause_enable_remove_and_assets_should_pass_without_budgets`.
- [ ] **Step 2:** Run `python3 -m unittest tests.test_ads_guard` → FAIL.
- [ ] **Step 3:** Implement; floats compared after `round(x, 2)`. Seed `ads/budgets.json` with today's live values for `App MedVibe Android` (5.0 / 1.5) and `App GC Android` (5.0 / 0.10), `approved: "2026-12-04 owner (existing values read from Ads API)"`.
- [ ] **Step 4:** Run → OK.
- [ ] **Step 5:** Commit `feat(ads): money guard against approved budgets`.

### Task 3: Mutate request builder

**Files:** Create `tools/ads/ops.py`; Test `tests/test_ads_ops.py`, fixtures `tests/fixtures/ads/*.json`

**Interfaces:**
- Consumes: `Change`.
- Produces: `build(change: Change, state: AccountState) -> list[dict]` — the `mutateOperations` list for `POST /customers/{cid}/googleAds:mutate`. `AccountState` (dataclass) = what the builder needs from the account: `campaigns: dict[name, CampaignInfo]`, `CampaignInfo(resource, budget_resource, ad_group_ad_resources: list[str], app_ad: dict)` where `app_ad` is the current `ad.appAd` (headlines/descriptions/images/youtubeVideos). `STATE_QUERY: str` — the GAQL that fills it; `parse_state(rows: list[dict]) -> AccountState`.

Decisions the builder must follow:
- New assets get temporary resource names `customers/{cid}/assets/-N` (N from 1) in `assetOperation.create`; images as `imageAsset.data` base64, YouTube as `youtubeVideoAsset.youtubeVideoId`.
- Add/remove on an App ad = one `adOperation.update` on the ad with the full new list and `updateMask` of the changed fields (`app_ad.headlines`, `app_ad.descriptions`, `app_ad.images`, `app_ad.youtube_videos`); removal matches texts by exact string and images/videos by asset name or video id; applies to every ad of the campaign's ad groups.
- `create_campaign` emits, in order: budget create (`amountMicros = usd*1e6`, `explicitlyShared: false`), campaign create (`advertisingChannelType: MULTI_CHANNEL`, `advertisingChannelSubType: APP_CAMPAIGN`, `appCampaignSetting`, `targetCpa`, `status`), campaign criteria (geo, language), ad group create, asset creates, adGroupAd create with `appAd`.
- `pause`/`enable` = campaign update `status`; `remove_campaign` = `campaignOperation.remove`; `set_budget` = `campaignBudgetOperation.update amountMicros`; `set_target` = campaign update `targetCpa.targetCpaMicros`; `set_geo`/`set_languages` = remove criteria not in list, create missing.

- [ ] **Step 1: Failing tests** (fixtures: recorded `searchStream` rows for the two live campaigns, from the 04.12 read): `test_add_headline_should_update_app_ad_with_full_list`; `test_remove_description_should_drop_only_that_text`; `test_image_should_become_temp_asset_and_join_app_ad`; `test_youtube_video_should_become_asset`; `test_create_campaign_should_emit_budget_then_campaign_in_micros` (5.0 → `"5000000"`); `test_unknown_campaign_should_raise_value_error`.
- [ ] **Step 2:** Run `python3 -m unittest tests.test_ads_ops` → FAIL.
- [ ] **Step 3:** Implement `build`, `parse_state`, `STATE_QUERY`.
- [ ] **Step 4:** Run → OK.
- [ ] **Step 5:** Commit `feat(ads): build atomic mutate operations`.

### Task 4: Client and CLI

**Files:** Create `tools/ads/client.py`, `tools/ads/cli.py`; Test `tests/test_ads_cli.py`

**Interfaces:**
- Consumes: Tasks 1–3; `tools/publish/http.py` `UrllibTransport`, `Response`.
- Produces: `client.access_token(run=subprocess.run) -> str`; `client.search(transport, token, query) -> list[dict]`; `client.mutate(transport, token, operations, validate_only: bool) -> dict` (`partialFailure: false`); `cli.main(argv=None, transport=None, token=None) -> int`. CLI: `python3 -m tools.ads.cli ads/changes/<id>.json [--apply --confirm-id <id>] [--reapply]`. Writes `ads/changes/<id>.applied.json` = `{"at": ISO, "results": [resourceName…]}`.

- [ ] **Step 1: Failing tests** (fake transport records requests): `test_default_run_should_send_validate_only`; `test_apply_without_confirm_id_should_exit_2`; `test_guard_refusal_should_exit_2_before_any_request`; `test_invalid_file_should_exit_1`; `test_applied_file_should_be_refused_without_reapply`; `test_api_error_should_exit_4_and_print_field_path_without_applied_json`; `test_unsupported_version_error_should_say_bump_api_version`; `test_success_should_write_applied_json`; `test_token_failure_should_exit_3`.
- [ ] **Step 2:** Run `python3 -m unittest tests.test_ads_cli` → FAIL.
- [ ] **Step 3:** Implement. Order: load → validate (1) → guard (2) → already applied (2) → token (3) → search state → build → mutate. Never print the token.
- [ ] **Step 4:** Run all: `python3 -m unittest discover tests` → OK.
- [ ] **Step 5:** Live check: `python3 -m tools.ads.cli ads/changes/2026-12-04-smoke.json` with one op `{"type": "pause", "campaign": "App GC iOS US"}` (already paused) → validateOnly OK, exit 0.
- [ ] **Step 6:** Commit `feat(ads): client and CLI with validate-only default`.

### Task 5: YouTube unlisted uploads

**Files:** Modify `tools/publish/youtube.py` (`upload`), `tools/publish/cli.py` (`_run` passes `post.meta.get('youtube_privacy', 'public')`); Test `tests/test_publish.py`

**Interfaces:** Produces `youtube.upload(transport, token, video, title, description, privacy: str = 'public') -> str`; `privacy` ∈ `public, unlisted`.

- [ ] **Step 1: Failing tests** — `test_youtube_upload_should_default_to_public`; `test_youtube_privacy_unlisted_should_reach_request`.
- [ ] **Step 2:** Run `python3 -m unittest tests.test_publish` → FAIL.
- [ ] **Step 3:** Implement; invalid value → `ValueError`.
- [ ] **Step 4:** Run → OK.
- [ ] **Step 5:** Commit `feat(publish): unlisted YouTube uploads for ad videos`.

### Task 6: First real change — Ukraine ad refresh, docs

**Files:** Create `ads/changes/2026-12-04-ua-refresh.json` (from `content/ads-2026-12-ua/README.md`: add/remove texts, 21 images, YouTube `Ttahdl9cpvs`, `sYMbwtFDbuY`, `WXHUD2YenzI`), `report/report_YYYYMMDD_HHMM.md`; Modify `.agents/rules/project-overview.md` (bump version, section on `tools/ads`), `.claude/skills/` — new skill `ads/SKILL.md` (how to write a change file, money rule, hub summary).

- [ ] **Step 1:** `python3 -m tools.ads.cli ads/changes/2026-12-04-ua-refresh.json` → validateOnly OK.
- [ ] **Step 2:** `--apply --confirm-id 2026-12-04-ua-refresh` → exit 0, `.applied.json` written; re-read assets via `hub-reader` and compare counts (MedVibe: 5 headlines, 5 descriptions; GC: 5/5).
- [ ] **Step 3:** One-line summary to the hub (SendMessage).
- [ ] **Step 4:** Commit `ads: apply Ukraine ad refresh; docs and skill`.
