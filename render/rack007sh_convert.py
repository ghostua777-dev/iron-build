# Рендери широкої стійки 007Ш (ред. «б», окремостояча) — JPG 1200 × 1600 з Google Диска
# (папка «Фото для сайту» стійки 007Ш_б, файли «007Ш_б - NN …jpg») → кадри магазину WebP + -sm 640 × 853.
#   python3 render/rack007sh_convert.py <папка з JPG> _build/managed/shop/img
# Кадри вже 3:4 — лише перекодування; підпис «показані умовно» на кадрі з обладнанням уже стоїть.
import sys, os
from PIL import Image
SRC, DST = sys.argv[1], sys.argv[2]
os.makedirs(DST, exist_ok=True)
W, H = 1200, 1600

JOBS = [  # (вихідна назва, файл на Диску)
    ('rack-007sh-ral7026-hero', '007Ш_б - 01 головне.jpg'),
    ('rack-007sh-ral7026-inuse', '007Ш_б - 02 з обладнанням (умовно).jpg'),
    ('rack-007sh-ral7026-dims', '007Ш_б - 03 габарити.jpg'),
    ('rack-007sh-ral7026-front', '007Ш_б - 04 спереду.jpg'),
    ('rack-007sh-ral7026-side', '007Ш_б - 05 збоку.jpg'),
    ('rack-007sh-ral7026-back', '007Ш_б - 06 ззаду.jpg'),
    ('rack-007sh-ral7026-base', '007Ш_б - 07 основа.jpg'),
    ('rack-007sh-ral7026-rod', '007Ш_б - 08 стрижень і шплінт.jpg'),
    ('rack-007sh-ral7026-foot', '007Ш_б - 09 винесена опора.jpg'),
    ('rack-007sh-ral7026-colors', '007Ш_б - 10 кольори.jpg'),
    ('rack-007sh-white-hero', '007Ш_б - 11 білий RAL 9003.jpg'),
    ('rack-007sh-black-hero', '007Ш_б - 12 чорний RAL 9005.jpg'),
]
for name, src in JOBS:
    out = Image.open(os.path.join(SRC, src)).convert('RGB')
    assert out.size == (W, H), (name, out.size)
    out.save(f'{DST}/{name}.webp', 'WEBP', quality=84, method=6)
    out.resize((640, 853), Image.LANCZOS).save(f'{DST}/{name}-sm.webp', 'WEBP', quality=80, method=6)
    print(name)
