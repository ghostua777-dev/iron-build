# Рендери адресної таблички IR-AT1000 (чат «Дизайнер», архів tablychka-ir-at1000-rendery.zip, папка site/:
# 9 кадрів WebP 1600 × 1600; Google Диск: «01 Замовлення» → «Адресна табличка 15 FERN STREET» → «Рендери»)
# → кадри магазину 1200 × 1600 (3:4) + -sm 640 × 853.
#   python3 render/sign_at1000_convert.py <розпакований архів>/site _build/managed/shop/img
# Табличка широка, тому загальні плани не обрізаємо, а вписуємо по ширині 1200 × 1200 і добудовуємо 3:4:
#   білий фон — білим; стіна — продовжуємо крайні ряди (віньєтку — далі тим самим темпом, вертикальні деталі
#   на кшталт дерев'яних ламелей тягнуться вгору й униз), зі злегка розмитим переходом.
# Крупні плани («соти» й номер, золоті літери) — вирізаємо 1200 × 1600 з квадрата.
import sys, os
import numpy as np
from PIL import Image, ImageFilter
SRC, DST = sys.argv[1], sys.argv[2]
os.makedirs(DST, exist_ok=True)
W, H, PAD = 1200, 1600, 200
rng = np.random.default_rng(7)


def load(n):
    return Image.open(os.path.join(SRC, f'tablychka-ir-at1000-{n:02d}.webp')).convert('RGB')


def white(im):
    out = Image.new('RGB', (W, H), (255, 255, 255))
    out.paste(im.resize((W, W), Image.LANCZOS), (0, PAD))
    return out


def side_rows(a, top):
    """Продовження стіни на PAD рядків над (top) або під кадром; a — float-масив 1200 × 1200 × 3."""
    edge = a[:12] if top else a[-12:]
    prof = edge.mean(0)                                   # профіль по стовпцях (1200 × 3)
    first = a[0] if top else a[-1]
    b1 = a[:30].mean() if top else a[-30:].mean()
    b2 = a[30:60].mean() if top else a[-60:-30].mean()
    g = b1 / b2                                           # як змінюється яскравість на 30 рядків до краю
    hf = (edge - np.stack([np.convolve(edge[:, :, c].mean(0), np.ones(9) / 9, 'same') for c in range(3)], -1)).std()
    noise = min(float(hf), 2.5)
    rows = []
    for d in range(1, PAD + 1):                           # d — відстань від краю кадру
        f = float(np.clip(g ** (d / 30), 0.86, 1.04))
        r = prof * f
        if d <= 16:                                       # плавний перехід від справжнього крайнього ряду
            w = 1 - d / 16
            r = w * first + (1 - w) * r
        sig = 0.5 + 2.5 * d / PAD                         # трохи розмиваємо далі від кадру
        k = int(3 * sig) * 2 + 1
        ker = np.exp(-0.5 * ((np.arange(k) - k // 2) / sig) ** 2); ker /= ker.sum()
        r = np.stack([np.convolve(np.pad(r[:, c], k // 2, mode='edge'), ker, 'valid') for c in range(3)], -1)
        r = r + rng.normal(0, noise, r.shape)
        rows.append(r)
    ext = np.stack(rows)                                  # [d=1 … PAD]
    return ext[::-1] if top else ext


def wall(im):
    a = np.asarray(im.resize((W, W), Image.LANCZOS)).astype(np.float32)
    out = np.concatenate([side_rows(a, True), a, side_rows(a, False)])
    return Image.fromarray(out.clip(0, 255).astype(np.uint8))


def crop(x0):
    return lambda im: im.crop((x0, 0, x0 + W, H))


JOBS = [  # (ракурс, кадр архіву, обробка)
    ('night', 2, wall),          # ніч, ореол на стіні — головне фото
    ('hero', 1, white),          # на білому, 3/4
    ('nightfront', 3, wall),     # ніч, спереду
    ('close', 4, crop(200)),     # ніч, «соти» й номер крупно
    ('day', 5, wall),            # день
    ('letters', 6, crop(0)),     # день, золоті літери на чорному муарі
    ('side', 7, white),          # збоку: глибина й плити
    ('dims', 8, white),          # габарити
    ('dusk', 9, wall),           # сутінки, фасад
]
for view, n, fn in JOBS:
    out = fn(load(n))
    assert out.size == (W, H), (view, out.size)
    name = f'sign-at1000-black-gold-{view}'
    out.save(f'{DST}/{name}.webp', 'WEBP', quality=84, method=6)
    out.resize((640, 853), Image.LANCZOS).save(f'{DST}/{name}-sm.webp', 'WEBP', quality=80, method=6)
    print(name)
