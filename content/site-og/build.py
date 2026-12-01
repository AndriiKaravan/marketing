"""og:image 1200x630 for karavanstudio.dev: python3 content/site-og/build.py"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from tools.cards import og_card  # noqa: E402

OUT = ROOT.parent / 'sitelanding' / 'public' / 'images' / 'og'
ICONS = ROOT / 'assets' / 'app-icons'
# (file, title, subtitle, icon or None for the studio mark, palette)
PAGES = [
    ('og', 'Karavan Studio', 'Застосунки для всіх платформ, сайти й пристрої', None, 'karavan'),
    ('index', 'Karavan Studio', 'Застосунки для всіх платформ, сайти з інтеграцією сервісів і пристрої', None, 'karavan'),
    ('en-index', 'Karavan Studio', 'Apps for every platform, websites with integrations and custom devices', None, 'karavan'),
    ('hire-me', 'Замовити розробку', 'Застосунок, сайт або пристрій під вашу задачу', None, 'karavan'),
    ('en-hire-me', 'Get it built', 'An app, a website or a device for your task', None, 'karavan'),
    ('duval', 'Grain Calculator', 'Залікова вага за формулою Дюваля, ТТН і склад без інтернету', 'duval', 'duval'),
    ('en-duval', 'Grain Calculator', 'Net grain weight by the Duval formula, waybills and stock offline', 'duval', 'duval'),
    ('medvibe', 'MedVibe', 'Нагадування про ліки й турбота про батьків разом з рідними', 'medvibe', 'medvibe'),
    ('en-medvibe', 'MedVibe', 'Medication reminders and caring for parents together with family', 'medvibe', 'medvibe'),
    ('commandvibe', 'CommandVibe', 'Щоденні фото-завдання для команди', 'commandvibe', 'commandvibe'),
    ('en-commandvibe', 'CommandVibe', 'Daily photo challenges for your team', 'commandvibe', 'commandvibe'),
    ('smartfuel', 'SmartFuel', 'Власний пристрій і CRM для заправки техніки', 'smartfuel', 'karavan'),
    ('en-smartfuel', 'SmartFuel', 'A custom device and CRM for fueling company vehicles', 'smartfuel', 'karavan'),
    ('cases-grain-calculator', 'Кейс: Grain Calculator', "Облік зерна без зв'язку на елеваторі", 'duval', 'duval'),
    ('en-cases-grain-calculator', 'Case study: Grain Calculator', 'Grain accounting with no signal at the elevator', 'duval', 'duval'),
    ('cases-medvibe', 'Кейс: MedVibe', 'Сімейна турбота про ліки: ролі, права, нагадування без звʼязку', 'medvibe', 'medvibe'),
    ('en-cases-medvibe', 'Case study: MedVibe', 'Family medication care: roles, permissions, offline reminders', 'medvibe', 'medvibe'),
    ('cases-smartfuel', 'Кейс: SmartFuel', 'Власний пристрій і CRM для заправки техніки', 'smartfuel', 'karavan'),
    ('en-cases-smartfuel', 'Case study: SmartFuel', 'A custom device and CRM for fueling company vehicles', 'smartfuel', 'karavan'),
    ('formula-duvalya', 'Формула Дюваля', 'Як порахувати залікову вагу зерна: приклад і калькулятор', 'duval', 'duval'),
    ('en-duval-formula', 'Duval formula', 'How to calculate net grain weight: example and calculator', 'duval', 'duval'),
    ('liky-dlya-batkiv', 'Ліки для батьків', 'Як допомогти не забувати: список, нагадування, рідні поруч', 'medvibe', 'medvibe'),
    ('en-medication-reminders-for-parents', 'Medication for parents', 'Help them remember: one list, reminders, family in the loop', 'medvibe', 'medvibe'),
]


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    for name, title, subtitle, icon, palette in PAGES:
        print(og_card(title, subtitle, OUT / f'{name}.png',
                      icon=ICONS / f'{icon}.png' if icon else None, palette=palette))
