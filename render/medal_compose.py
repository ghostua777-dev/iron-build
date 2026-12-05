# Медальниці: фото власника (чорні, на білому) → колір RAL 7026 на стіні студії, як інші фото Iron Shop.
# Для кожного малюнка два кадри 1200 × 1600 (+ 640 × 853): загальний і з розміром ширини 450 мм.
#   python3 medal_compose.py medal_src ../_build/managed/shop/img
import sys, os, numpy as np
from PIL import Image, ImageFilter, ImageDraw, ImageFont
TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tex')
rng = np.random.default_rng(3)
W, H = 1200, 1600
def wall():
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    base = np.array([146, 132, 118], np.float32)
    g = 0.92 + 0.16 * (1 - y / H) - 0.06 * (x / W)            # light from the upper left
    img = base[None, None, :] * g[..., None]
    # soft window light: two tall slanted panes, blurred
    m = Image.new('L', (W, H), 0); d = ImageDraw.Draw(m)
    for x0 in (-80, 230):
        d.polygon([(x0, 40), (x0 + 250, 0), (x0 + 330, 700), (x0 + 80, 740)], fill=70)
    d.rectangle([0, 0, 0, 0], fill=0)
    m = np.asarray(m.filter(ImageFilter.GaussianBlur(38)), np.float32) / 255
    img = img * (1 + 0.55 * m[..., None])
    r2 = ((x - W / 2) / (W / 2)) ** 2 * 0.8 + ((y - H / 2) / (H / 2)) ** 2 * 0.8
    img = img * (1 - 0.10 * np.clip(r2, 0, 1.6))[..., None]
    return img
def layers(path):
    src = np.asarray(Image.open(path).convert('L'), np.float32)
    solid = Image.fromarray(((src < 110) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
    solid = np.asarray(solid, np.float32) / 255
    a_prod = np.clip((205 - src) / 145, 0, 1) * solid
    a_shad = np.clip((252 - src) / 130, 0, 1) * (1 - solid) * 0.85
    t = np.clip(src / 70, 0, 1)
    dark, light = np.array([33, 41, 44], np.float32), np.array([76, 90, 94], np.float32)
    col = dark[None, None] * (1 - t[..., None]) + light[None, None] * t[..., None]
    ys, xs = np.where(a_prod > 0.5)
    box = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
    return col, a_prod, a_shad, box
def compose(path, out):
    col, ap, ash, (x0, y0, x1, y1) = layers(path)
    pad = 30; x0 = max(0, x0 - pad); y0 = max(0, y0 - pad); x1 = min(col.shape[1], x1 + pad); y1 = min(col.shape[0], y1 + pad)
    col, ap, ash = col[y0:y1, x0:x1], ap[y0:y1, x0:x1], ash[y0:y1, x0:x1]
    tw = 1020; s = tw / col.shape[1]; th = int(col.shape[0] * s)
    rs = lambda a, mode: np.asarray(Image.fromarray(a).resize((tw, th), mode), np.float32)
    colr = np.stack([rs(col[..., i].astype(np.uint8), Image.LANCZOS) for i in range(3)], -1)
    apr = rs((ap * 255).astype(np.uint8), Image.LANCZOS) / 255
    ashr = rs((ash * 255).astype(np.uint8), Image.LANCZOS) / 255
    img = wall()
    ox, oy = (W - tw) // 2, int(H * 0.47 - th / 2)
    # soft contact shadow of the plate (it stands off the wall on the screws)
    sh = Image.new('L', (W, H), 0); sh.paste(Image.fromarray((apr * 255).astype(np.uint8)), (ox + 6, oy + 9))
    sh = np.asarray(sh.filter(ImageFilter.GaussianBlur(9)), np.float32) / 255 * 0.30
    img = img * (1 - sh[..., None])
    reg = img[oy:oy + th, ox:ox + tw]
    reg = reg * (1 - ashr[..., None] * 0.6)                     # original hook shadows
    reg = reg * (1 - apr[..., None]) + colr * apr[..., None]
    img[oy:oy + th, ox:ox + tw] = reg
    img = np.clip(img + rng.normal(0, 1.5, (H, W, 1)), 0, 255).astype(np.uint8)
    im = Image.fromarray(img)
    save(im, out)
    # кадр з розміром: ширина виробу 450 мм
    cols = np.where(apr.max(axis=0) > 0.5)[0]; rows = np.where(apr.max(axis=1) > 0.5)[0]
    L, R, B = ox + cols.min(), ox + cols.max(), oy + rows.max()
    dm = im.copy(); d = ImageDraw.Draw(dm)
    y = B + 70; ink = (236, 240, 242)
    for x in (L, R):
        for yy in range(B + 12, y + 14, 10): d.line([(x, yy), (x, min(yy + 5, y + 14))], fill=ink, width=2)
    d.line([(L, y), (R, y)], fill=ink, width=2)
    for x, s_ in ((L, 1), (R, -1)): d.polygon([(x, y), (x + 16 * s_, y - 6), (x + 16 * s_, y + 6)], fill=ink)
    fd = ImageFont.truetype(os.path.join(TEX, 'manrope-800-latin.ttf'), 34); fc = ImageFont.truetype(os.path.join(TEX, 'manrope-800-cyr.ttf'), 34)
    t1, t2 = '450 ', 'мм'; w1 = d.textlength(t1, font=fd); w2 = d.textlength(t2, font=fc); tx = (L + R - w1 - w2) / 2
    d.rounded_rectangle([tx - 16, y - 26, tx + w1 + w2 + 16, y + 26], 6, fill=(28, 34, 38))
    d.text((tx, y - 22), t1, font=fd, fill=ink); d.text((tx + w1, y - 22), t2, font=fc, fill=ink)
    save(dm, out + '-dims')
def save(im, out):
    im.save(out + '.webp', 'WEBP', quality=86, method=6)
    im.resize((640, 853), Image.LANCZOS).save(out + '-sm.webp', 'WEBP', quality=82, method=6)
if __name__ == '__main__':
    src, dst = sys.argv[1], sys.argv[2]
    for f in sorted(os.listdir(src)):
        if f.endswith('.jpg'):
            compose(os.path.join(src, f), os.path.join(dst, 'medal-hanger-ral7026-' + f[:-4]))
    print('ok')
