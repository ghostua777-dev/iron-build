# Медальниці: силует із фото власника → контури в міліметрах для 3D-рендеру (medal_render.py).
# Фото: чорний виріб на білому тлі, вид спереду. Ширина виробу — 450 мм (підтвердив власник).
# v2 (точніші краї):
#   • контур субпіксельний (marching squares по злегка розмитому фото), а не по пікселях порогу;
#   • гострі кути (вершини гір, літери) відновлюються перетином дотичних — без «обкатаних» вершин;
#   • рівні ділянки — точні прямі; майже горизонтальні/вертикальні — строго H/V;
#   • круглі отвори (під шурупи, крапки «Ї») — точні кола;
#   • легкий нахил фото вирівнюється за довгими горизонталями;
#   • для сцени з медалями: верхні краї планок, на які вішають стрічки, і отвори під шурупи.
#   python3 medal_trace.py medal_src medal_shapes.json [малюнок ...]
import sys, os, json, math
import numpy as np, cv2
from skimage import measure
from scipy.ndimage import gaussian_filter, gaussian_filter1d

WIDTH_MM = 450.0
BLUR = 0.7            # px: розмиття перед marching squares (шум JPEG)
LEVEL = 115.0         # виріб ≈30, тло ≈254; м'які тіні під гачками світліші за рівень
DS = 0.25             # px: крок передискретизації контуру
SMOOTH = 0.6          # px: згладжування кривих між кутами


def area(P):
    x, y = P[:, 0], P[:, 1]
    return 0.5 * (np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def resample(P, ds=DS):
    Q = np.vstack([P, P[:1]])
    seg = np.hypot(*np.diff(Q, axis=0).T)
    s = np.concatenate([[0], np.cumsum(seg)])
    n = max(16, int(round(s[-1] / ds)))
    t = np.linspace(0, s[-1], n, endpoint=False)
    return np.column_stack([np.interp(t, s, Q[:, 0]), np.interp(t, s, Q[:, 1])])


def turning(R, k):
    a = R - np.roll(R, k, axis=0); b = np.roll(R, -k, axis=0) - R
    return np.arctan2(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], (a * b).sum(1))


def fit_line(pts):
    c = pts.mean(0); _, _, vt = np.linalg.svd(pts - c)
    return c, vt[0]


def intersect(a1, b1, a2, b2):
    d1, d2 = b1 - a1, b2 - a2
    A = np.array([d1, -d2]).T
    if abs(np.linalg.det(A)) < 1e-9: return None
    t = np.linalg.solve(A, a2 - a1)
    return a1 + t[0] * d1


def corners_of(R):
    """Індекси справжніх кутів: поворот зосереджений у точці (у дуги — розподілений)."""
    n = len(R); k1, k2 = 6, 12                       # 1,5 і 3 px
    if n < 6 * k2: return []
    t1, t2 = np.abs(turning(R, k1)), np.abs(turning(R, k2))
    cand = np.where((t1 > math.radians(24)) & (t1 > 0.72 * t2))[0]
    out = []
    for i in cand[np.argsort(-t1[cand])]:
        if all(min(abs(i - j), n - abs(i - j)) > k1 * 2 for j in out): out.append(i)
    return sorted(out)


def sharpen(R, cs):
    """Заміна заокругленої розмиттям вершини на перетин дотичних."""
    n = len(R); cut, far = 8, 22                      # 2 px вирізаємо, дотичні — по 2…5,5 px
    keep = np.ones(n, bool); pts = R.copy()
    for idx, c in enumerate(cs):
        prev_c = cs[idx - 1] if len(cs) > 1 else c - n // 2
        next_c = cs[(idx + 1) % len(cs)] if len(cs) > 1 else c + n // 2
        f1 = min(far, ((c - prev_c) % n or n) // 2); f2 = min(far, ((next_c - c) % n or n) // 2)
        if f1 <= cut + 3 or f2 <= cut + 3: continue
        c1, d1 = fit_line(R[[(c - j) % n for j in range(cut, f1)]])
        c2, d2 = fit_line(R[[(c + j) % n for j in range(cut, f2)]])
        if abs(d1[0] * d2[1] - d1[1] * d2[0]) < 0.2: continue          # майже паралельні: не кут
        X = intersect(c1, c1 + d1, c2, c2 + d2)
        if X is None or np.hypot(*(X - R[c])) > 2.5: continue
        for j in range(-cut + 1, cut):
            if j: keep[(c + j) % n] = False
        pts[c] = X
    idx_map = np.cumsum(keep) - 1
    return pts[keep], [int(idx_map[c]) for c in cs]


def dp_indices(S, eps):
    """Douglas–Peucker для відкритої ламаної: індекси вершин."""
    keep = np.zeros(len(S), bool); keep[0] = keep[-1] = True
    stack = [(0, len(S) - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2: continue
        p, d = S[a], S[b] - S[a]; L = np.hypot(*d); seg = S[a + 1:b]
        dist = np.hypot(*(seg - p).T) if L < 1e-9 else np.abs(d[0] * (seg[:, 1] - p[1]) - d[1] * (seg[:, 0] - p[0])) / L
        m = int(np.argmax(dist))
        if dist[m] > eps:
            keep[a + 1 + m] = True; stack += [(a, a + 1 + m), (a + 1 + m, b)]
    return np.where(keep)[0]


def line_ok(pts):
    """Справді пряма: без систематичного прогину (дуги великого радіуса не «спрямляються»)."""
    c, u = fit_line(pts); v = np.array([-u[1], u[0]])
    s = (pts - c) @ u; r = (pts - c) @ v; L = s.max() - s.min()
    A = np.vstack([s ** 2, s, np.ones_like(s)]).T
    coef = np.linalg.lstsq(A, r, rcond=None)[0]
    return abs(coef[0]) * (L / 2) ** 2 < 0.12 and np.abs(r - A @ coef).max() < 0.35 and np.abs(r).max() < 0.45


def straight_runs(S, min_len=20.0):                  # px: від ≈7,7 мм
    idx = dp_indices(S, 0.25)
    runs = [[a, b] for a, b in zip(idx[:-1], idx[1:]) if np.hypot(*(S[b] - S[a])) >= min_len]
    merged = []
    for r in runs:
        if merged and merged[-1][1] == r[0] and line_ok(S[merged[-1][0]:r[1] + 1]):
            merged[-1][1] = r[1]; continue
        merged.append(r)
    return [(a, b) for a, b in merged if line_ok(S[a:b + 1])]


def pieces_of(P):
    """Контур → цикл шматків: ('line', [a, b]) або ('curve', точки); сусідні мають спільні кінці."""
    R = resample(P)
    cs = corners_of(R)
    if cs: R, cs = sharpen(R, cs)
    n = len(R)
    if cs:
        segs = [R[[(c + j) % n for j in range(((e - c) % n or n) + 1)]] for c, e in zip(cs, cs[1:] + cs[:1])]
    else:                                             # без кутів: старт у точці найбільшої кривини
        st = int(np.argmax(np.abs(turning(R, 6))))
        segs = [R[[(st + j) % n for j in range(n + 1)]]]
    pieces = []
    for S in segs:
        pos = 0
        for a, b in straight_runs(S):
            if a > pos: pieces.append(['curve', S[pos:a + 1]])
            c, u = fit_line(S[a:b + 1])
            pieces.append(['line', np.array([c + ((S[a] - c) @ u) * u, c + ((S[b] - c) @ u) * u])])
            pos = b
        if pos < len(S) - 1: pieces.append(['curve', S[pos:]])
    return pieces, (not cs)


def finish(pieces, loop, rotate):
    """Поворот, строгі H/V, кути між прямими — перетином, криві — згладжені й пристиковані."""
    if loop and len(pieces) == 1:                     # гладкий замкнений контур без прямих
        S = rotate(pieces[0][1][:-1])
        return douglas(gaussian_filter1d(S, SMOOTH / DS, axis=0, mode='wrap'), 0.05)
    pcs = [[k, rotate(p)] for k, p in pieces]
    for p in pcs:
        if p[0] != 'line': continue
        a, b = p[1]; d = b - a; L = np.hypot(*d); c = (a + b) / 2
        if L < 12: continue
        if abs(d[1]) / L < math.sin(math.radians(1.5)): p[1] = np.array([c - [d[0] / 2, 0], c + [d[0] / 2, 0]])
        elif abs(d[0]) / L < math.sin(math.radians(1.5)): p[1] = np.array([c - [0, d[1] / 2], c + [0, d[1] / 2]])
    m = len(pcs); start = [None] * m
    for j in range(m):
        pv, cu = pcs[j - 1], pcs[j]
        if pv[0] == 'line' and cu[0] == 'line':
            d1, d2 = pv[1][1] - pv[1][0], cu[1][1] - cu[1][0]
            ang = abs(math.atan2(d1[0] * d2[1] - d1[1] * d2[0], d1 @ d2))
            X = intersect(pv[1][0], pv[1][1], cu[1][0], cu[1][1]) if ang > math.radians(8) else None
            if X is None or np.hypot(*(X - cu[1][0])) > 3: X = (pv[1][1] + cu[1][0]) / 2
        elif pv[0] == 'line': X = pv[1][1]
        else: X = cu[1][0]
        start[j] = np.array(X, float)
    out = []
    for j, (k, P) in enumerate(pcs):
        a, b = start[j], start[(j + 1) % m]
        if k == 'line': out.append(np.array([a, b])); continue
        t = np.linspace(0, 1, len(P))[:, None]
        S = P + (1 - t) * (a - P[0]) + t * (b - P[-1])
        if len(S) >= 5:
            S = gaussian_filter1d(S, SMOOTH / DS, axis=0, mode='nearest'); S[0], S[-1] = a, b
        out.append(S)
    return douglas(np.vstack([o[:-1] for o in out]), 0.05)


def as_circle(P):
    """Круглий отвір (під шуруп, крапки «Ї») → (центр, радіус), інакше None."""
    A = abs(area(P)); per = np.hypot(*np.diff(np.vstack([P, P[:1]]), axis=0).T).sum()
    hull = cv2.convexHull(P.astype(np.float32)); solid = A / max(cv2.contourArea(hull), 1e-6)
    if 4 * math.pi * A / per ** 2 > 0.85 and solid > 0.97 and 2 * math.sqrt(A / math.pi) < 30:
        return P.mean(0), math.sqrt(A / math.pi)
    return None


def douglas(P, eps):
    return cv2.approxPolyDP(P.astype(np.float32).reshape(-1, 1, 2), eps, True)[:, 0, :].astype(np.float64)


def trace(path):
    g = cv2.imread(path, cv2.IMREAD_GRAYSCALE).astype(np.float64)
    raw = [np.column_stack([c[:, 1], c[:, 0]])[:-1] for c in measure.find_contours(gaussian_filter(g, BLUR), LEVEL) if len(c) > 12]
    raw = [p for p in raw if abs(area(p)) > 6.0]            # пил і крихти (< ≈1 мм²)
    outer_i = int(np.argmax([abs(area(p)) for p in raw]))
    items = []
    for i, P in enumerate(raw):
        circ = as_circle(P) if i != outer_i else None
        items.append(('circle', *circ) if circ else ('poly', *pieces_of(P)))
    # нахил фото: за довгими майже горизонтальними прямими
    angs, wts = [], []
    for it in items:
        if it[0] != 'poly': continue
        for k, p in it[1]:
            if k != 'line': continue
            d = p[1] - p[0]; L = np.hypot(*d)
            if d[0] < 0: d = -d
            if L >= 40 and abs(math.atan2(d[1], d[0])) < math.radians(3): angs.append(math.atan2(d[1], d[0])); wts.append(L)
    rot = float(np.average(angs, weights=wts)) if angs else 0.0
    cR, sR = math.cos(-rot), math.sin(-rot); C0 = np.array(g.shape[::-1]) / 2
    def rotate(P):
        Q = np.asarray(P, float) - C0
        return np.column_stack([Q[:, 0] * cR - Q[:, 1] * sR, Q[:, 0] * sR + Q[:, 1] * cR]) + C0
    polys_px, circles_px = [], []
    for it in items:
        if it[0] == 'circle':
            c, r = rotate([it[1]])[0], it[2]; a = np.linspace(0, 2 * math.pi, 72, endpoint=False)
            polys_px.append(np.column_stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a)])); circles_px.append((c, r))
        else:
            polys_px.append(finish(it[1], it[2], rotate))
    # масштаб і центр: ширина 450 мм
    allx = np.concatenate([p[:, 0] for p in polys_px]); ally = np.concatenate([p[:, 1] for p in polys_px])
    x0, x1, y0, y1 = allx.min(), allx.max(), ally.min(), ally.max()
    s = WIDTH_MM / (x1 - x0); cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    polys = [[[round((x - cx) * s, 3), round((cy - y) * s, 3)] for x, y in p] for p in polys_px if len(p) >= 3]
    res = annotate(polys, [((c[0] - cx) * s, (cy - c[1]) * s, r * s) for c, r in circles_px])
    res['rot_deg'] = round(math.degrees(rot), 3)
    return res


def annotate(polys, circles):
    """Контури в мм (центр габариту в 0, Y угору) → запис для medal_render.py: габарит, фокус крупного плану,
    верхні краї планок для стрічок (bars) і отвори під шурупи (screws). circles — [(x, y, r)] у тих самих мм."""
    allx = [x for p in polys for x, _ in p]; ally = [y for p in polys for _, y in p]
    width, h_mm = max(allx) - min(allx), max(ally) - min(ally)
    screws = [{'x': round(x, 2), 'y': round(y, 2), 'r': round(r, 2)} for x, y, r in circles if abs(x) > 170 and r < 5]
    # маска (парно-непарне заповнення): фокус крупного плану й перевірка планок
    k = 4.0
    Wm, Hm = int(width * k) + 9, int(h_mm * k) + 9
    mask = np.zeros((Hm, Wm), np.uint8)
    for p in polys:
        q = np.array([[(x + width / 2) * k + 4, (h_mm / 2 - y) * k + 4] for x, y in p], np.float32)
        tmp = np.zeros_like(mask); cv2.fillPoly(tmp, [np.round(q * 16).astype(np.int32)], 1, cv2.LINE_8, 4); mask ^= tmp
    def inside(x, y):
        c, r = int(round((x + width / 2) * k + 4)), int(round((h_mm / 2 - y) * k + 4))
        return 0 <= r < Hm and 0 <= c < Wm and mask[r, c] > 0
    ty, tx = np.where(mask[: Hm // 2] > 0)
    focus = [round(tx.mean() / k - width / 2, 1), round(h_mm / 2 - ty.mean() / k, 1)]
    # місця підвісу стрічок: верхні краї горизонтальних планок нижче отворів під шурупи
    y_lim = (min(c['y'] for c in screws) - 4) if screws else 0.0
    bars = []
    for p in polys:
        for i in range(len(p)):
            (xa, ya), (xb, yb) = p[i], p[(i + 1) % len(p)]
            if abs(ya - yb) > 0.05 or abs(xb - xa) < 30 or ya > y_lim: continue
            xm = (xa + xb) / 2
            if inside(xm, ya - 1.5) and not inside(xm, ya + 1.5):
                bars.append({'x0': round(min(xa, xb), 1), 'x1': round(max(xa, xb), 1), 'y': round(ya, 2)})
    bars.sort(key=lambda d: (-d['y'], d['x0']))
    return {'width': round(width, 3), 'height': round(h_mm, 1), 'polys': polys, 'focus': focus,
            'bars': bars, 'screws': screws, 'points': sum(len(p) for p in polys)}

if __name__ == '__main__':
    src, out = sys.argv[1], sys.argv[2]; only = set(sys.argv[3:])
    res = json.load(open(out)) if only and os.path.exists(out) else {}
    for f in sorted(os.listdir(src)):
        if f.endswith('.jpg') and (not only or f[:-4] in only):
            r = trace(os.path.join(src, f)); res[f[:-4]] = r
            print(f[:-4].ljust(20), 'h', r['height'], 'мм · контурів', len(r['polys']), '· точок', r['points'],
                  '· планок', len(r['bars']), '· отворів', len(r['screws']), '· нахил', r['rot_deg'], '°', flush=True)
    json.dump(res, open(out, 'w'))
