# Фото «Фітинг здвоєний» (замовлення №97; квадрат 1600 × 1600 на білому з чату «Дизайнер»,
# Google Диск: «Замовлення №97 — Фітинг здвоєний (IB-2026-0104)» → «Фото для продажу» → «Сайт ironbuild.org»)
# → кадри магазину 1200 × 1600 (3:4) + -sm 640 × 853.
#   python3 fitting97_convert.py <папка з fitting-dvoinyi-01…08.webp> ../_build/managed/shop/img
# Фітинг широкий (330 мм), тож кадри на білому не обрізаємо, а добудовуємо білим до 3:4 навколо виробу з тінню;
# крупні плани (05 — отвір під твістлок, 07 — кут) — обрізаємо по центру.
import os, sys
import numpy as np
from PIL import Image

SRC, DST = sys.argv[1], sys.argv[2]
os.makedirs(DST, exist_ok=True)
W, H = 1200, 1600


def fit_white(im, margin=0.07):
    a = np.asarray(im.convert('L'))
    ys, xs = np.where(a < 250)                     # виріб разом із тінню
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    bw, bh = x1 - x0, y1 - y0
    w = max(bw * (1 + 2 * margin), bh * (1 + 2 * margin) * W / H)
    h = w * H / W
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    box = (round(cx - w / 2), round(cy - h / 2), round(cx + w / 2), round(cy + h / 2))
    canvas = Image.new('RGB', (box[2] - box[0], box[3] - box[1]), (255, 255, 255))
    canvas.paste(im, (-box[0], -box[1]))
    return canvas.resize((W, H), Image.LANCZOS)


def crop(im):
    x0 = (im.width - W) // 2
    return im.crop((x0, 0, x0 + W, H))


JOBS = [  # (ракурс у магазині, вихідний кадр, обробка)
    ('hero', 1, fit_white),      # основою догори, ракурс як ізометрія креслення
    ('installed', 2, fit_white), # основою донизу, як на кресленні
    ('dims', 8, fit_white),      # габарити 330 × 212 × 120 мм
    ('front', 3, fit_white),     # вид А: пази в передній стінці
    ('base', 4, fit_white),      # вид на основу: 2 отвори під твістлок
    ('end', 6, fit_white),       # торець
    ('aperture', 5, crop),       # отвір під твістлок крупно
    ('corner', 7, crop),         # кут і скіс основи
]
for view, n, fn in JOBS:
    out = fn(Image.open(os.path.join(SRC, f'fitting-dvoinyi-{n:02d}.webp')).convert('RGB'))
    assert out.size == (W, H)
    name = f'fitting-twin-black-{view}'
    out.save(f'{DST}/{name}.webp', 'WEBP', quality=84, method=6)
    out.resize((640, 853), Image.LANCZOS).save(f'{DST}/{name}-sm.webp', 'WEBP', quality=80, method=6)
    print(name)
