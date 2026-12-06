# Рендери полиці над АКБ 007-10 (опція до стійки 007 / 3.0) — квадрат 1600 × 1600 з чату «Дизайнер»
# (архів polytsia-007-10-rendery.zip, Google Диск: «Опции для стойки 3.0» → «Полиця над АКБ 007-10_а» → «Рендери»)
# → кадри магазину 1200 × 1600 (3:4) + -sm 640 × 853.
#   python3 shelf007_10_convert.py <розпакований архів> ../_build/managed/shop/img
# Полиця широка (520 мм), тож кадри на білому не обрізаємо, а добудовуємо білим до 3:4 навколо виробу з тінню
# (головне фото в усіх кольорах — з однаковою рамкою); крупні плани — обрізаємо;
# «кольори» — вписуємо з полями кольору фону, підписи — як на сайті (білий / темно-сірий RAL 7026 / чорний);
# «на стійці» — обрізаємо, підпис «умовно» переносимо у 2 рядки.
import sys, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
SRC, DST = sys.argv[1], sys.argv[2]
os.makedirs(DST, exist_ok=True)
W, H = 1200, 1600
BOLD = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
REG = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'


def white_box(im, margin=0.07):
    a = np.asarray(im.convert('L'))
    ys, xs = np.where(a < 250)                     # виріб разом із тінню
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    w = max((x1 - x0) * (1 + 2 * margin), (y1 - y0) * (1 + 2 * margin) * W / H)
    h = w * H / W
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return (round(cx - w / 2), round(cy - h / 2), round(cx + w / 2), round(cy + h / 2))


def fit_white(im, box=None):
    box = box or white_box(im)
    canvas = Image.new('RGB', (box[2] - box[0], box[3] - box[1]), (255, 255, 255))
    canvas.paste(im, (-box[0], -box[1]))
    return canvas.resize((W, H), Image.LANCZOS)


def crop(im, x0=None):
    x0 = (im.width - W) // 2 if x0 is None else x0
    return im.crop((x0, 0, x0 + W, H))


def colors(im):
    a = np.asarray(im).copy()
    a[765:873, :] = a[760, 5]                      # старі підписи «RAL 9003 / білий», «RAL 7026 / …» — фоном
    a[1450:1557, :] = a[760, 5]                    # «RAL 9005 / чорний»
    s = Image.fromarray(a).resize((W, W), Image.LANCZOS)
    out = Image.new('RGB', (W, H), s.getpixel((2, 2))); out.paste(s, (0, (H - W) // 2))
    d = ImageDraw.Draw(out); fb = ImageFont.truetype(BOLD, 30); fr = ImageFont.truetype(REG, 25)
    for cx, y, name, sub in ((304, 781, 'Білий', ''), (896, 781, 'Темно-сірий', 'RAL 7026'), (600, 1294, 'Чорний', '')):
        d.text((cx, y), name, font=fb, fill=(30, 30, 30), anchor='mt')
        if sub: d.text((cx, y + 40), sub, font=fr, fill=(66, 66, 66), anchor='mt')
    return out


def onrack(im):
    a = np.asarray(im).copy()
    a[56:106, :] = 255                             # старий підпис в один рядок (рядки 64…100) — білим
    im = crop(Image.fromarray(a))
    d = ImageDraw.Draw(im); f = ImageFont.truetype(BOLD, 28)
    for i, t in enumerate(['Стійка, АКБ та інвертор — умовно,', 'у комплект не входять']):
        d.text((W / 2, 16 + i * 38), t, font=f, fill=(34, 38, 40), anchor='mt')
    return im


def src(name):
    return Image.open(os.path.join(SRC, name)).convert('RGB')


main_box = white_box(src('site/polytsia-007-10-01.webp'))   # одна рамка для головного фото в 3 кольорах
JOBS = [  # (вихідна назва, файл, обробка)
    ('shelf-007-10-ral7026-main', 'site/polytsia-007-10-01.webp', lambda im: fit_white(im, main_box)),
    ('shelf-007-10-ral7026-front', 'site/polytsia-007-10-02.webp', fit_white),
    ('shelf-007-10-ral7026-side', 'site/polytsia-007-10-03.webp', fit_white),
    ('shelf-007-10-ral7026-back', 'site/polytsia-007-10-04.webp', fit_white),
    ('shelf-007-10-ral7026-perf', 'site/polytsia-007-10-05.webp', crop),
    ('shelf-007-10-ral7026-mount', 'site/polytsia-007-10-06.webp', lambda im: crop(im, 330)),
    ('shelf-007-10-ral7026-dims', 'site/polytsia-007-10-07.webp', fit_white),
    ('shelf-007-10-ral7026-colors', 'site/polytsia-007-10-08.webp', colors),
    ('shelf-007-10-ral7026-onrack', 'site/polytsia-007-10-09.webp', onrack),
    ('shelf-007-10-white-main', 'kolory-site/polytsia-007-10-ral9003-01.webp', lambda im: fit_white(im, main_box)),
    ('shelf-007-10-black-main', 'kolory-site/polytsia-007-10-ral9005-01.webp', lambda im: fit_white(im, main_box)),
]
for name, f, fn in JOBS:
    out = fn(src(f))
    assert out.size == (W, H), (name, out.size)
    out.save(f'{DST}/{name}.webp', 'WEBP', quality=84, method=6)
    out.resize((640, 853), Image.LANCZOS).save(f'{DST}/{name}-sm.webp', 'WEBP', quality=80, method=6)
    print(name)
