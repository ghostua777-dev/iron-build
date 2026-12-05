# Пост-обробка рендерів (легка віньєтка + зерно) і експорт у WebP для магазину.
import sys, os, glob
import numpy as np
from PIL import Image
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out')
dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '_build', 'managed', 'shop', 'img')   # 2-й аргумент — папка для превью
H, W = 1600, 1200
yy, xx = np.mgrid[0:H, 0:W]
r2 = ((xx - W / 2) / (W / 2)) ** 2 * 0.8 + ((yy - H / 2) / (H / 2)) ** 2 * 0.8
vig = (1 - 0.085 * np.clip(r2, 0, 1.6))[..., None]
rng = np.random.default_rng(7)
n = 0
for f in sorted(glob.glob(src + '/*.png')):   # усі готові рендери з папки
    name = os.path.basename(f)[:-4]
    im = np.asarray(Image.open(f).convert('RGB')).astype(np.float32) * vig
    im = np.clip(im + rng.normal(0, 1.5, (H, W, 1)).astype(np.float32), 0, 255).astype(np.uint8)
    out = Image.fromarray(im)
    out.save(f'{dst}/{name}.webp', 'WEBP', quality=84, method=6)
    out.resize((640, 853), Image.LANCZOS).save(f'{dst}/{name}-sm.webp', 'WEBP', quality=80, method=6)
    n += 1
print('exported', n)
