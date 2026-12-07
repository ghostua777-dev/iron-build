# Шафа 007Ш5: сцена для рендерів Iron Shop (навик «vizualizator-iron-build», бібліотека ironviz).
# STEP складання — з КД 007Ш5_а на Google Диску («Инверторный шкаф на 5 АКБ»), у репозиторій не кладемо.
#   IRONVIZ=<навик>/scripts SH5_STEP=<шлях до STEP> ~/iv-venv/bin/python render/sh5/series.py <out> final all 24
import os, sys, math
sys.path.insert(0, os.environ.get('IRONVIZ', '/root/.claude/skills/synced/72d43616-01ee-4476-a6ca-ee7aa2db81cf_af9f2f6c-66ba-4862-ab63-8900bfdf3591/vizualizator-iron-build/scripts'))
from ironviz import *
import bpy, mathutils
STEP = os.environ.get('SH5_STEP', '/home/claude/sh5/step/Шафа під інвертор та 5 АКБ 007Ш5 СБ.STEP')
RAL = {'ral7026': 'RAL 7026', 'white': 'RAL 9003', 'black': 'RAL 9005'}

def part(o):
    return o.get('part', o.name)

def load(color='ral7026', finish='matte'):
    objs = G.import_cad(STEP, up='Z')
    R = mathutils.Matrix.Rotation(math.pi, 4, 'Z')        # фронт (двері) — до камери, у −Y
    for o in objs:
        o.matrix_world = R @ o.matrix_world
    G.apply_transforms(objs)
    body = M.powder(RAL[color], finish, edge=0.6)
    M.assign_rules(objs, [
        ('*Скло*', M.glass()),
        ('*Вентилятор*', M.plastic('#1b1c1e', 0.55)),
        ('*Решітка*', M.metal('chrome')),
        ('*Замок*', M.metal('chrome')),
        ('*Опора*', M.metal('zinc')),
        ('*Гайка*', M.metal('zinc')),
        ('*Палець*', M.metal('zinc')),
        ('*', body),
    ])
    G.ground(objs)
    return objs

def doors(objs):
    up = [o for o in objs if any(k in part(o) for k in ('Двері верхні', 'Скло'))]
    lo = [o for o in objs if 'Двері нижні' in part(o)]
    for o in objs:
        if 'Замок' in part(o):
            z = sum((o.matrix_world @ mathutils.Vector(c)).z for c in o.bound_box) / 8
            (up if z > 0.8 else lo).append(o)
    return up, lo

def hinge_axis(objs):
    pins = [o for o in objs if 'Палець' in part(o)]
    xs = []; ys = []
    for o in pins:
        bb = [o.matrix_world @ mathutils.Vector(c) for c in o.bound_box]
        xs.append(sum(v.x for v in bb) / 8); ys.append(sum(v.y for v in bb) / 8)
    return sum(xs) / len(xs), sum(ys) / len(ys)

def open_doors(objs, deg=105, which=('up', 'lo')):
    ax, ay = hinge_axis(objs)
    up, lo = doors(objs)
    T = mathutils.Matrix.Translation((ax, ay, 0)) @ mathutils.Matrix.Rotation(math.radians(-deg), 4, 'Z') @ mathutils.Matrix.Translation((-ax, -ay, 0))
    sel = (up if 'up' in which else []) + (lo if 'lo' in which else [])
    for o in sel:
        o.matrix_world = T @ o.matrix_world
    return sel

def bbmm(o):
    bb = [o.matrix_world @ mathutils.Vector(c) for c in o.bound_box]
    return ([min(v.x for v in bb) * 1000, min(v.y for v in bb) * 1000, min(v.z for v in bb) * 1000],
            [max(v.x for v in bb) * 1000, max(v.y for v in bb) * 1000, max(v.z for v in bb) * 1000])

def layout(objs):
    """Геометрія для умовних приладів: гнізда АКБ між напрямними, гребінка, лист дна, панелі, вікно."""
    g = sorted((sum(bbmm(o)[0][0] + bbmm(o)[1][0] for _ in [0]) / 2, o) for o in objs if 'Напрямна' in part(o))
    gx = [x for x, _ in g]
    gl, gh = bbmm(g[0][1])
    base = [o for o in objs if 'Лист основи' in part(o)][0]
    comb = [o for o in objs if 'Зуб' in part(o) or 'Планка гребінки' in part(o)]
    pan = [o for o in objs if 'Панель' in part(o)]
    glass = [o for o in objs if 'Скло' in part(o)][0]
    return dict(
        slots=[(gx[i] + gx[i + 1]) / 2 for i in range(len(gx) - 1)],
        floor=bbmm(base)[1][2],
        comb_front=min(bbmm(o)[0][1] for o in comb), comb_z=(min(bbmm(o)[0][2] for o in comb), max(bbmm(o)[1][2] for o in comb)),
        panel_front=min(bbmm(o)[0][1] for o in pan),
        win=bbmm(glass))

def devices(objs):
    """Інвертор і 5 АКБ — умовно (прилади не входять у комплект)."""
    L_ = layout(objs)
    case = M.plastic('#d9dadc', 0.38); dark = M.plastic('#17181a', 0.3); led = M.emission('#7fd6ff', 6.0)
    red = M.plastic('#b3261e', 0.4); blk = M.plastic('#202124', 0.4)
    out = []
    # АКБ Deye SE-F5 Pro-C 404×547×141 на ребрі: X 141, Y 404, Z 547; задня грань — до гребінки
    y1 = L_['comb_front'] - 1.0; y0 = y1 - 404
    for x in L_['slots']:
        b = G.box((141, 404, 547), (x, (y0 + y1) / 2, L_['floor'] + 547 / 2), round_edge=6, name='IVX_akb'); M.assign([b], case); out.append(b)
        f = G.box((112, 2, 300), (x, y0 - 0.6, L_['floor'] + 547 - 190), round_edge=1.5, name='IVX_akb_face'); M.assign([f], dark); out.append(f)
        l = G.box((70, 2.4, 5), (x, y0 - 1.2, L_['floor'] + 547 - 120), round_edge=1, name='IVX_akb_led'); M.assign([l], led); out.append(l)
        for dx, mat in ((-35, red), (35, blk)):
            t = G.cylinder(16, 14, (x + dx, y0 + 60, L_['floor'] + 547 + 7), round_edge=1.5, name='IVX_akb_term'); M.assign([t], mat); out.append(t)
    # Інвертор Deye SUN-12K 422×702×281: по осі, верх ≈1700, задня грань — на панелях, дисплей навпроти вікна
    yb = L_['panel_front'] - 2.0; yf = yb - 281; zt = 1700.0; zb = zt - 702
    inv = G.box((422, 281, 702), (0, (yf + yb) / 2, (zt + zb) / 2), round_edge=12, name='IVX_inv'); M.assign([inv], case); out.append(inv)
    wz = (L_['win'][0][2] + L_['win'][1][2]) / 2
    d = G.box((190, 2, 110), (0, yf - 0.6, wz), round_edge=3, name='IVX_inv_disp'); M.assign([d], dark); out.append(d)
    l = G.box((150, 2.4, 4), (0, yf - 1.2, wz - 95), round_edge=1, name='IVX_inv_led'); M.assign([l], led); out.append(l)
    for i in range(6):
        c = G.cylinder(18, 16, (-125 + i * 50, (yf + yb) / 2, zb - 8), round_edge=1.5, name='IVX_inv_gland'); M.assign([c], blk); out.append(c)
    return out
