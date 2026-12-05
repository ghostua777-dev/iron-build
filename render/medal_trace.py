# Медальниці: силует із фото власника → контури в міліметрах для 3D-рендеру (medal_render.py).
# Фото: чорний виріб на білому тлі, вид спереду. Ширина виробу — 450 мм (підтвердив власник).
#   python3 medal_trace.py medal_src medal_shapes.json
import sys, os, json
import cv2, numpy as np

WIDTH_MM = 450.0
UP = 4                                   # збільшення перед порогом: гладкі контури замість «сходинок» JPEG

def trace(path):
    g = cv2.imread(path, cv2.IMREAD_GRAYSCALE).astype(np.float32)
    big = cv2.resize(g, None, fx=UP, fy=UP, interpolation=cv2.INTER_CUBIC)
    big = cv2.GaussianBlur(big, (0, 0), 1.6 * UP / 4 * 2)
    mask = (big < 110).astype(np.uint8)  # виріб темний; м'які тіні від гачків світліші й не потрапляють
    # прибрати пил і дрібні острівці (менші за ~1 мм²)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    keep = np.zeros(n, bool); keep[1:] = stats[1:, cv2.CC_STAT_AREA] > (2.6 * UP) ** 2 * 20
    if n > 1: keep[1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])] = True
    mask = keep[lab].astype(np.uint8)
    # дірки, менші за ~1 мм², — шум, заливаємо
    inv = 1 - mask
    n2, lab2, st2, _ = cv2.connectedComponentsWithStats(inv, 4)
    for i in range(1, n2):
        if st2[i, cv2.CC_STAT_AREA] < (2.6 * UP) ** 2 * 1.0: mask[lab2 == i] = 1
    ys, xs = np.where(mask > 0)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    s = WIDTH_MM / (x1 - x0)                                  # мм на піксель (збільшеного)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    cnts, hier = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_NONE)
    polys = []
    for c in cnts:
        if cv2.contourArea(c) < (2.6 * UP) ** 2 * 0.6: continue
        a = cv2.approxPolyDP(c, 0.9, True)[:, 0, :].astype(np.float64)
        pts = [[round((x - cx) * s, 3), round((cy - y) * s, 3)] for x, y in a]   # мм, вісь Y угору, центр габариту — (0, 0)
        if len(pts) >= 3: polys.append(pts)
    h_mm = (y1 - y0) * s
    # точка для крупного плану: центр малюнка у верхній половині
    top = mask[y0:y0 + (y1 - y0) // 2, x0:x1]
    ty, tx = np.where(top > 0)
    focus = [round((x0 + tx.mean() - cx) * s, 1), round((cy - (y0 + ty.mean())) * s, 1)]
    return {'width': WIDTH_MM, 'height': round(h_mm, 1), 'polys': polys, 'focus': focus, 'points': sum(len(p) for p in polys)}

if __name__ == '__main__':
    src, out = sys.argv[1], sys.argv[2]
    res = {}
    for f in sorted(os.listdir(src)):
        if f.endswith('.jpg'):
            r = trace(os.path.join(src, f)); res[f[:-4]] = r
            print(f[:-4].ljust(20), 'h', r['height'], 'mm · контурів', len(r['polys']), '· точок', r['points'], '· фокус', r['focus'])
    json.dump(res, open(out, 'w'))
