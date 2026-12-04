# Контури лазерних прорізів у накладках шафи IRON CUSTOMS → tex/cabinet_shapes.json (мм).
# Накладка = суцільний лист мінус прорізи; кожна суцільна ділянка — окремий контур з отворами.
import json, os
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, 'tex')
RES = 4.0                                   # пікселів на мм
CW, CD, CH, FOOT, BASE_H, TOP_H, T = 900, 600, 1800, 15, 50, 40, 40
OX = CW / 2 - T; OY0 = FOOT + BASE_H; OY1 = CH - TOP_H
GAP = 3; DW = (2 * OX - 3 * GAP) / 2; DH = (OY1 - OY0) - 2 * GAP
HANDLE = dict(w=134, h=248, fromTop=818)
BULL_MAP = dict(x0=9.3, y0=64.0, w=396.7, h=619.8)
TEXT_BOX = dict(x0=65, x1=168, y0=827, y1=1418)

def px(v): return int(round(v * RES))

def stadium(draw, cx, cy, w, h):
    r = w / 2; s = h / 2 - r
    draw.rectangle([px(cx - r), px(cy - s), px(cx + r), px(cy + s)], fill=255)
    draw.ellipse([px(cx - r), px(cy - s - r), px(cx + r), px(cy - s + r)], fill=255)
    draw.ellipse([px(cx - r), px(cy + s - r), px(cx + r), px(cy + s + r)], fill=255)

def oswald():
    ttf = '/tmp/oswald-700.ttf'
    if not os.path.exists(ttf):
        f = TTFont(os.path.join(HERE, 'node_modules/@fontsource/oswald/files/oswald-latin-700-normal.woff')); f.flavor = None; f.save(ttf)
    return ttf

def text_layer(Wpx, Hpx):
    font = ImageFont.truetype(oswald(), 600)
    txt = 'IRON CUSTOMS'
    l, t, r, b = font.getbbox(txt)
    im = Image.new('L', (r - l + 40, b - t + 40), 0)
    ImageDraw.Draw(im).text((20 - l, 20 - t), txt, font=font, fill=255)
    bb = im.getbbox(); im = im.crop(bb)
    L = TEXT_BOX['y1'] - TEXT_BOX['y0']; C = TEXT_BOX['x1'] - TEXT_BOX['x0']
    im = im.resize((px(L), px(C)), Image.LANCZOS)          # довжина × висота літер
    im = im.rotate(-90, expand=True)                        # за годинниковою: читається згори вниз
    layer = Image.new('L', (Wpx, Hpx), 0)
    layer.paste(im, (px(TEXT_BOX['x0']), px(TEXT_BOX['y0'])))
    return layer

def bull_layer(Wpx, Hpx):
    b = Image.open(os.path.join(TEX, 'bull.png')).convert('L')
    b = b.resize((px(BULL_MAP['w']), px(BULL_MAP['h'])), Image.LANCZOS)
    layer = Image.new('L', (Wpx, Hpx), 0)
    layer.paste(b, (px(BULL_MAP['x0']), px(BULL_MAP['y0'])))
    return layer

def solids(cut, w_mm, h_mm, eps=0.7):
    """cut: uint8 (255 = прорізано). Повертає суцільні ділянки: [{outer:[[x,y]...], holes:[[...]]}] у мм, y донизу."""
    solid = np.where(cut > 127, 0, 255).astype(np.uint8)
    cs, hier = cv2.findContours(solid, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    out = []
    if hier is None: return out
    hier = hier[0]
    def poly(c):
        a = cv2.approxPolyDP(c, eps, True).reshape(-1, 2)
        return [[round(float(x) / RES, 2), round(float(y) / RES, 2)] for x, y in a]
    for i, c in enumerate(cs):
        if hier[i][3] != -1: continue                     # лише зовнішні контури
        if cv2.contourArea(c) < 20: continue
        holes = []; j = hier[i][2]
        while j != -1:
            if cv2.contourArea(cs[j]) >= 6: holes.append(poly(cs[j]))
            j = hier[j][0]
        out.append({'outer': poly(c), 'holes': holes})
    return out

def door(side):
    Wpx, Hpx = px(DW), px(DH)
    cut = Image.new('L', (Wpx, Hpx), 0)
    d = ImageDraw.Draw(cut)
    if side == 'left':                                       # u від зовнішнього (лівого) краю
        cut = Image.fromarray(np.maximum(np.asarray(cut), np.asarray(text_layer(Wpx, Hpx))))
        d = ImageDraw.Draw(cut); stadium(d, DW + GAP / 2, HANDLE['fromTop'], HANDLE['w'], HANDLE['h'])
    else:                                                    # u від внутрішнього (лівого) краю
        cut = Image.fromarray(np.maximum(np.asarray(cut), np.asarray(bull_layer(Wpx, Hpx))))
        d = ImageDraw.Draw(cut); stadium(d, -GAP / 2, HANDLE['fromTop'], HANDLE['w'], HANDLE['h'])
    a = np.asarray(cut).copy()
    a[:, :2] = 0; a[:, -2:] = 0; a[:2, :] = 0; a[-2:, :] = 0   # край накладки цілий (крім ручки)
    if side == 'left': a[:, -2:] = np.asarray(cut)[:, -2:]
    else: a[:, :2] = np.asarray(cut)[:, :2]
    return solids(a, DW, DH)

def side_panel(h_mm):
    w_mm = CD - 2 * T
    im = Image.new('L', (px(w_mm), px(h_mm)), 0); d = ImageDraw.Draw(im)
    i = 16; lw = max(1, px(3.5))
    d.rectangle([px(i), px(i), px(w_mm - i), px(h_mm - i)], outline=255, width=lw)
    d.line([px(i), px(i), px(w_mm - i), px(h_mm - i)], fill=255, width=lw)
    d.line([px(w_mm - i), px(i), px(i), px(h_mm - i)], fill=255, width=lw)
    return solids(np.asarray(im), w_mm, h_mm)

data = {
    'door': {'w': DW, 'h': DH},
    'left': door('left'), 'right': door('right'),
    'sideUpper': {'w': CD - 2 * T, 'h': OY1 - (CH / 2 + 20), 'shapes': side_panel(OY1 - (CH / 2 + 20))},
    'sideLower': {'w': CD - 2 * T, 'h': (CH / 2 - 20) - OY0, 'shapes': side_panel((CH / 2 - 20) - OY0)},
}
json.dump(data, open(os.path.join(TEX, 'cabinet_shapes.json'), 'w'))
for k in ('left', 'right'):
    print(k, 'shapes', len(data[k]), 'holes', sum(len(s['holes']) for s in data[k]), 'points', sum(len(s['outer']) + sum(len(h) for h in s['holes']) for s in data[k]))
for k in ('sideUpper', 'sideLower'):
    print(k, 'shapes', len(data[k]['shapes']))
