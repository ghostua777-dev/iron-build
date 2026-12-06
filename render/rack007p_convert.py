# Рендери 007П (квадрат 1600 × 1600 з чату «Дизайнер», архів stiika-007p-rendery.zip на Диску, папка «Рендери» стійки 007П)
# → кадри магазину 1200 × 1600 (3:4) + -sm 640 × 853.
#   python3 rack007p_convert.py <розпакований архів> ../_build/managed/shop/img
# Предмет по центру — обрізаємо краї; кадр «кольори» — вписуємо з полями кольору фону;
# кадр «з обладнанням» — обрізаємо, а підпис «показані умовно» переносимо у 2 рядки (старий зафарбовуємо стіною).
import sys, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
SRC, DST = sys.argv[1], sys.argv[2]
os.makedirs(DST, exist_ok=True)
W, H = 1200, 1600
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'

def crop(im):
    x0 = (im.width - W) // 2
    return im.crop((x0, 0, x0 + W, H))

def pad(im):
    bg = im.getpixel((2, 2))
    s = im.resize((W, W), Image.LANCZOS)
    out = Image.new('RGB', (W, H), bg); out.paste(s, (0, (H - W) // 2))
    return out

def relabel(im):
    a = np.asarray(im).astype(np.float32).copy()
    # старий підпис: світла плашка в рядках ~49…116 — заливаємо стіною (лінійно між рядками над і під плашкою)
    y0, y1, x0, x1 = 40, 126, 130, 1470
    top, bot = a[y0 - 1, x0:x1], a[y1 + 1, x0:x1]
    for y in range(y0, y1 + 1):
        t = (y - (y0 - 1)) / (y1 + 1 - (y0 - 1))
        a[y, x0:x1] = top * (1 - t) + bot * t
    im = crop(Image.fromarray(a.clip(0, 255).astype(np.uint8)))
    d = ImageDraw.Draw(im); f = ImageFont.truetype(FONT, 30)
    lines = ['Інвертор і АКБ показані умовно —', 'у комплект не входять']
    ws = [d.textlength(t, font=f) for t in lines]; bw = max(ws) + 40; bh = 2 * 40 + 20
    bx, by = (W - bw) / 2, 26
    d.rounded_rectangle((bx, by, bx + bw, by + bh), 13, fill=(250, 250, 248))
    for i, (t, w) in enumerate(zip(lines, ws)):
        d.text(((W - w) / 2, by + 11 + i * 40), t, font=f, fill=(34, 38, 40))
    return im

JOBS = [  # (вихідна назва, файл, обробка)
    ('rack-007p-ral7026-hero', 'site/stiika-007p-01.webp', crop),
    ('rack-007p-ral7026-inuse', 'site/stiika-007p-10.webp', relabel),
    ('rack-007p-ral7026-dims', 'site/stiika-007p-08.webp', crop),
    ('rack-007p-ral7026-front', 'site/stiika-007p-02.webp', crop),
    ('rack-007p-ral7026-side', 'site/stiika-007p-03.webp', crop),
    ('rack-007p-ral7026-back', 'site/stiika-007p-04.webp', crop),
    ('rack-007p-ral7026-base', 'site/stiika-007p-05.webp', crop),
    ('rack-007p-ral7026-rod', 'site/stiika-007p-06.webp', crop),
    ('rack-007p-ral7026-wall', 'site/stiika-007p-07.webp', crop),
    ('rack-007p-ral7026-colors', 'site/stiika-007p-09.webp', pad),
    ('rack-007p-white-hero', 'kolory-site/stiika-007p-ral9003-01.webp', crop),
    ('rack-007p-black-hero', 'kolory-site/stiika-007p-ral9005-01.webp', crop),
]
for name, src, fn in JOBS:
    out = fn(Image.open(os.path.join(SRC, src)).convert('RGB'))
    assert out.size == (W, H), (name, out.size)
    out.save(f'{DST}/{name}.webp', 'WEBP', quality=84, method=6)
    out.resize((640, 853), Image.LANCZOS).save(f'{DST}/{name}-sm.webp', 'WEBP', quality=80, method=6)
    print(name)
