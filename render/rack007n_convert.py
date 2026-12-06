# Рендери низької стійки 007Н (білий RAL 9003, за п. 6 СБ) — квадрат 1600 × 1600 з чату «Дизайнер»
# (архів stiika-007n-rendery.zip, папка site/; Google Диск: «Инверторная стойка низкая» → «…007Н_а» → «Рендери»)
# → кадри магазину 1200 × 1600 (3:4) + -sm 640 × 853.
#   python3 rack007n_convert.py <розпакований архів> ../_build/managed/shop/img
# Стійка вузька й висока — обрізаємо краї (крупні плани — зі зсувом на деталь);
# «з інвертором і АКБ» — обрізаємо, підпис «умовно» переносимо у 2 рядки (стару плашку зафарбовуємо стіною).
import sys, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
SRC, DST = sys.argv[1], sys.argv[2]
os.makedirs(DST, exist_ok=True)
W, H = 1200, 1600
BOLD = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'


def crop(im, x0=None):
    x0 = (im.width - W) // 2 if x0 is None else x0
    return im.crop((x0, 0, x0 + W, H))


def relabel(im):
    a = np.asarray(im).astype(np.float32).copy()
    y0, y1, x0, x1 = 45, 120, 147, 1453            # стара плашка (рядки 49…116, x 153…1447) з запасом
    top, bot = a[y0 - 1, x0:x1].copy(), a[y1 + 1, x0:x1].copy()
    for y in range(y0, y1 + 1):
        t = (y - (y0 - 1)) / (y1 + 1 - (y0 - 1))
        a[y, x0:x1] = top * (1 - t) + bot * t
    im = crop(Image.fromarray(a.clip(0, 255).astype(np.uint8)))
    d = ImageDraw.Draw(im); f = ImageFont.truetype(BOLD, 30)
    lines = ['Інвертор і АКБ показані умовно —', 'у комплект не входять']
    ws = [d.textlength(t, font=f) for t in lines]; bw = max(ws) + 40; bh = 2 * 40 + 20
    bx, by = (W - bw) / 2, 26
    d.rounded_rectangle((bx, by, bx + bw, by + bh), 13, fill=(250, 250, 248))
    for i, (t, w) in enumerate(zip(lines, ws)):
        d.text(((W - w) / 2, by + 11 + i * 40), t, font=f, fill=(34, 38, 40))
    return im


JOBS = [  # (вихідна назва, кадр, обробка)
    ('hero', '01', crop),
    ('front', '02', crop),
    ('side', '03', crop),
    ('back', '04', crop),
    ('logo', '05', lambda im: crop(im, 400)),      # логотип на стійці + панель
    ('base', '06', lambda im: crop(im, 300)),      # з'єднувальна пластина й дно
    ('shelf', '07', lambda im: crop(im, 380)),     # кріплення полиці й панелей
    ('dims', '08', crop),
    ('inuse', '09', relabel),
]
for view, n, fn in JOBS:
    out = fn(Image.open(os.path.join(SRC, f'site/stiika-007n-{n}.webp')).convert('RGB'))
    assert out.size == (W, H), (view, out.size)
    name = f'rack-007n-white-{view}'
    out.save(f'{DST}/{name}.webp', 'WEBP', quality=84, method=6)
    out.resize((640, 853), Image.LANCZOS).save(f'{DST}/{name}-sm.webp', 'WEBP', quality=80, method=6)
    print(name)
