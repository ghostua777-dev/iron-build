# Рендери кожуха КЖ5 «Жалюзі» (папка «Дизайн Жалюзі КЖ» на Диску) → кадри магазину 1200 × 1600 (3:4) WebP + -sm 640 × 853.
#   python3 render/kzh_convert.py <студія PNG з прозорим фоном> <на стіні JPG> _build/managed/shop/img
# hero — студія на білому, кожух ≈90 % ширини, трохи нижче центру; wall — кадр біля стіни, обрізаний до 3:4;
# sizes — таблиця трьох типорозмірів (малює цей скрипт).
import sys, os
from PIL import Image, ImageDraw, ImageFont
STUDIO, WALL, DST = sys.argv[1], sys.argv[2], sys.argv[3]
W, H = 1200, 1600
F = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'; FB = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def save(im, view):
    n = f'gen-cover-kzh-grey-{view}'
    im.save(os.path.join(DST, n + '.webp'), quality=86)
    im.resize((640, 853), Image.LANCZOS).save(os.path.join(DST, n + '-sm.webp'), quality=82)
# студія: JPG на білому тлі; межі виробу — пікселі, темніші за 245
im = Image.open(STUDIO).convert('RGB')
g = im.convert('L').point(lambda v: 255 if v < 245 else 0); bb = g.getbbox(); m = 30
im = im.crop((max(bb[0] - m, 0), max(bb[1] - m, 0), min(bb[2] + m, im.width), min(bb[3] + m, im.height)))
s = W * 0.92 / im.width; im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
hero = Image.new('RGB', (W, H), (255, 255, 255)); hero.paste(im, ((W - im.width) // 2, round(H * 0.55 - im.height / 2))); save(hero, 'hero')
# біля стіни: кадр 5:4 на всю ширину, згори — колір стіни, знизу — колір підлоги
w = Image.open(WALL).convert('RGB'); s = W / w.width; w = w.resize((W, round(w.height * s)), Image.LANCZOS)
top = w.getpixel((W // 2, 5)); bot = w.getpixel((W // 2, w.height - 5)); y0 = (H - w.height) // 2
c = Image.new('RGB', (W, H), top); ImageDraw.Draw(c).rectangle((0, y0 + w.height // 2, W, H), fill=bot); c.paste(w, (0, y0)); save(c, 'wall')
# таблиця розмірів
c = Image.new('RGB', (W, H), (238, 240, 241)); d = ImageDraw.Draw(c)
small = hero.resize((720, 960), Image.LANCZOS).crop((0, 170, 720, 790)); c.paste(small, (240, 90))
d.text((W // 2, 800), 'Три типорозміри', font=ImageFont.truetype(FB, 58), fill=(30, 35, 38), anchor='ms')
rows = [('КЖ3', 'генератор до 3 кВт', '904 × 734 × 910 мм'), ('КЖ5', 'генератор до 5 кВт', '1004 × 834 × 1010 мм'), ('КЖ10', 'генератор до 10 кВт', '1204 × 934 × 1210 мм')]
y = 900
for a, b, e in rows:
    d.line([(110, y - 60), (W - 110, y - 60)], fill=(200, 204, 206), width=3)
    d.text((110, y), a, font=ImageFont.truetype(FB, 54), fill=(30, 35, 38))
    d.text((370, y + 2), b, font=ImageFont.truetype(F, 36), fill=(90, 96, 100))
    d.text((370, y + 52), e, font=ImageFont.truetype(FB, 40), fill=(30, 35, 38))
    y += 190
d.text((W // 2, H - 70), 'Ш × Г × В · на фото — КЖ5', font=ImageFont.truetype(F, 32), fill=(110, 116, 120), anchor='ms')
save(c, 'sizes')
print('ok')
