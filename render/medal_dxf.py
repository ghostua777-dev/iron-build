# Медальниця з DXF власника (файл різу) → контури 1:1 у medal_shapes.json, у тому ж форматі, що й medal_trace.py.
# Фото тоді збігаються з тим, що ріже лазер: розміри, шрифт, кожен виступ.
#   python3 medal_dxf.py <файл.dxf> <малюнок> medal_shapes.json
# Читає ASCII DXF (мм): LWPOLYLINE (з дугами-bulge), POLYLINE, LINE, ARC, CIRCLE, SPLINE; відкриті шматки
# з'єднуються в замкнені контури за кінцями. Файли різу власника в репозиторій не кладемо.
import sys, os, json, math
from medal_trace import annotate

SEG = 0.12                                         # мм: крок апроксимації дуг і сплайнів
TOL = 0.02                                         # мм: допуск зшивання кінців


def read_pairs(path):
    L = open(path, encoding='utf-8', errors='replace').read().splitlines()
    return [(L[i].strip(), L[i + 1].strip()) for i in range(0, len(L) - 1, 2)]


def entities(path):
    P = read_pairs(path); out = []; sec = None; cur = None
    for i, (c, v) in enumerate(P):
        if c == '0' and v == 'SECTION':
            sec = P[i + 1][1] if i + 1 < len(P) else None; continue
        if sec != 'ENTITIES': continue
        if c == '0':
            if cur: out.append(cur)
            cur = None if v == 'ENDSEC' else {'type': v, 'g': []}
            if v == 'ENDSEC': sec = None
        elif cur is not None: cur['g'].append((c, v))
    if cur: out.append(cur)
    return out


def arc_pts(cx, cy, r, a0, a1):                    # кути в радіанах, проти годинникової
    while a1 <= a0: a1 += 2 * math.pi
    n = max(2, int((a1 - a0) * r / SEG))
    return [(cx + r * math.cos(a0 + (a1 - a0) * k / n), cy + r * math.sin(a0 + (a1 - a0) * k / n)) for k in range(n + 1)]


def bulge_pts(p, q, b):
    """Відрізок LWPOLYLINE з bulge = tan(θ/4): додатний — дуга проти годинникової."""
    if abs(b) < 1e-12: return [p, q]
    dx, dy = q[0] - p[0], q[1] - p[1]
    if math.hypot(dx, dy) < 1e-12: return [p]
    th = 4 * math.atan(b); f = (1 - b * b) / (4 * b)          # центр — на серединному перпендикулярі
    cx, cy = (p[0] + q[0]) / 2 - dy * f, (p[1] + q[1]) / 2 + dx * f
    r = math.hypot(p[0] - cx, p[1] - cy); a0 = math.atan2(p[1] - cy, p[0] - cx)
    n = max(2, int(abs(th) * r / SEG))
    return [(cx + r * math.cos(a0 + th * k / n), cy + r * math.sin(a0 + th * k / n)) for k in range(n + 1)]


def bspline(deg, knots, ctrl, weights):
    n = len(ctrl)
    if not knots: knots = [0] * (deg + 1) + list(range(1, n - deg)) + [n - deg] * (deg + 1)
    w = weights or [1.0] * n
    t0, t1 = knots[deg], knots[n]
    L = sum(math.hypot(ctrl[i + 1][0] - ctrl[i][0], ctrl[i + 1][1] - ctrl[i][1]) for i in range(n - 1))
    m = max(16, int(L / SEG))
    pts = []
    for j in range(m + 1):
        t = t0 + (t1 - t0) * j / m
        k = deg
        while k < n - 1 and t >= knots[k + 1]: k += 1
        d = [[ctrl[k - deg + i][0] * w[k - deg + i], ctrl[k - deg + i][1] * w[k - deg + i], w[k - deg + i]] for i in range(deg + 1)]
        for r in range(1, deg + 1):
            for i in range(deg, r - 1, -1):
                a_den = knots[i + k - deg + 1 + deg - r] - knots[i + k - deg]
                a = 0.0 if a_den == 0 else (t - knots[i + k - deg]) / a_den
                d[i] = [(1 - a) * d[i - 1][c] + a * d[i][c] for c in range(3)]
        pts.append((d[deg][0] / d[deg][2], d[deg][1] / d[deg][2]))
    return pts


def pieces(path):
    """→ (замкнені контури, кола, відкриті шматки, непідтримані типи)"""
    closed, circles, open_, skipped = [], [], [], {}
    ents = entities(path); i = 0
    while i < len(ents):
        e = ents[i]; g = e['g']; t = e['type']
        if t == 'LWPOLYLINE':
            fl = int(next((v for c, v in g if c == '70'), '0')); vs = []
            for c, v in g:
                if c == '10': vs.append([float(v), 0.0, 0.0])
                elif c == '20': vs[-1][1] = float(v)
                elif c == '42': vs[-1][2] = float(v)
            pts = []
            for k in range(len(vs) if fl & 1 else len(vs) - 1):
                p, q = vs[k], vs[(k + 1) % len(vs)]
                pts += bulge_pts((p[0], p[1]), (q[0], q[1]), p[2])[:-1]
            if fl & 1: closed.append(pts)
            else: open_.append(pts + [(vs[-1][0], vs[-1][1])])
        elif t == 'POLYLINE':
            fl = int(next((v for c, v in g if c == '70'), '0')); vs = []; i += 1
            while i < len(ents) and ents[i]['type'] == 'VERTEX':
                d = dict(ents[i]['g']); vs.append((float(d.get('10', 0)), float(d.get('20', 0)), float(d.get('42', 0)))); i += 1
            pts = []
            for k in range(len(vs) if fl & 1 else len(vs) - 1):
                p, q = vs[k], vs[(k + 1) % len(vs)]; pts += bulge_pts(p[:2], q[:2], p[2])[:-1]
            (closed if fl & 1 else open_).append(pts if fl & 1 else pts + [vs[-1][:2]])
            continue
        elif t == 'LINE':
            d = dict(g); open_.append([(float(d['10']), float(d['20'])), (float(d['11']), float(d['21']))])
        elif t == 'ARC':
            d = dict(g); open_.append(arc_pts(float(d['10']), float(d['20']), float(d['40']), math.radians(float(d['50'])), math.radians(float(d['51']))))
        elif t == 'CIRCLE':
            d = dict(g); circles.append((float(d['10']), float(d['20']), float(d['40'])))
        elif t == 'SPLINE':
            deg = int(next((v for c, v in g if c == '71'), '3')); fl = int(next((v for c, v in g if c == '70'), '0'))
            knots = [float(v) for c, v in g if c == '40']; wts = [float(v) for c, v in g if c == '41']
            ctrl = []; fit = []
            for c, v in g:
                if c == '10': ctrl.append([float(v), 0.0])
                elif c == '20': ctrl[-1][1] = float(v)
                elif c == '11': fit.append([float(v), 0.0])
                elif c == '21': fit[-1][1] = float(v)
            pts = bspline(deg, knots, ctrl, wts) if ctrl else fit
            (closed if fl & 1 and math.dist(pts[0], pts[-1]) < TOL else open_).append(pts)
        elif t not in ('VERTEX', 'SEQEND', 'TEXT', 'MTEXT', 'DIMENSION', 'POINT'):
            skipped[t] = skipped.get(t, 0) + 1
        i += 1
    return closed, circles, open_, skipped


def chain(open_):
    """Відкриті шматки → замкнені контури за збігом кінців."""
    loops, rest = [], [list(p) for p in open_ if len(p) >= 2]
    while rest:
        cur = rest.pop(0)
        grown = True
        while grown and math.dist(cur[0], cur[-1]) > TOL:
            grown = False
            for j, p in enumerate(rest):
                if math.dist(cur[-1], p[0]) <= TOL: cur += p[1:]
                elif math.dist(cur[-1], p[-1]) <= TOL: cur += p[::-1][1:]
                elif math.dist(cur[0], p[-1]) <= TOL: cur = p[:-1] + cur
                elif math.dist(cur[0], p[0]) <= TOL: cur = p[::-1][:-1] + cur
                else: continue
                rest.pop(j); grown = True; break
        if math.dist(cur[0], cur[-1]) <= TOL: loops.append(cur[:-1])
        else: raise SystemExit(f'незамкнений контур біля {cur[0]} … {cur[-1]}: перевірте DXF')
    return loops


def convert(path):
    closed, circles, open_, skipped = pieces(path)
    if skipped: print('пропущено типи:', skipped)
    loops = closed + chain(open_)
    circ_pts = [[(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
                for cx, cy, r in circles for n in [max(72, int(2 * math.pi * r / SEG))]]
    allp = [q for p in loops + circ_pts for q in p]
    x0, x1 = min(p[0] for p in allp), max(p[0] for p in allp); y0, y1 = min(p[1] for p in allp), max(p[1] for p in allp)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    # прибрати повтори точок (нульові відрізки)
    def clean(p):
        out = [p[0]]
        for q in p[1:]:
            if math.dist(q, out[-1]) > 1e-6: out.append(q)
        if math.dist(out[0], out[-1]) <= 1e-6: out.pop()
        return out
    polys = [[[round(x - cx, 3), round(y - cy, 3)] for x, y in clean(p)] for p in loops + circ_pts if len(p) >= 3]
    res = annotate(polys, [(x - cx, y - cy, r) for x, y, r in circles])
    res['source'] = 'dxf:' + os.path.basename(path)
    return res


if __name__ == '__main__':
    src, design, out = sys.argv[1], sys.argv[2], sys.argv[3]
    r = convert(src)
    data = json.load(open(out)) if os.path.exists(out) else {}
    data[design] = r; json.dump(data, open(out, 'w'))
    print(design, '← DXF', os.path.basename(src), '· ширина', r['width'], 'мм · висота', r['height'], 'мм · контурів', len(r['polys']),
          '· точок', r['points'], '· планок', len(r['bars']), '· отворів', len(r['screws']))
