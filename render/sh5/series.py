"""007Ш5 — серія кадрів для Iron Shop (3:4).  python series.py <out> <draft|final> [кадри,через,кому] [samples]"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sh5lib import *
OUT = sys.argv[1]; Q = sys.argv[2]; ONLY = sys.argv[3].split(',') if len(sys.argv) > 3 and sys.argv[3] != 'all' else None
SPP = int(sys.argv[4]) if len(sys.argv) > 4 else None
PX = 600 if Q == 'draft' else 1600
os.makedirs(OUT, exist_ok=True)
want = lambda k: ONLY is None or k in ONLY

def scene(color='ral7026'):
    core.new_scene(Q)
    objs = load(color)
    S.shadow_floor(objs)
    L.studio(objs, 'packshot')
    return objs

def shot(objs, name, **kw):
    a = dict(view='3q', el=14, fill=0.82, verticals=True, aspect=(3, 4))
    a.update(kw)
    C.shot(objs, **a)

def render(name, **kw):
    return core.render(f'{OUT}/{name}.png', px=PX, samples=SPP, **kw)

objs = None
def get(color='ral7026'):
    global objs
    objs = scene(color)
    return objs

if any(want(k) for k in ('hero', 'front', 'back', 'top', 'dims')):
    o = get()
    if want('hero'): shot(o, 'hero'); render('hero')
    if want('front'): shot(o, 'front', view='front', lens=100, el=4); render('front')
    if want('back'): shot(o, 'back', view='3q_back', el=16); render('back')
    if want('dims'):
        shot(o, 'dims', fill=0.70); C.dims(o, labels={'w': '900 мм', 'd': '501 мм', 'h': '1800 мм'}); render('dims')
    if want('top'):
        shot(o, 'top', view='detail', az=30, el=38, target=(0, 40, 1600), distance=1900, lens=70, fstop=11, verticals=False); render('top')
if any(want(k) for k in ('open', 'inuse')):
    o = get()
    open_doors(o, 105)
    L.studio(o, 'packshot')
    if want('open'): shot(o, 'open'); render('open')
    if want('inuse'):
        dev = devices(o)
        shot(o + dev, 'inuse'); render('inuse')
for c in ('white', 'black'):
    if want(c):
        o = get(c); shot(o, c); render(c)
print('DONE')
