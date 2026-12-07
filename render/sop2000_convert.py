# Рендери секції пішохідного огородження СОП-2000 (С3К-ДМ-2,0, КД ред. «б») — чат «Дизайнер», JPG з Google Диска
# (папка КД «КД СОП-2000_б» → «Рендери», файли «СОП-2000 - NN …jpg») → кадри магазину 1200 × 1600 (3:4) WebP + -sm 640 × 853.
#   python3 render/sop2000_convert.py <папка з JPG> _build/managed/shop/img
# Кадри вулиці й фронту — горизонтальні 1600 × 1067, крупні плани — 1280 × 1600:
#   вулиця (головне) — вирізаємо 3:4 там, де огородження йде в перспективу, і масштабуємо до 1200 × 1600;
#   фронт і фронт з розмірами — секція між стійками не влазить у 3:4, тому кадр не обрізаємо по висоті:
#     беремо 1200 px по ширині (обидві стійки й підписи розмірів) і ставимо на поля кольору фону галереї (#eef0f1);
#   стик на болтах і стійка в бетоні — обрізаємо по 40 px з боків.
import sys, os
from PIL import Image
SRC, DST = sys.argv[1], sys.argv[2]
os.makedirs(DST, exist_ok=True)
W, H = 1200, 1600
BG = (0xee, 0xf0, 0xf1)          # --sh-photo у shop.css


def street(im):
    x0, w = 660, round(im.height * 3 / 4)
    return im.crop((x0, 0, x0 + w, im.height)).resize((W, H), Image.LANCZOS)


def wide(im):
    x0 = 270                       # ліва стійка ≈343, права ≈1310, підпис «1000 мм» до ≈1465
    out = Image.new('RGB', (W, H), BG)
    out.paste(im.crop((x0, 0, x0 + W, im.height)), (0, (H - im.height) // 2))
    return out


def tall(im):
    x0 = (im.width - W) // 2
    return im.crop((x0, 0, x0 + W, H))


JOBS = [  # (ракурс, файл на Диску, обробка)
    ('street', 'СОП-2000 - 01 Вулиця.jpg', street),
    ('front', 'СОП-2000 - 02 Фронт.jpg', wide),
    ('joint', 'СОП-2000 - 04 Стик на болтах.jpg', tall),
    ('base', 'СОП-2000 - 05 Стійка в бетоні.jpg', tall),
    ('dims', 'СОП-2000 - 03 Фронт з розмірами.jpg', wide),
]
for view, src, fn in JOBS:
    im = Image.open(os.path.join(SRC, src)).convert('RGB')
    assert im.size in ((1600, 1067), (1280, 1600)), (src, im.size)
    out = fn(im)
    assert out.size == (W, H), (view, out.size)
    name = f'fence-sop-2000-zinc-{view}'
    out.save(f'{DST}/{name}.webp', 'WEBP', quality=84, method=6)
    out.resize((640, 853), Image.LANCZOS).save(f'{DST}/{name}-sm.webp', 'WEBP', quality=80, method=6)
    print(name)
