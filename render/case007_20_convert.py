# Рендери шафи-кожуха 007-20 (опція до стійки 007 / 3.0) — квадрат 1600 × 1600 з чату «Дизайнер»
# (архів «Рендери» в папці «Опции для стойки 3.0» на Диску) → кадри магазину 1200 × 1600 (3:4) + -sm 640 × 853.
#   python3 case007_20_convert.py <розпакований архів> ../_build/managed/shop/img
# Шафа по центру — обрізаємо краї; крупний план вікна — вписуємо, поля добудовуємо крайніми рядками (рівна стінка дверей);
# «кольори» — вписуємо з полями кольору фону, підписи кольорів — як на сайті (білий / темно-сірий RAL 7026 / чорний);
# «в інтер'єрі» — обрізаємо, підпис «умовно» переносимо у 2 рядки (старий зафарбовуємо стіною).
import sys, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
SRC, DST = sys.argv[1], sys.argv[2]
os.makedirs(DST, exist_ok=True)
W, H = 1200, 1600
BOLD = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
REG = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'

def crop(im, x0=None):
    x0 = (im.width - W) // 2 if x0 is None else x0
    return im.crop((x0, 0, x0 + W, H))

def extend(im):
    # 1600² → 1200² і поля зверху/знизу повторенням крайніх рядків (на кадрі — рівна фарбована стінка)
    a = np.asarray(im.resize((W, W), Image.LANCZOS))
    p = (H - W) // 2
    return Image.fromarray(np.pad(a, ((p, H - W - p), (0, 0), (0, 0)), mode='edge'))

def fill_rows(a, y0, y1, x0, x1):
    # зафарбувати прямокутник лінійно між рядком над ним і рядком під ним
    top, bot = a[y0 - 1, x0:x1].copy(), a[y1 + 1, x0:x1].copy()
    for y in range(y0, y1 + 1):
        t = (y - (y0 - 1)) / (y1 + 1 - (y0 - 1))
        a[y, x0:x1] = top * (1 - t) + bot * t

def colors(im):
    a = np.asarray(im).astype(np.float32).copy()
    a[1400:1515, :] = a[1390, 5]                  # старі підписи «RAL 9003 / білий …» — фоном
    s = Image.fromarray(a.clip(0, 255).astype(np.uint8)).resize((W, W), Image.LANCZOS)
    bg = s.getpixel((2, 2))
    out = Image.new('RGB', (W, H), bg); out.paste(s, (0, (H - W) // 2))
    d = ImageDraw.Draw(out); fb = ImageFont.truetype(BOLD, 30); fr = ImageFont.truetype(REG, 25)
    for cx, name, sub in ((200, 'Білий', ''), (600, 'Темно-сірий', 'RAL 7026'), (1000, 'Чорний', '')):
        d.text((cx, 1262), name, font=fb, fill=(30, 30, 30), anchor='mt')
        if sub: d.text((cx, 1302), sub, font=fr, fill=(66, 66, 66), anchor='mt')
    return out

def room(im):
    a = np.asarray(im).astype(np.float32).copy()
    fill_rows(a, 45, 120, 124, 1476)              # стара плашка підпису (рядки 49…116, x 130…1470)
    im = crop(Image.fromarray(a.clip(0, 255).astype(np.uint8)))
    d = ImageDraw.Draw(im); f = ImageFont.truetype(BOLD, 30)
    lines = ['Інвертор і АКБ всередині — умовно,', 'у комплект не входять']
    ws = [d.textlength(t, font=f) for t in lines]; bw = max(ws) + 40; bh = 2 * 40 + 20
    bx, by = (W - bw) / 2, 26
    d.rounded_rectangle((bx, by, bx + bw, by + bh), 13, fill=(250, 250, 248))
    for i, (t, w) in enumerate(zip(lines, ws)):
        d.text(((W - w) / 2, by + 11 + i * 40), t, font=f, fill=(34, 38, 40))
    return im

JOBS = [  # (вихідна назва, файл, обробка)
    ('case-007-20-ral7026-main', 'site/shafa-kozhukh-007-20-01.webp', crop),
    ('case-007-20-ral7026-front', 'site/shafa-kozhukh-007-20-02.webp', crop),
    ('case-007-20-ral7026-side', 'site/shafa-kozhukh-007-20-03.webp', crop),
    ('case-007-20-ral7026-open', 'site/shafa-kozhukh-007-20-04.webp', crop),       # підпис «умовно» вміщується — лишаємо
    ('case-007-20-ral7026-lock', 'site/shafa-kozhukh-007-20-05.webp', lambda im: crop(im, 140)),
    ('case-007-20-ral7026-window', 'site/shafa-kozhukh-007-20-06.webp', extend),
    ('case-007-20-ral7026-roof', 'site/shafa-kozhukh-007-20-07.webp', lambda im: crop(im, 170)),
    ('case-007-20-ral7026-dims', 'site/shafa-kozhukh-007-20-08.webp', crop),
    ('case-007-20-ral7026-colors', 'site/shafa-kozhukh-007-20-09.webp', colors),
    ('case-007-20-ral7026-room', 'site/shafa-kozhukh-007-20-10.webp', room),
    ('case-007-20-white-main', 'kolory-site/shafa-kozhukh-007-20-ral9003-01.webp', crop),
    ('case-007-20-black-main', 'kolory-site/shafa-kozhukh-007-20-ral9005-01.webp', crop),
]
for name, src, fn in JOBS:
    out = fn(Image.open(os.path.join(SRC, src)).convert('RGB'))
    assert out.size == (W, H), (name, out.size)
    out.save(f'{DST}/{name}.webp', 'WEBP', quality=84, method=6)
    out.resize((640, 853), Image.LANCZOS).save(f'{DST}/{name}-sm.webp', 'WEBP', quality=80, method=6)
    print(name)
