# Cartoon Series Tools Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tools to turn generated illustrations of a fixed hero into animated scenes for the cartoon series, plus the series register and the script of episode 1 «Завтра буде» for the owner's approval.

**Architecture:** `tools/illustrate.py` asks Vertex AI Gemini image for a scene, passing the approved hero picture as a reference. `tools/reels.py` gains a scene overlay (product-colour band + app icon + studio mark, same positions as the Shorts header) and `ken_burns`, which turns one still into a moving 1080×1920 clip with that overlay; captions, voice, phone segment, end card and `cut` are reused unchanged.

**Tech Stack:** Python 3.9, Pillow, ffmpeg (no libass), headless Chrome via `tools.cards` (already used by `phone_layers`), Vertex AI REST, unittest.

**Spec:** `docs/superpowers/specs/2026-12-03-cartoon-series-design.md`

## Global Constraints

- Frame 1080×1920, 30 fps, yuv420p via `reels._encode` (keeps colour tags consistent).
- Model `gemini-2.5-flash-image`, endpoint `https://aiplatform.googleapis.com/v1/projects/ks-hub-reports/locations/global/publishers/google/models/gemini-2.5-flash-image:generateContent`, auth `tts._access_token()`, header `x-goog-user-project: ks-hub-reports`, `imageConfig.aspectRatio = "9:16"`.
- Every scene prompt includes: no text, letters, numbers or logos in the image; fictional character not resembling any real person; no Russian vehicles, symbols or brands.
- Hero reference: `assets/heroes/stepanovych.png`. Scenes saved to `content/<id>/images/scenes/`.
- Ken Burns zoom within ×1.0–1.15; upscale ×2 before motion to avoid jitter.
- Icon and studio mark at `reels.ICON_CENTER` / `reels.MARK_CENTER` (level with the headline's first line); no logo on heroes; no logo in the first 3 s.
- Code comments: minimal, English, only the non-obvious why. No new pip dependencies.

## Review Focus

- Gemini returns no image (safety block or text-only reply) → `illustrate.generate` raises `RuntimeError` naming the finish reason; nothing is written.
- Source image not 9:16 (e.g. 768×1344 or square) → `ken_burns` fills the frame by cover-scaling and cropping, never black bars.
- Bright sky behind the header → the overlay band is opaque at the top so the dark headline stays readable.
- Requested duration → clip duration within ±0.05 s (segments must line up with voice slots).
- Zoom → last frame differs from first (motion really happens) and stays within the cropped image (no edge showing).

---

### Task 1: `tools/illustrate.py` — scene generation with a hero reference

**Files:**
- Create: `tools/illustrate.py`
- Test: `tests/test_illustrate.py`

**Interfaces:**
- Produces: `STYLE: str`, `RULES: str`, `MODEL_URL: str`, `scene_prompt(hero: str, scene: str) -> str`, `generate(transport, prompt: str, out: Path, refs: list[Path] = (), token: str | None = None) -> Path`.

- [ ] **Step 1: Write the failing tests** (`class IllustrateTest`)

```python
def test_request_should_put_reference_images_before_the_prompt_and_ask_for_9_16(self):
    # fake transport returns {'candidates':[{'content':{'parts':[{'inlineData':{'data': b64(b'PNG')}}]}}]}
    path = illustrate.generate(fake, 'scene', out, refs=[ref_png], token='T')
    body = fake.calls[0]['json']
    assert body['contents'][0]['parts'][0]['inlineData']['mimeType'] == 'image/png'
    assert body['contents'][0]['parts'][-1]['text'] == 'scene'
    assert body['generationConfig'] == {'responseModalities': ['IMAGE'], 'imageConfig': {'aspectRatio': '9:16'}}
    assert fake.calls[0]['headers']['Authorization'] == 'Bearer T'
    assert path.read_bytes() == b'PNG'

def test_reply_without_image_should_raise_and_write_nothing(self):
    # fake returns {'candidates':[{'finishReason':'IMAGE_SAFETY','content':{'parts':[{'text':'no'}]}}]}
    with self.assertRaises(RuntimeError) as e: illustrate.generate(fake, 'x', out, token='T')
    assert 'IMAGE_SAFETY' in str(e.exception); assert not out.exists()

def test_scene_prompt_should_carry_hero_scene_and_rules(self):
    p = illustrate.scene_prompt('HERO', 'SCENE')
    assert 'HERO' in p and 'SCENE' in p
    assert 'No text' in p and 'not resembling any real person' in p and 'Russian' in p
```

- [ ] **Step 2: Run to see it fail** — `python3 -m unittest tests.test_illustrate -v` → ImportError.
- [ ] **Step 3: Implement** in `tools/illustrate.py`: `RULES` = the Global Constraints prompt rules as one English sentence block; `STYLE` = the approved style line («Same warm 2D illustrated animation style as the reference image, soft shading, clean outlines. Vertical 9:16 frame.»); `scene_prompt` = `f'{hero} {scene} {STYLE} {RULES}'`; `generate` posts the body above, writes the first `inlineData` part, else raises with `finishReason`.
- [ ] **Step 4: Run** — `python3 -m unittest tests.test_illustrate -v` → 3 OK; `python3 -m unittest discover -s tests` → all OK.
- [ ] **Step 5: Commit** — `git add tools/illustrate.py tests/test_illustrate.py && git commit -m "feat: scene illustrations via Vertex Gemini with a hero reference"`

### Task 2: scene overlay and `ken_burns` in `tools/reels.py`

**Files:**
- Modify: `tools/reels.py` (after `phone_clip`)
- Test: `tests/test_reels.py` (new `class SceneTest`)

**Interfaces:**
- Consumes: `ICON_CENTER`, `MARK_CENTER`, `cards.PALETTES[palette]['background']`, `_encode`.
- Produces: `SCENE_BAND = 300`; `scene_overlay(icon: Path, palette: str, out: Path) -> Path` (1080×1920 RGBA PNG); `ken_burns(image: Path, out: Path, duration: float, zoom: tuple[float, float] = (1.0, 1.12), pan: tuple[float, float] = (0.0, 0.0), overlay: Path | None = None) -> Path` (pan = horizontal/vertical shift as a fraction of the spare width/height, −1…1).

- [ ] **Step 1: Write the failing tests**

```python
def test_overlay_should_be_opaque_palette_on_top_and_clear_below(self):
    out = reels.scene_overlay(icon, 'duval', tmp / 'o.png')
    im = Image.open(out)
    assert im.size == (1080, 1920)
    assert im.getpixel((540, 20))[3] == 255
    assert im.getpixel((540, reels.SCENE_BAND + 20))[3] == 0
    assert im.getpixel(reels.ICON_CENTER)[3] == 255

def test_ken_burns_should_fill_frame_from_a_non_9_16_image_and_last_requested_time(self):
    # source: 1000x1000 red square with a white dot in the centre
    out = reels.ken_burns(square, tmp / 'k.mp4', 3.0)
    assert ffprobe size == (1080, 1920); assert abs(duration - 3.0) <= 0.05
    # corners of first frame are red, not black
    assert first_frame.getpixel((5, 5))[0] > 150

def test_ken_burns_should_move_between_first_and_last_frame(self):
    out = reels.ken_burns(gradient_png, tmp / 'k.mp4', 2.0, zoom=(1.0, 1.15))
    assert first_frame != last_frame
```

- [ ] **Step 2: Run to see it fail** — `python3 -m unittest tests.test_reels.SceneTest -v` → AttributeError.
- [ ] **Step 3: Implement.** `scene_overlay`: render with `cards._page`/headless Chrome like `phone_layers` (band = palette background, opaque to `SCENE_BAND - 80`, fading to transparent at `SCENE_BAND`; icon 68 px and mark 56 px at the centres). `ken_burns`: ffmpeg `scale` cover to 2160×3840, then `zoompan` with `d=duration*30`, `s=1080x1920`, `fps=30`, zoom linear from `zoom[0]` to `zoom[1]`, x/y from pan; overlay PNG on top if given; through `_encode`.
- [ ] **Step 4: Run** — `python3 -m unittest tests.test_reels -v` → OK; full suite OK.
- [ ] **Step 5: Commit** — `git commit -m "feat: scene overlay and Ken Burns clips for illustrated episodes"`

### Task 3: series register and episode 1 script (content, owner approval)

**Files:**
- Create: `content/series/stepanovych.md` — table: №, назва, біда, функція застосунку (екран/запис), місток до наступної; серії 1–5 зі спеку.
- Create: `content/2026-12-stepanovych-01/script.md` — таблиця сцен (час, картинка, голос Volodymyr, субтитр), 3–5 варіантів гачка, місток до серії 2, запис екрана `content/2026-12-duval-shorts-1b/raw/02_calc_input_result.mp4`.

- [ ] **Step 1: Write both files** following the spec's «Будова серії» and «Серіальність»; voice lines ≤ ~600 characters total; no «...»; brand names in Cyrillic in voice lines.
- [ ] **Step 2: Check** — `python3 -c "from tools import package; print(package.ai_tells(open('content/2026-12-stepanovych-01/script.md').read()))"` → empty list or only acknowledged items.
- [ ] **Step 3: Commit** — `git commit -m "content: Stepanovych series register and episode 1 script (for owner approval)"`
- [ ] **Step 4: Show the script to the owner** and wait for «так» before generating images or voice.
