# Рендери побутівки ПБ5 (КД «ПБ5 СБ_а», навик 3D-візуалізатора, Blender Cycles) → кадри магазину 1200 × 1600 (3:4) WebP + -sm 640 × 853.
#   python3 render/pb5_convert.py <папка з PNG> _build/managed/shop/img
# Студійні кадри — PNG з прозорим фоном (f01_3q, f02_front, f03_back): побутівка широка, тож ставимо її на білий
# кадр 3:4 по ширині (≈92 %), трохи нижче центру. Кадр dims — фронт із розмірами 5000 і 2500 мм (малює цей скрипт).
# Вуличний кадр f04_outdoor_final.png уже 1200 × 1600.
import sys, os
from PIL import Image, ImageDraw, ImageFont
SRC, DST = sys.argv[1], sys.argv[2]
os.makedirs(DST, exist_ok=True)
W, H = 1200, 1600
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'


def studio(path, fill=0.92):
    im = Image.open(path).convert('RGBA')
    ob = im.getchannel('A').point(lambda a: 255 if a > 200 else 0).getbbox()   # сама побутівка, без тіні
    im = im.crop(im.getbbox())                                                  # з тінню
    fb = im.getbbox()
    full = Image.open(path).convert('RGBA').getbbox()
    ox, oy = ob[0] - full[0], ob[1] - full[1]
    s = W * fill / (ob[2] - ob[0])
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    w, h = round((ob[2] - ob[0]) * s), round((ob[3] - ob[1]) * s)
    x, y = (W - w) // 2, round(H * 0.55 - h / 2)
    out = Image.new('RGBA', (W, H), (255, 255, 255, 255))
    tmp = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    px, py = x - round(ox * s), y - round(oy * s)
    tmp.paste(im, (px, py))
    out.alpha_composite(tmp)
    return out.convert('RGB'), (x, y, w, h)


def dims(path):
    out, (x, y, w, h) = studio(path, 0.82)
    d = ImageDraw.Draw(out)
    f = ImageFont.truetype(FONT, 34)
    c = (40, 44, 48)
    yb = y + h + 60                      # горизонтальний розмір під побутівкою
    d.line([(x, yb), (x + w, yb)], fill=c, width=3)
    for xx in (x, x + w):
        d.line([(xx, y + h + 10), (xx, yb + 15)], fill=c, width=2)
    t = '5000 мм'
    d.text((x + w / 2, yb - 12), t, font=f, fill=c, anchor='ms')
    xr = x + w + 40                      # вертикальний розмір праворуч
    d.line([(xr, y), (xr, y + h)], fill=c, width=3)
    for yy in (y, y + h):
        d.line([(x + w + 10, yy), (xr + 15, yy)], fill=c, width=2)
    lab = Image.new('RGBA', (220, 50), (0, 0, 0, 0))
    ImageDraw.Draw(lab).text((110, 40), '2500 мм', font=f, fill=c, anchor='ms')
    lab = lab.rotate(90, expand=True)
    out.paste(lab, (xr - 52, round(y + h / 2 - 110)), lab)
    return out


JOBS = [('hero', 'f01_3q.png', studio), ('front', 'f02_front.png', studio),
        ('back', 'f03_back.png', studio), ('dims', 'f02_front.png', dims)]
for view, src, fn in JOBS:
    r = fn(os.path.join(SRC, src))
    out = r[0] if isinstance(r, tuple) else r
    name = f'cabin-pb5-ral9002-{view}'
    out.save(f'{DST}/{name}.webp', 'WEBP', quality=84, method=6)
    out.resize((640, 853), Image.LANCZOS).save(f'{DST}/{name}-sm.webp', 'WEBP', quality=80, method=6)
    print(name)
src = os.path.join(SRC, 'f04_outdoor_final.png')
if os.path.exists(src):
    out = Image.open(src).convert('RGB')
    assert out.size == (W, H), out.size
    out.save(f'{DST}/cabin-pb5-ral9002-site.webp', 'WEBP', quality=84, method=6)
    out.resize((640, 853), Image.LANCZOS).save(f'{DST}/cabin-pb5-ral9002-site-sm.webp', 'WEBP', quality=80, method=6)
    print('cabin-pb5-ral9002-site')
