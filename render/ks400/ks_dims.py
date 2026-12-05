"""Розміри на кадрі КС400 для магазину — у стилі dims_overlay() з render/blender_render.py сайту.
Запуск: python3 ks_dims.py <кадр.png>   (поруч має лежати <кадр>_dims.json від scene.py shop_dims)"""
import json, math, os, sys
from PIL import Image, ImageDraw, ImageFont
TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tex')
png = sys.argv[1]
P = json.load(open(png[:-4] + '_dims.json'))
im = Image.open(png).convert('RGB')
W, H = im.size
d = ImageDraw.Draw(im, 'RGBA')
S = min(W, H) / 1200
fl = ImageFont.truetype(f'{TEX}/manrope-800-latin.ttf', int(34 * S))
fc = ImageFont.truetype(f'{TEX}/manrope-800-cyr.ttf', int(34 * S))
col = (251, 248, 243, 255)


def ln(a, c, w=2.2, op=1.0):
    d.line([tuple(a), tuple(c)], fill=(251, 248, 243, int(255 * op)), width=max(1, round(w * S)))


def arrow(a, c):
    dx, dy = c[0] - a[0], c[1] - a[1]
    l = math.hypot(dx, dy)
    ux, uy = dx / l, dy / l
    L, Wd = 15 * S, 5.5 * S
    d.polygon([tuple(c), (c[0] - ux * L - uy * Wd, c[1] - uy * L + ux * Wd), (c[0] - ux * L + uy * Wd, c[1] - uy * L - ux * Wd)], fill=col)


def dim(a, c):
    ln(a, c)
    arrow(a, c)
    arrow(c, a)


def label(p, num, anchor='m'):
    t1, t2 = num, ' мм'
    w1, w2 = d.textlength(t1, font=fl), d.textlength(t2, font=fc)
    tw = w1 + w2
    x = p[0] - (tw if anchor == 'r' else tw / 2)
    y = p[1] - 20 * S
    for tx, font, s in ((x, fl, t1), (x + w1, fc, t2)):
        d.text((tx, y), s, font=font, fill=col, stroke_width=round(3 * S), stroke_fill=(40, 32, 26, 90))


# висота над ґрунтом: вертикаль ліворуч від виробу
top, bot = P['top'], P['bot']
xl = min(top[0], bot[0]) - 0.2 * W
for p in (top, bot):
    ln(p, (xl - 18 * S, p[1]), 1.4, 0.75)
dim((xl, bot[1]), (xl, top[1]))
label((xl - 16 * S, (top[1] + bot[1]) / 2), '805', 'r')
# ⌀400 над решіткою
g0, g1, g0u, g1u = P['g0'], P['g1'], P['g0u'], P['g1u']
for a, b in ((g0, g0u), (g1, g1u)):
    k = 18 * S / max(1.0, math.hypot(b[0] - a[0], b[1] - a[1]))
    ln(a, (b[0] + (b[0] - a[0]) * k, b[1] + (b[1] - a[1]) * k), 1.4, 0.75)
dim(g0u, g1u)
label(((g0u[0] + g1u[0]) / 2, (g0u[1] + g1u[1]) / 2 - 30 * S), 'Ø400')
im.save(png)
print('dims ok', png)
