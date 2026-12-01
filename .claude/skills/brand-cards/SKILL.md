---
name: brand-cards
description: Use whenever an image for a Karavan Studio post is needed — Instagram/LinkedIn carousel slides from app screenshots, a quote or number card, a before/after card, a Reels cover — "зроби картки", "карусель", "картинка до поста", "бренд-картка", "схема до/після". Renders HTML/CSS in the CommandVibe glass style to exact-size PNG via headless Chrome with tools/cards.py.
---

# Бренд-картки

Стиль — як новий дизайн CommandVibe: світле тло `#F4F6FA`, пастельні плями (рожева, блакитна, жовта), скляні картки, акцент `#4B39C9`, логотип Karavan Studio внизу. Один стиль на всі продукти, щоб стрічка Instagram виглядала цілісно.

## Види (`tools/cards.py`)
| kind | Для чого | Розмір за замовчуванням |
|---|---|---|
| `phone` | скрін у рамці телефона або планшета + 1 рядок великим шрифтом + чип продукту; `brand: commandvibe` — знак CommandVibe замість логотипа студії; будь-який розмір (масштаб від ширини) — і для сторів | 1080×1350 (Instagram/LinkedIn 4:5) |
| `feature` | Google Play feature graphic: знак, слоган, телефон з нахилом | 1024×500 |
| `quote` | число або коротка думка великим шрифтом | 1080×1080; LinkedIn — `size: [1200, 627]`; обкладинка Reels — `[1080, 1920]` |
| `before_after` | «До → Після» (40 запитів → 1) | 1200×627; `labels: ["Before", "After"]` для EN |
| `copy` | готовий файл без змін | — |

Кінцевий кадр ролика — `cards.end_card(назва, іконка, out)` (1080×1920): іконка застосунку з `assets/app-icons/`, назва, сторі. Правило власника 01.12: на останньому кадрі завжди іконка.

`cards.json` — список слайдів, шляхи відносно файла:
```json
[{"kind": "phone", "screenshot": "../../../duval/marketing/1.1.1/store/raw/uk/02_stock.png",
  "headline": "Мінісклад у телефоні", "product": "Grain Calculator", "out": "images/ua_01.png"}]
```
Запуск: `python3 tools/cards.py content/<id>/cards.json`.

## Як писати рядок на слайді
- Один рядок думки — що людина отримує, а не назва екрана («Залікова вага за секунди», не «Екран розрахунку»).
- До ~60 символів; довше — шрифт зменшиться, але гірше читається на телефоні.
- UA і EN — окремі набори слайдів з екранами відповідної мови.

## Перевірка
Склей контактний аркуш (PIL, 432×540 на слайд) і подивись: текст не обрізаний, скрін не спотворений, у кадрі немає реальних даних людей і тестового сміття. Instagram приймає лише 1080×1350 у каруселі — `tools/package.py` це перевіряє.
