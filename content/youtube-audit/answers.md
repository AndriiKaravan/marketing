# YouTube API Services — Audit form answers

Форма: https://support.google.com/youtube/contact/yt_api_form. Заповнює власник сам. Тексти англійською, поле → що вписати. Назви полів у формі можуть трохи відрізнятися — бери за змістом.

**Подано власником 01.12.2026.** Далі: чекаємо лист від Google (зазвичай кілька тижнів, можуть попросити уточнення); після схвалення — `AUDIT_PASSED = True` у `tools/publish/youtube.py` (рішення власника) і видалити тестове відео `-BTg98OnRJg`.

**Готово до подання (01.12):** скринкаст https://youtu.be/Ex7rhKOR70I; відео, завантажене інструментом у скринкасті, — id `-BTg98OnRJg` (приватне; видалити після рішення за аудитом). Файли в `content/youtube-audit/`:

| Поле форми | Файл |
|---|---|
| Architecture Diagram | `architecture-diagram.png` |
| User Flow Diagrams | `user-flow-diagram.png` |
| Other Supporting Materials (Section 6) | `upload-script.pdf` (повний код + посилання на скринкаст) |
| Homepage Screenshot | `homepage-footer-privacy-youtube.png` |
| Terms of Service Documentation | `terms-of-service.pdf` |
| Conditional evidence | `oauth-and-upload-evidence.pdf` (скринкаст, id відео, де відкликати доступ) |
| Privacy Policy Screenshots | `privacy-policy-youtube-section.png` |

**Навіщо аудит:** без нього кожне відео, завантажене через API з неперевіреного проєкту, назавжди лишається приватним (довідка YouTube 7300965). Тому до аудиту `--network youtube --publish` відмовляє, а Shorts власник вантажить вручну за `upload.md`. Квоту збільшувати не просимо: стандартних 10 000 одиниць на день вистачає (одне завантаження — 1 600 одиниць, у нас 2–3 відео на тиждень).

## Перед заповненням — що перевірити

1. **Політика конфіденційності.** Сторінка https://karavanstudio.dev/en/site-privacy.html є, але YouTube в ній не згадано. Рев'юер може попросити розділ про YouTube API Services з посиланнями на YouTube ToS і Google Privacy Policy. Це правка в проєкті sitelanding, рішення хаба або власника. Готовий текст розділу — у кінці файла.
2. **Відео-демо.** Форма зазвичай просить показати OAuth-потік і використання API (див. розділ «Що прикласти»).
3. **Скоупи.** Ми просимо не лише `youtube.upload`, а й `youtube.readonly`. Другий потрібен тільки для одного запиту `channels.list?mine=true`: setup так перевіряє, що вхід зроблено саме в канал Karavan Studio. Про нього треба написати чесно, бо рев'юер бачить усі скоупи на екрані згоди.

## Розділи 1–3 справжньої форми (за скрінами власника 01.12)

- **Section 1 — Request Type:** `Complete a compliance audit to request for additional quota`. Другий варіант — лише для повторного аудиту на вимогу Google. У полі про квоту пізніше: no additional quota needed.
- **Section 2 — Are you applying:** `As an individual user`, якщо Karavan Studio не зареєстрована (ФОП чи компанія). Якщо ФОП є — `As an organization` і дані ФОП. Рев'юер звіряє ці дані.
- **Section 3:**
  - *Describe your organization's work as it relates to YouTube* — текст нижче.
  - *Target audience* — лише `Internal Users`.
  - *Monetization* — `Other (please specify)`: `Not monetized. Internal tool that uploads only our own videos to our own channel; no users are charged and no ads are shown.`
  - *Google Partner Manager* — `No, I do not have a Google representative`.
  - *How did you first learn about the YouTube Data API* — `Google Developers documentation` (або найближчий пункт списку).
  - *Content Owner ID(s), Google Ads Customer ID(s)* — порожньо: Content Manager і рекламних кабінетів для інших немає.

```
Karavan Studio is a small independent software studio that builds mobile and
web apps (for example Grain Calculator for grain logistics, MedVibe, CommandVibe).
On YouTube we run one channel, Karavan Studio (@KaravanStudioDev,
UCbKvTSXV5owWKFo9v-mtZ1A), where we publish short videos (Shorts, up to 60
seconds) that show what our own apps do: screen recordings with captions and a
voice-over.

Our API client is an internal command-line tool, used only by the channel
owner. Its only job is to upload a finished video of ours, with its title and
description, to our own channel with videos.insert, after the owner has
reviewed and approved that video by hand. About 2-3 uploads per week. It has no
other users, is not distributed, does not read or display any YouTube data,
and never accesses other channels or other users' data. The value for our
viewers is short, practical demos of apps they can use; the value of the tool
for us is publishing the same approved post package to all our channels
without manual copying mistakes.
```

## Розділи 4–7

- **Section 4:**
  - *API Client Name:* `Karavan Studio Publisher`; *contains "YouTube":* No.
  - *Primary Access URL:* `https://karavanstudio.dev/en/` (інструмент внутрішній, публічної сторінки в нього немає).
  - *Privacy Policy URL:* `https://karavanstudio.dev/en/site-privacy.html`. Подавати після того, як sitelanding додасть розділ про YouTube.
  - *Terms of Service URL:* порожньо.
  - *Publicly accessible:* No.
  - *Demo Account Username/Password, Login URL:* порожньо. Демо-акаунта немає: це внутрішній інструмент командного рядка без входу.
  - *Special Instructions for Access:* `Internal command-line tool with no login or web UI, so there is no demo account. An end-to-end screencast link and the complete upload script are provided in Section 6 (Other Supporting Materials).`
  - *Acknowledgment Required:* відмітити (обов'язковий).
  - **Увага:** форма прямо каже, що для внутрішнього інструмента без демо-акаунта в Section 6 *обов'язкове* посилання на наскрізний скринкаст. Тому в *Other Supporting Materials* іде один PDF з посиланням на скринкаст (unlisted-відео) і повним кодом.
- **Section 5:** *How many project numbers:* `1` → `304660520525` (ks-hub-reports). Якщо питають квоту — стандартної 10 000 на день досить.
- **Section 6** (кожне поле — один файл до 10 МБ; перегенерувати: `python3 content/youtube-audit/evidence.py`):
  - *Architecture Diagram* → `content/youtube-audit/architecture-diagram.png`;
  - *User Flow Diagrams* → `content/youtube-audit/user-flow-diagram.png`;
  - *Other Supporting Materials* → `content/youtube-audit/upload-script.pdf` — варіант (a) «complete, working upload script»: повний код інструмента без секретів. Варіант (b), скринкаст аж до живого відео на YouTube, потребував би завантаження через API до аудиту, а таке відео назавжди лишається приватним.
- **Section 7:** відмітити всі прапорці. *Demo Account Terms Waiver* обов'язковий у формі; демо-акаунта ми не даємо, тож прапорець ні до чого не зобов'язує.

## Project #1 (Section 5)

- *Google Cloud Project Number:* `304660520525`.
- *Use Case Category:* `Video Uploading & Account Management` + `Internal Company Tool`.
- *Sign in with Google Account (OAuth 2.0):* Yes.
- *Expected API Usage Volume:* найменший варіант у списку (у нас ~1 600–4 800 одиниць на тиждень).
- *Endpoints:* відмітити прапорець; із переліку — `videos.insert` і `channels.list`.
- *Total quota:* `No change / Default quota (10k quota points)`.

### Файли для Project #1 (усе генерує `python3 content/youtube-audit/evidence.py [посилання-на-скринкаст]`)

| Поле | Файл | Хто робить |
|---|---|---|
| Privacy Policy Screenshots (PNG) | скрін розділу 11 «YouTube API Services» на https://karavanstudio.dev/en/site-privacy.html з адресним рядком | власник, **після деплою sitelanding** (зараз розділ є лише в репозиторії, на живому сайті його ще немає) |
| Homepage Screenshot (PNG) | головна https://karavanstudio.dev/en/ з посиланням на Privacy Policy **і з видимим YouTube** (посилання чи іконка каналу) | власник; **на головній зараз немає YouTube** — потрібна задача sitelanding: посилання на канал у футері поруч із Privacy Policy |
| Terms of Service Documentation | `terms-of-service.pdf` | готово |
| Conditional evidence | `oauth-and-upload-evidence.pdf` — посилання на скринкаст і скріни з теки `shots/` | власник кладе PNG у `content/youtube-audit/shots/`, потім перегенерувати з посиланням на скринкаст |

Скріни в `shots/` (назва файла стає підписом у PDF):
- `1-consent-screen-and-scopes.png` — екран згоди Google з обома скоупами (під час `setup youtube --check-only`);
- `2-channel-confirmed.png` — термінал із рядком `signed in as channel "Karavan Studio" … token NOT saved`;
- `3-revoke-access.png` — https://myaccount.google.com/permissions зі застосунком у списку («Remove access»);
- `4-uploaded-video-in-studio.png` — якщо обрано варіант A з реальним завантаженням.

## Поля

| Поле | Відповідь |
|---|---|
| Contact name / email | Andrii Karavan, email власника акаунта Google, який володіє проєктом |
| Organization / company | Karavan Studio (individual developer studio) |
| Organization website | https://karavanstudio.dev/en/ |
| Country | Ukraine |
| Google Cloud project ID | `ks-hub-reports` |
| Google Cloud project number | `304660520525` |
| YouTube channel(s) the client acts on | Karavan Studio — @KaravanStudioDev, `UCbKvTSXV5owWKFo9v-mtZ1A` (our own channel only) |
| Reason for request | Audit / compliance review, so that videos uploaded by our internal tool are not locked as private. No quota increase needed. |
| API services used | YouTube Data API v3 only: `videos.insert` (resumable upload) and `channels.list` (`mine=true`) |
| OAuth scopes | `https://www.googleapis.com/auth/youtube.upload`, `https://www.googleapis.com/auth/youtube.readonly` |
| Is the client public / used by other people? | No. It is an internal command-line tool used only by the channel owner. It is not distributed, has no web front end and no other users. |
| Expected usage / quota | 2–3 uploads per week (about 1 600–4 800 units per week). The default 10 000 units/day quota is sufficient. |

### Describe your API client and how it uses YouTube API Services
```
Karavan Studio is a small software studio. We publish short product videos
(YouTube Shorts, up to 60 seconds) about our own apps on our own channel,
Karavan Studio (@KaravanStudioDev, UCbKvTSXV5owWKFo9v-mtZ1A).

Our API client is an internal command-line tool run by the channel owner on
his own computer. It does one thing: it uploads a finished video file of ours,
with its title and description, to our own channel via videos.insert
(resumable upload). It does not read, list, edit, delete or analyse any other
videos, comments, playlists or channels, and it never accesses data of other
YouTube users.

Every upload is manual: a post package (video, title, description) is
prepared, the channel owner reviews it and approves it explicitly, and only
then is the upload command run. There is no automated or scheduled posting
and no bulk uploading.
```

### How do users authorize your client? (OAuth flow)
```
The channel owner signs in once with the standard Google OAuth 2.0 consent
screen (installed-app flow, loopback redirect to http://localhost:8765/callback,
access_type=offline). Before the refresh token is stored, the tool calls
channels.list?mine=true (the only use of the youtube.readonly scope) and
refuses to save the token unless the signed-in channel is
UCbKvTSXV5owWKFo9v-mtZ1A. This prevents uploading to a wrong channel by
mistake.
```

### What data do you store and for how long?
```
We store only the OAuth refresh token for our own channel and the OAuth client
secret, both in Google Cloud Secret Manager (project ks-hub-reports), never in
files, source code or logs. We keep a local record of the IDs of videos we
uploaded ourselves, used to avoid uploading the same video twice. We do not
store, cache or display any YouTube API data about other users, videos or
channels.
```

### Do you display YouTube data or embed the player?
```
No. The client does not display any YouTube data to anyone and has no user
interface beyond the command line.
```

### Do you use YouTube data for advertising, analytics or sharing with third parties?
```
No. No YouTube API data is sold, shared, or used for advertising or analytics.
```

### Uploaded content
```
Only original content we own: screen recordings of our own apps, our own
voice-over (Google Cloud Text-to-Speech) and music under a free licence that
allows commercial use. Videos are marked as not made for kids
(selfDeclaredMadeForKids=false), category Science & Technology.
```

### Links (якщо форма просить)
- Website: https://karavanstudio.dev/en/
- Privacy policy: https://karavanstudio.dev/en/site-privacy.html (бажано спершу додати розділ про YouTube, див. нижче)
- Terms of service: окремої сторінки немає; для внутрішнього інструмента зазвичай досить написати «Internal tool, not offered to the public».

## Що прикласти

1. **Скринкаст на 1–2 хв (unlisted-відео на YouTube або файл), якщо форма просить демо:**
   - термінал: `python3 -m tools.publish.setup youtube --check-only`;
   - відкривається екран згоди Google, видно назву застосунку й обидва скоупи;
   - вхід, згода, у терміналі рядок `signed in as channel "Karavan Studio" (UCbKvTSXV5owWKFo9v-mtZ1A); token NOT saved`;
   - потім пробний прогін без відправки: `python3 -m tools.publish.cli <пакет> --network youtube`, де видно, що відправляється лише один запит `videos.insert`;

   **Як записати (вікно Claude не має дозволу на запис екрана):**
   1. Закрий зайві вікна й увімкни «Не турбувати».
   2. Cmd+Shift+5 → «Записати весь екран» → «Записати».
   3. У Terminal: `bash ~/Documents/project/own/marketing/content/youtube-audit/demo-b.sh`.
   4. На екрані згоди Google натисни «Дозволити». Скрипт сам покаже рядок `token NOT saved` і пробний прогін.
   5. Зупини запис у рядку меню й збережи файл як `content/youtube-audit/screencast.mov`. Скрін екрана згоди вікно Claude виріже з відео.

   Токени в кадр не потрапляють: `--check-only` нічого не зберігає, а логи інструмента ховають токени.
2. **Скрін екрана згоди OAuth** (Google Cloud Console → APIs & Services → OAuth consent screen) з назвою застосунку, email підтримки і скоупами.
3. Цей опис, якщо у формі є поле для вкладення документа.

## Розділ для політики конфіденційності (пропозиція для sitelanding)
```
YouTube API Services
Karavan Studio uses YouTube API Services only to upload our own videos to our
own YouTube channel. We do not access, collect or store data about other
YouTube users. By watching our videos on YouTube you are subject to the
YouTube Terms of Service (https://www.youtube.com/t/terms) and the Google
Privacy Policy (https://policies.google.com/privacy).
```
