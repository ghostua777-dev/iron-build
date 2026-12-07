"""RGBA-рендери 007Ш5 -> кадри магазину 3:4 (1200×1600) на білому + аркуш кольорів.  python compose.py <renders> <out>"""
import sys, os, json
sys.path.insert(0, os.environ.get('IRONVIZ', '/root/.claude/skills/synced/72d43616-01ee-4476-a6ca-ee7aa2db81cf_af9f2f6c-66ba-4862-ab63-8900bfdf3591/vizualizator-iron-build/scripts'))
from ironviz import post as P
from PIL import Image
SRC, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
W, H = 1200, 1600
FILL = {'hero': 0.88, 'white': 0.88, 'black': 0.88, 'front': 0.88, 'back': 0.88, 'open': 0.90, 'inuse': 0.90, 'dims': 0.86,
        'top': 1.0}
NAME = {'hero': 'ral7026-hero', 'open': 'ral7026-open', 'inuse': 'ral7026-inuse', 'dims': 'ral7026-dims', 'front': 'ral7026-front',
        'back': 'ral7026-back', 'top': 'ral7026-top', 'slots': 'ral7026-slots', 'white': 'white-hero', 'black': 'black-hero'}
done = {}
for k, n in NAME.items():
    src = f'{SRC}/{k}.png'
    if not os.path.exists(src):
        continue
    meta = json.load(open(src + '.json', encoding='utf-8')) if os.path.exists(src + '.json') else {}
    dd = meta.get('dims') if k == 'dims' else None
    img, T = P.fit(src, (W, H), fill=FILL[k], bg='#FFFFFF', dims=dd)
    if dd:
        P.draw_dims(img, dd, T)
    if k == 'inuse':   # підпис у два рядки, як на кадрі «з обладнанням» у 007Ш
        from PIL import ImageDraw
        d = ImageDraw.Draw(img, 'RGBA'); f = P.font(38)
        ls = ['Інвертор і АКБ показані умовно —', 'у комплект не входять']
        bbs = [d.textbbox((0, 0), t, font=f) for t in ls]; tw = max(b[2] - b[0] for b in bbs); lh = 52
        x0 = (W - tw) / 2; y0 = 34
        d.rounded_rectangle([x0 - 26, y0 - 18, x0 + tw + 26, y0 + lh * 2 + 8], radius=16, fill=(255, 255, 255, 240))
        for i, (t, b) in enumerate(zip(ls, bbs)):
            d.text(((W - (b[2] - b[0])) / 2 - b[0], y0 + i * lh - b[1] + 4), t, font=f, fill='#202124')
    p = f'{OUT}/cabinet-007sh5-{n}.png'
    img.save(p); done[k] = p
    print(n, img.size)
# кольори: три головні кадри поруч
if all(k in done for k in ('white', 'hero', 'black')):
    cells = [Image.open(done[k]).convert('RGB').resize((360, 480), Image.LANCZOS) for k in ('white', 'hero', 'black')]
    from PIL import ImageDraw
    sheet = Image.new('RGB', (W, H), '#F2F2F2'); d = ImageDraw.Draw(sheet)
    fb = P.font(52); fs = P.font(34); fl = P.font(30)
    t = 'Колір — за замовленням'; tb = d.textbbox((0, 0), t, font=fb); d.text(((W - tb[2]) / 2, 330), t, font=fb, fill='#1E1E1E')
    for i, (c, (code, nm)) in enumerate(zip(cells, (('RAL 9003', 'білий'), ('RAL 7026', 'гранітно-сірий'), ('RAL 9005', 'чорний')))):
        x = 30 + i * 390; y = 470
        bg = Image.new('RGB', c.size, '#F2F2F2'); m = Image.eval(c.convert('L'), lambda v: 0 if v > 246 else 255)
        bg.paste(c, (0, 0), m); sheet.paste(bg, (x, y))
        for txt, f, col, dy in ((code, fs, '#1E1E1E', 500), (nm, fl, '#5A5A5A', 548)):
            tb = d.textbbox((0, 0), txt, font=f); d.text((x + (360 - tb[2]) / 2, y + dy), txt, font=f, fill=col)
    p = f'{OUT}/cabinet-007sh5-ral7026-colors.png'; sheet.save(p); done['colors'] = p; print('colors')
order = ['hero', 'open', 'inuse', 'dims', 'front', 'back', 'top', 'slots', 'colors', 'white', 'black']
P.contact_sheet([done[k] for k in order if k in done], f'{OUT}/contact.png', cols=4, cell=360, labels=[k for k in order if k in done])
