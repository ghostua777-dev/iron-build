"""КС400 — сцени для рендера (Blender 5, Cycles CPU).
Запуск: ../../.bpyenv/bin/python scene.py <вид> <out.png> [scale] [samples] [exposure]
Види для магазину (студія сайту, 1200 × 1600): shop_hero, shop_dims, shop_detail, shop_hook, shop_kit;
вечірня сцена біля багаття: fire (вертикальний кадр), hero / handle / hook (горизонтальні).
Сітки виробу (studio.obj, dims.obj, kit.obj, hero.obj і *_pts.json) — з 3D-моделі КД, у репозиторій не кладемо."""
import bpy
import bmesh
import json
import math
import os
import random
import sys
from mathutils import Vector, Matrix, Euler

D = os.path.dirname(os.path.abspath(__file__))
VIEW = sys.argv[1] if len(sys.argv) > 1 else 'hero'
OUT = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(D, f'{VIEW}.png')
SCALE = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
SAMPLES = int(sys.argv[4]) if len(sys.argv) > 4 else 64
OUTDOOR = VIEW in ('hero', 'handle', 'hook', 'fire')
SHOP = VIEW.startswith('shop_')                     # кадри для Iron Shop: студія сайту (стіна + підлога з rack.html)
SHOP_GLB = os.path.join(D, '..', 'glb', 'studio.glb')     # студія сайту: python3 export_glb.py (render/)
EXPOSURE = float(sys.argv[5]) if len(sys.argv) > 5 else -0.85
random.seed(7)

# ───────────────────────── чиста сцена
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = SAMPLES
sc.cycles.use_adaptive_sampling = True
sc.cycles.adaptive_threshold = 0.02
sc.cycles.use_denoising = True
sc.cycles.denoiser = 'OPENIMAGEDENOISE'
sc.cycles.max_bounces = 6
sc.cycles.diffuse_bounces = 3
sc.cycles.glossy_bounces = 4
sc.cycles.transparent_max_bounces = 8
sc.cycles.volume_bounces = 0
sc.cycles.volume_step_rate = 2.0
sc.cycles.sample_clamp_indirect = 8.0
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast', 'AgX - Base Contrast'):
    try:
        sc.view_settings.look = look
        break
    except Exception:
        pass
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGBA'
sc.render.threads_mode = 'AUTO'

W = sc.world or bpy.data.worlds.new('World')
sc.world = W


# ───────────────────────── матеріали
def nodes_mat(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    return m, nt, out


def link(nt, a, b):
    nt.links.new(a, b)


def tex_coord(nt):
    return nt.nodes.new('ShaderNodeTexCoord')


def noise(nt, vec, scale, detail=6, rough=0.55, dist=0.0):
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough
    n.inputs['Distortion'].default_value = dist
    if vec is not None:
        link(nt, vec, n.inputs['Vector'])
    return n


def ramp(nt, fac, stops):
    r = nt.nodes.new('ShaderNodeValToRGB')
    el = r.color_ramp.elements
    el[0].position, el[0].color = stops[0][0], stops[0][1]
    el[1].position, el[1].color = stops[-1][0], stops[-1][1]
    for p, c in stops[1:-1]:
        e = el.new(p)
        e.color = c
    link(nt, fac, r.inputs['Fac'])
    return r


def bevel(nt, radius):
    b = nt.nodes.new('ShaderNodeBevel')
    b.samples = 8
    b.inputs['Radius'].default_value = radius
    return b


def mat_steel():
    """чорнена олією сталь: майже чорна, металева, тонка масляна плівка, різнотон"""
    m, nt, out = nodes_mat('STEEL')
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    tc = tex_coord(nt)
    n1 = noise(nt, tc.outputs['Object'], 18, 8, 0.6)
    col = ramp(nt, n1.outputs['Fac'], [(0.3, (0.020, 0.019, 0.018, 1)), (0.55, (0.032, 0.028, 0.025, 1)), (0.75, (0.022, 0.024, 0.030, 1))])
    link(nt, col.outputs['Color'], bs.inputs['Base Color'])
    n2 = noise(nt, tc.outputs['Object'], 45, 4, 0.5)
    rg = ramp(nt, n2.outputs['Fac'], [(0.35, (0.30, 0.30, 0.30, 1)), (0.7, (0.46, 0.46, 0.46, 1))])
    link(nt, rg.outputs['Color'], bs.inputs['Roughness'])
    bs.inputs['Metallic'].default_value = 0.85
    bs.inputs['Coat Weight'].default_value = 0.18
    bs.inputs['Coat Roughness'].default_value = 0.15
    bv = bevel(nt, 0.0007)
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.04
    bump.inputs['Distance'].default_value = 0.0005
    link(nt, n2.outputs['Fac'], bump.inputs['Height'])
    link(nt, bv.outputs['Normal'], bump.inputs['Normal'])
    link(nt, bump.outputs['Normal'], bs.inputs['Normal'])
    link(nt, bs.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_enamel():
    m, nt, out = nodes_mat('ENAMEL')
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bs.inputs['Base Color'].default_value = (0.022, 0.022, 0.023, 1)
    bs.inputs['Roughness'].default_value = 0.62
    bs.inputs['Specular IOR Level'].default_value = 0.45
    bv = bevel(nt, 0.0006)
    tc = tex_coord(nt)
    n = noise(nt, tc.outputs['Object'], 220, 3, 0.5)
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.06
    bump.inputs['Distance'].default_value = 0.0002
    link(nt, n.outputs['Fac'], bump.inputs['Height'])
    link(nt, bv.outputs['Normal'], bump.inputs['Normal'])
    link(nt, bump.outputs['Normal'], bs.inputs['Normal'])
    link(nt, bs.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_wood():
    """бук, просочений олією. Координати — від порожнього об'єкта, вісь X якого йде вздовж ручки
    (fix_wood): кільця річних шарів навколо осі, зміщеної від осі ручки на 45 мм, — волокна вздовж ручки"""
    m, nt, out = nodes_mat('WOOD')
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    tc = tex_coord(nt)
    wv = nt.nodes.new('ShaderNodeTexWave')
    wv.wave_type = 'RINGS'
    wv.rings_direction = 'X'
    wv.inputs['Scale'].default_value = 70           # крок шарів ≈ 4,5 мм
    wv.inputs['Distortion'].default_value = 3.5
    wv.inputs['Detail'].default_value = 2
    link(nt, tc.outputs['Object'], wv.inputs['Vector'])
    mp = nt.nodes.new('ShaderNodeMapping')          # волокна й серцевинні промені — витягнуті вздовж X
    mp.inputs['Scale'].default_value = (25.0, 420.0, 420.0)
    link(nt, tc.outputs['Object'], mp.inputs['Vector'])
    fib = noise(nt, mp.outputs['Vector'], 1.0, 3, 0.6)
    ray = ramp(nt, fib.outputs['Fac'], [(0.64, (0, 0, 0, 1)), (0.70, (1, 1, 1, 1))])
    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'FLOAT'
    mix.inputs['Factor'].default_value = 0.2
    link(nt, wv.outputs['Fac'], mix.inputs['A'])
    link(nt, fib.outputs['Fac'], mix.inputs['B'])
    col = ramp(nt, mix.outputs['Result'], [(0.25, (0.27, 0.15, 0.075, 1)), (0.6, (0.38, 0.23, 0.12, 1)), (0.9, (0.43, 0.27, 0.15, 1))])
    dk = nt.nodes.new('ShaderNodeMix')
    dk.data_type = 'RGBA'
    dk.blend_type = 'MULTIPLY'
    sock = lambda col_, ident: next(s for s in col_ if s.identifier == ident)
    link(nt, ray.outputs['Color'], sock(dk.inputs, 'Factor_Float'))
    link(nt, col.outputs['Color'], sock(dk.inputs, 'A_Color'))
    sock(dk.inputs, 'B_Color').default_value = (0.8, 0.74, 0.7, 1)
    link(nt, sock(dk.outputs, 'Result_Color'), bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = 0.45
    bs.inputs['Coat Weight'].default_value = 0.15
    bs.inputs['Coat Roughness'].default_value = 0.25
    bv = bevel(nt, 0.0008)
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.05
    bump.inputs['Distance'].default_value = 0.0003
    link(nt, fib.outputs['Fac'], bump.inputs['Height'])
    link(nt, bv.outputs['Normal'], bump.inputs['Normal'])
    link(nt, bump.outputs['Normal'], bs.inputs['Normal'])
    link(nt, bs.outputs['BSDF'], out.inputs['Surface'])
    return m


def fix_wood(objs):
    """вісь ручки — головна вісь вершин (PCA); порожній об'єкт: X ≈ вісь ручки (нахил 1,5°), центр зміщено на 45 мм"""
    import numpy as np
    g = [o for o in objs if o.name.startswith('Ручка дерев')]
    if not g:
        return
    o = g[0]
    co = np.empty(len(o.data.vertices) * 3)
    o.data.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    W = np.array(o.matrix_world)
    co = co @ W[:3, :3].T + W[:3, 3]
    c = co.mean(0)
    ax = Vector(np.linalg.svd(co - c, full_matrices=False)[2][0]).normalized()
    side = ax.cross(Vector((0, 0, 1)))
    if side.length < 1e-3:
        side = ax.cross(Vector((0, 1, 0)))
    side.normalize()
    perp = side.cross(ax).normalized()
    ax2 = (ax + perp * math.tan(math.radians(1.5))).normalized()
    y = (side - ax2 * side.dot(ax2)).normalized()
    z = ax2.cross(y)
    e = bpy.data.objects.new('Волокна бука', None)
    sc.collection.objects.link(e)
    e.matrix_world = Matrix.Translation(Vector(c.tolist()) + perp * 0.045) @ Matrix((ax2, y, z)).transposed().to_4x4()
    for n in MATS['WOOD'].node_tree.nodes:
        if n.type == 'TEX_COORD':
            n.object = e


def mat_bark():
    """кора поліна: пластини, витягнуті вздовж осі поліна (локальна Z), темні борозни між ними"""
    m, nt, out = nodes_mat('BARK')
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    tc = tex_coord(nt)
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (95.0, 95.0, 11.0)
    link(nt, tc.outputs['Object'], mp.inputs['Vector'])
    vor = nt.nodes.new('ShaderNodeTexVoronoi')
    vor.feature = 'DISTANCE_TO_EDGE'
    vor.inputs['Scale'].default_value = 1.0
    vor.inputs['Randomness'].default_value = 0.9
    link(nt, mp.outputs['Vector'], vor.inputs['Vector'])
    edge = ramp(nt, vor.outputs['Distance'], [(0.0, (0, 0, 0, 1)), (0.16, (1, 1, 1, 1))])
    fine = noise(nt, tc.outputs['Object'], 320, 6, 0.6)
    h = nt.nodes.new('ShaderNodeMix')
    h.data_type = 'FLOAT'
    h.inputs['Factor'].default_value = 0.3
    link(nt, edge.outputs['Color'], h.inputs['A'])
    link(nt, fine.outputs['Fac'], h.inputs['B'])
    col = ramp(nt, h.outputs['Result'], [(0.1, (0.012, 0.009, 0.007, 1)), (0.55, (0.045, 0.033, 0.023, 1)), (0.9, (0.075, 0.058, 0.042, 1))])
    link(nt, col.outputs['Color'], bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = 0.88
    bs.inputs['Specular IOR Level'].default_value = 0.25
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 1.0
    bump.inputs['Distance'].default_value = 0.005
    link(nt, h.outputs['Result'], bump.inputs['Height'])
    link(nt, bump.outputs['Normal'], bs.inputs['Normal'])
    link(nt, bs.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_pin():
    m, nt, out = nodes_mat('PIN')
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bs.inputs['Base Color'].default_value = (0.18, 0.18, 0.18, 1)
    bs.inputs['Metallic'].default_value = 1.0
    bs.inputs['Roughness'].default_value = 0.3
    link(nt, bs.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_simple(name, color, rough=0.5, metal=0.0, spec=0.5, bump_scale=0.0, bump_str=0.0, emission=None, bump_dist=0.002):
    m, nt, out = nodes_mat(name)
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bs.inputs['Base Color'].default_value = color
    bs.inputs['Roughness'].default_value = rough
    bs.inputs['Metallic'].default_value = metal
    bs.inputs['Specular IOR Level'].default_value = spec
    if bump_scale:
        tc = tex_coord(nt)
        n = noise(nt, tc.outputs['Object'], bump_scale, 8, 0.6)
        bump = nt.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = bump_str
        bump.inputs['Distance'].default_value = bump_dist
        link(nt, n.outputs['Fac'], bump.inputs['Height'])
        link(nt, bump.outputs['Normal'], bs.inputs['Normal'])
    if emission:
        bs.inputs['Emission Color'].default_value = emission[0]
        bs.inputs['Emission Strength'].default_value = emission[1]
    link(nt, bs.outputs['BSDF'], out.inputs['Surface'])
    return m


MATS = {'STEEL': mat_steel(), 'ENAMEL': mat_enamel(), 'WOOD': mat_wood(), 'PIN': mat_pin()}


# ───────────────────────── виріб із моделі КД
def import_product(name, yaw=0.0):
    """yaw — поворот виробу навколо осі стійки, ° (як на поворотному столі)"""
    before = set(bpy.data.objects)
    bpy.ops.wm.obj_import(filepath=os.path.join(D, f'{name}.obj'), forward_axis='Y', up_axis='Z')
    objs = [o for o in bpy.data.objects if o not in before]
    R = Matrix.Rotation(math.radians(yaw), 4, 'Z')
    for o in objs:
        me = o.data
        if yaw:
            me.transform(R)
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        for i, slot in enumerate(o.material_slots):
            nm = slot.material.name.split('.')[0] if slot.material else 'STEEL'
            o.material_slots[i].material = MATS.get(nm, MATS['STEEL'])
    fix_wood(objs)
    return objs


def obj_from_bm(name, bm, mat=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    if mat:
        o.data.materials.append(mat)
    return o


def smooth(o):
    o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons))


def lathe(name, prof, steps=72, mat=None):
    """тіло обертання навколо Z: prof — [(r, z)]"""
    bm = bmesh.new()
    vs = [bm.verts.new((r, 0, z)) for r, z in prof]
    es = [bm.edges.new((vs[i], vs[i + 1])) for i in range(len(vs) - 1)]
    bmesh.ops.spin(bm, geom=vs + es, cent=(0, 0, 0), axis=(0, 0, 1), angle=math.radians(360), steps=steps, use_duplicate=False)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = obj_from_bm(name, bm, mat)
    smooth(o)
    return o


def tube_curve(name, pts, r, mat=None):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = r
    cu.bevel_resolution = 6
    sp = cu.splines.new('POLY')
    sp.points.add(len(pts) - 1)
    for p, c in zip(sp.points, pts):
        p.co = (c[0], c[1], c[2], 1)
    o = bpy.data.objects.new(name, cu)
    sc.collection.objects.link(o)
    if mat:
        o.data.materials.append(mat)
    return o


# ───────────────────────── казанок і сковорідка
def kettle(hook_pt, ears_axis):
    """чавунний казанок 5 л на дужці, дужка лежить у дні внутрішньої дуги гака"""
    iron = mat_simple('IRON', (0.007, 0.0065, 0.0065, 1), rough=0.42, spec=0.5, bump_scale=160, bump_str=0.3, bump_dist=0.0004)
    soot = mat_simple('SOOT', (0.012, 0.011, 0.010, 1), rough=0.9, spec=0.2, bump_scale=90, bump_str=0.3, bump_dist=0.0006)
    rim_z, H, R = 0.0, 0.165, 0.118
    body = [(0.0, -H), (0.07, -H), (0.095, -H + 0.006), (0.110, -H + 0.03), (R, -0.06), (R + 0.002, -0.01), (R + 0.008, 0.0),
            (R + 0.008, 0.004), (R - 0.004, 0.004), (R - 0.006, -0.01), (R - 0.006, -0.06), (0.104, -H + 0.032),
            (0.09, -H + 0.011), (0.066, -H + 0.005), (0.0, -H + 0.005)]
    pot = lathe('Казанок', body, 96, iron)
    pot.data.materials.append(soot)
    for p in pot.data.polygons:
        if p.center.z < -0.11:
            p.material_index = 1
    lid = lathe('Кришка', [(0.0, 0.028), (0.03, 0.026), (0.09, 0.012), (R + 0.004, 0.004), (R + 0.004, 0.0), (0.0, 0.016)], 96, iron)
    knob = lathe('Ручка кришки', [(0.0, 0.026), (0.012, 0.026), (0.016, 0.045), (0.0, 0.048)], 32, iron)
    # дужка Ø6: від вушок через гак
    ear = R + 0.012
    top = 0.20
    pts = []
    for i in range(0, 41):
        a = math.pi * i / 40
        x = -ear * math.cos(a)
        z = 0.012 + (top - 0.012) * math.sin(a) ** 0.7
        pts.append((x, 0, z))
    bail = tube_curve('Дужка', pts, 0.003, iron)
    ears = []
    for s in (-1, 1):
        e = lathe(f'Вушко {s}', [(0.0, -0.012), (0.012, -0.012), (0.012, 0.012), (0.0, 0.012)], 24, iron)
        e.rotation_euler = (0, math.pi / 2, 0)
        e.location = (s * (R + 0.006), 0, 0.0)
        ears.append(e)
    group = [pot, lid, knob, bail] + ears
    root = bpy.data.objects.new('Казанок-група', None)
    sc.collection.objects.link(root)
    for o in group:
        o.parent = root
    root.location = Vector(hook_pt) - Vector((0, 0, top - 0.003))
    root.rotation_euler = (0, 0, math.atan2(ears_axis[1], ears_axis[0]))
    return root


def skillet(center, angle):
    iron = bpy.data.materials.get('IRON')
    R = 0.13
    pan = lathe('Сковорідка', [(0.0, 0.0), (R - 0.02, 0.0), (R, 0.012), (R + 0.006, 0.048), (R + 0.002, 0.05),
                               (R - 0.006, 0.014), (R - 0.022, 0.006), (0.0, 0.006)], 96, iron)
    h = bpy.data.objects.new('Ручка сковорідки', bpy.data.meshes.new('h'))
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.15, 0.028, 0.012), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(R + 0.075, 0, 0.04), verts=bm.verts)
    bm.to_mesh(h.data)
    bm.free()
    sc.collection.objects.link(h)
    h.data.materials.append(iron)
    bv = h.modifiers.new('b', 'BEVEL')
    bv.width = 0.004
    bv.segments = 3
    root = bpy.data.objects.new('Сковорідка-група', None)
    sc.collection.objects.link(root)
    pan.parent = root
    h.parent = root
    # ковбаски
    meat = bpy.data.materials.new('MEAT')
    meat.use_nodes = True
    nt = meat.node_tree
    bs = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = 60
    nt.links.new(tc.outputs['Object'], n.inputs['Vector'])
    cr = nt.nodes.new('ShaderNodeValToRGB')
    cr.color_ramp.elements[0].position = 0.35
    cr.color_ramp.elements[0].color = (0.16, 0.05, 0.02, 1)
    cr.color_ramp.elements[1].position = 0.7
    cr.color_ramp.elements[1].color = (0.42, 0.14, 0.05, 1)
    nt.links.new(n.outputs['Fac'], cr.inputs['Fac'])
    nt.links.new(cr.outputs['Color'], bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = 0.28
    bs.inputs['Subsurface Weight'].default_value = 0.15
    bs.inputs['Coat Weight'].default_value = 0.4
    for i, (dx, dy, rz) in enumerate(((-0.03, -0.045, 0.15), (0.0, -0.012, -0.1), (0.02, 0.025, 0.05), (-0.01, 0.058, -0.2))):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=1.0)
        bmesh.ops.scale(bm, vec=(0.07, 0.015, 0.015), verts=bm.verts)
        s = obj_from_bm(f'Ковбаска {i}', bm, meat)
        smooth(s)
        s.location = (dx, dy, 0.006 + 0.015)
        s.rotation_euler = (0, 0, rz)
        dm = s.modifiers.new('bend', 'SIMPLE_DEFORM')
        dm.deform_method = 'BEND'
        dm.angle = math.radians(25)
        dm.deform_axis = 'Z'
        s.parent = root
    root.location = center
    root.rotation_euler = (0, 0, angle)
    return root


# ───────────────────────── вогнище
def outdoor(F):
    # небо: сутінки
    W.use_nodes = True
    nt = W.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    bg = nt.nodes.new('ShaderNodeBackground')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs['Vector'])
    r = nt.nodes.new('ShaderNodeValToRGB')
    el = r.color_ramp.elements
    el[0].position, el[0].color = 0.0, (0.62, 0.30, 0.14, 1)
    el[1].position, el[1].color = 0.42, (0.03, 0.055, 0.16, 1)
    mid = el.new(0.1)
    mid.color = (0.26, 0.18, 0.25, 1)
    nt.links.new(sep.outputs['Z'], r.inputs['Fac'])
    nt.links.new(r.outputs['Color'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 0.55
    nt.links.new(bg.outputs['Background'], out.inputs['Surface'])
    # ґрунт
    m, mt, mo = nodes_mat('GROUND')
    bs = mt.nodes.new('ShaderNodeBsdfPrincipled')
    tc = mt.nodes.new('ShaderNodeTexCoord')
    n1 = noise(mt, tc.outputs['Object'], 3.0, 10, 0.62)
    n2 = noise(mt, tc.outputs['Object'], 28, 8, 0.7)
    c1 = ramp(mt, n1.outputs['Fac'], [(0.38, (0.055, 0.042, 0.028, 1)), (0.52, (0.09, 0.075, 0.045, 1)), (0.62, (0.07, 0.085, 0.035, 1))])
    dist = mt.nodes.new('ShaderNodeVectorMath')
    dist.operation = 'DISTANCE'
    dist.inputs[1].default_value = (F[0], F[1], 0)
    mt.links.new(tc.outputs['Object'], dist.inputs[0])
    ash = ramp(mt, dist.outputs['Value'], [(0.0, (1, 1, 1, 1)), (0.5, (0, 0, 0, 1))])
    mix = mt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mt.links.new(ash.outputs['Color'], mix.inputs['Factor'])
    mt.links.new(c1.outputs['Color'], mix.inputs['A'])
    mix.inputs['B'].default_value = (0.03, 0.028, 0.026, 1)
    mt.links.new(mix.outputs['Result'], bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = 0.92
    bs.inputs['Specular IOR Level'].default_value = 0.25
    bump = mt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.6
    bump.inputs['Distance'].default_value = 0.004
    mt.links.new(n2.outputs['Fac'], bump.inputs['Height'])
    mt.links.new(bump.outputs['Normal'], bs.inputs['Normal'])
    mt.links.new(bs.outputs['BSDF'], mo.inputs['Surface'])
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=80.0)
    g = obj_from_bm('Ґрунт', bm, m)
    g.location = (0, 0, 0)
    # камінці кола
    rock = mat_simple('ROCK', (0.055, 0.052, 0.05, 1), rough=0.85, spec=0.3, bump_scale=40, bump_str=0.5, bump_dist=0.003)
    tex = bpy.data.textures.new('rocktex', 'CLOUDS')
    tex.noise_scale = 0.35
    n_st, R = 15, 0.27
    for i in range(n_st):
        a = 2 * math.pi * i / n_st + random.uniform(-0.08, 0.08)
        if abs(math.atan2(math.sin(a - math.pi / 2), math.cos(a - math.pi / 2))) < 0.3:
            continue                                     # прогалина біля кілка
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
        s = obj_from_bm(f'Камінь {i}', bm, rock)
        smooth(s)
        sx, sy, sz = random.uniform(0.05, 0.068), random.uniform(0.04, 0.055), random.uniform(0.032, 0.048)
        s.scale = (sx, sy, sz)
        s.rotation_euler = (random.uniform(-.3, .3), random.uniform(-.3, .3), a + random.uniform(-.4, .4))
        rr = R + random.uniform(-0.015, 0.02)
        s.location = (F[0] + rr * math.cos(a), F[1] + rr * math.sin(a), sz * 0.55)
        dm = s.modifiers.new('d', 'DISPLACE')
        dm.texture = tex
        dm.strength = 0.25
        dm.texture_coords = 'OBJECT'
    # поліна «зіркою»
    bark = mat_bark()
    char_ = bpy.data.materials.new('CHAR')
    char_.use_nodes = True
    nt = char_.node_tree
    bs = nt.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value = (0.015, 0.012, 0.01, 1)
    bs.inputs['Roughness'].default_value = 0.95
    tc = nt.nodes.new('ShaderNodeTexCoord')
    vor = nt.nodes.new('ShaderNodeTexVoronoi')
    vor.feature = 'DISTANCE_TO_EDGE'
    vor.inputs['Scale'].default_value = 90
    nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
    cr = nt.nodes.new('ShaderNodeValToRGB')
    cr.color_ramp.elements[0].position = 0.0
    cr.color_ramp.elements[0].color = (1.0, 0.22, 0.03, 1)
    cr.color_ramp.elements[1].position = 0.08
    cr.color_ramp.elements[1].color = (0, 0, 0, 1)
    nt.links.new(vor.outputs['Distance'], cr.inputs['Fac'])
    nt.links.new(cr.outputs['Color'], bs.inputs['Emission Color'])
    bs.inputs['Emission Strength'].default_value = 1.4
    for i in range(5):
        a = 2 * math.pi * i / 5 + 0.4
        L, r = random.uniform(0.34, 0.38), random.uniform(0.032, 0.045)
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=r, radius2=r * 0.92, depth=L)
        lg = obj_from_bm(f'Поліно {i}', bm, bark)
        lg.data.materials.append(char_)
        for p in lg.data.polygons:
            if p.center.z > L * 0.18:
                p.material_index = 1
        smooth(lg)
        lg.rotation_euler = (0, math.radians(90 - 8), a + math.pi)
        lg.location = (F[0] + 0.12 * math.cos(a), F[1] + 0.12 * math.sin(a), r + 0.012)
        dm = lg.modifiers.new('d', 'DISPLACE')
        dm.texture = tex
        dm.strength = 0.012
    # жар
    coal = bpy.data.materials.new('COAL')
    coal.use_nodes = True
    nt = coal.node_tree
    bs = nt.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value = (0.02, 0.015, 0.01, 1)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = 14
    n.inputs['Detail'].default_value = 4
    nt.links.new(tc.outputs['Object'], n.inputs['Vector'])
    cr = nt.nodes.new('ShaderNodeValToRGB')
    cr.color_ramp.elements[0].position = 0.42
    cr.color_ramp.elements[0].color = (0, 0, 0, 1)
    cr.color_ramp.elements[1].position = 0.75
    cr.color_ramp.elements[1].color = (1.0, 0.2, 0.02, 1)
    nt.links.new(n.outputs['Fac'], cr.inputs['Fac'])
    nt.links.new(cr.outputs['Color'], bs.inputs['Emission Color'])
    bs.inputs['Emission Strength'].default_value = 1.6
    for i in range(26):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        c = obj_from_bm(f'Жар {i}', bm, coal)
        rr = random.uniform(0, 0.14)
        a = random.uniform(0, 2 * math.pi)
        s = random.uniform(0.014, 0.03)
        c.scale = (s * random.uniform(1, 1.6), s, s * 0.7)
        c.rotation_euler = (random.uniform(0, 3), random.uniform(0, 3), random.uniform(0, 3))
        c.location = (F[0] + rr * math.cos(a), F[1] + rr * math.sin(a), s * 0.5)
    # полум'я — об'єм з випромінюванням
    fm = bpy.data.materials.new('FLAME')
    fm.use_nodes = True
    nt = fm.node_tree
    nt.nodes.clear()
    o = nt.nodes.new('ShaderNodeOutputMaterial')
    pv = nt.nodes.new('ShaderNodeVolumePrincipled')
    pv.inputs['Density'].default_value = 0.0
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])
    # конус: r_max(z) = 0.16·(1 − z/0.5)
    mz = nt.nodes.new('ShaderNodeMath')
    mz.operation = 'MULTIPLY'
    mz.inputs[1].default_value = 2.0
    nt.links.new(sep.outputs['Z'], mz.inputs[0])
    one_m = nt.nodes.new('ShaderNodeMath')
    one_m.operation = 'SUBTRACT'
    one_m.inputs[0].default_value = 1.0
    one_m.use_clamp = True
    nt.links.new(mz.outputs['Value'], one_m.inputs[1])
    rr = nt.nodes.new('ShaderNodeVectorMath')
    rr.operation = 'LENGTH'
    cxy = nt.nodes.new('ShaderNodeCombineXYZ')
    nt.links.new(sep.outputs['X'], cxy.inputs['X'])
    nt.links.new(sep.outputs['Y'], cxy.inputs['Y'])
    nt.links.new(cxy.outputs['Vector'], rr.inputs[0])
    rn = nt.nodes.new('ShaderNodeMath')
    rn.operation = 'DIVIDE'
    nt.links.new(rr.outputs['Value'], rn.inputs[0])
    rmax = nt.nodes.new('ShaderNodeMath')
    rmax.operation = 'MULTIPLY_ADD'
    nt.links.new(one_m.outputs['Value'], rmax.inputs[0])
    rmax.inputs[1].default_value = 0.23
    rmax.inputs[2].default_value = 0.005
    nt.links.new(rmax.outputs['Value'], rn.inputs[1])
    cone = nt.nodes.new('ShaderNodeMath')
    cone.operation = 'SUBTRACT'
    cone.inputs[0].default_value = 1.0
    nt.links.new(rn.outputs['Value'], cone.inputs[1])
    # язики: розтягнутий по Z шум
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (17.0, 17.0, 2.8)
    wn = noise(nt, tc.outputs['Object'], 6.0, 3, 0.5)
    wv = nt.nodes.new('ShaderNodeVectorMath')
    wv.operation = 'MULTIPLY_ADD'
    nt.links.new(wn.outputs['Color'], wv.inputs[0])
    wv.inputs[1].default_value = (0.05, 0.05, 0.12)
    nt.links.new(tc.outputs['Object'], wv.inputs[2])
    nt.links.new(wv.outputs['Vector'], mp.inputs['Vector'])
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 1.6
    nz.inputs['Detail'].default_value = 8
    nz.inputs['Distortion'].default_value = 1.6
    nt.links.new(mp.outputs['Vector'], nz.inputs['Vector'])
    mult = nt.nodes.new('ShaderNodeMath')
    mult.operation = 'MULTIPLY'
    nt.links.new(cone.outputs['Value'], mult.inputs[0])
    nt.links.new(nz.outputs['Fac'], mult.inputs[1])
    shp = nt.nodes.new('ShaderNodeMapRange')
    shp.inputs['From Min'].default_value = 0.30
    shp.inputs['From Max'].default_value = 0.70
    nt.links.new(mult.outputs['Value'], shp.inputs['Value'])
    strn = nt.nodes.new('ShaderNodeMath')
    strn.operation = 'MULTIPLY'
    strn.inputs[1].default_value = 30.0
    nt.links.new(shp.outputs['Result'], strn.inputs[0])
    nt.links.new(strn.outputs['Value'], pv.inputs['Emission Strength'])
    bb = nt.nodes.new('ShaderNodeBlackbody')
    tmp = nt.nodes.new('ShaderNodeMapRange')
    tmp.inputs['To Min'].default_value = 1150
    tmp.inputs['To Max'].default_value = 1750
    nt.links.new(shp.outputs['Result'], tmp.inputs['Value'])
    nt.links.new(tmp.outputs['Result'], bb.inputs['Temperature'])
    nt.links.new(bb.outputs['Color'], pv.inputs['Emission Color'])
    nt.links.new(pv.outputs['Volume'], o.inputs['Volume'])
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.5, 0.5, 0.56), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0, 0, 0.28), verts=bm.verts)
    fl = obj_from_bm('Полум\'я', bm, fm)
    fl.location = (F[0], F[1], 0.02)
    fl.visible_shadow = False
    # світло від вогню
    for i, (dx, dy, dz, pw) in enumerate(((0.03, 0.0, 0.16, 4), (0.06, -0.02, 0.28, 2.2), (-0.02, 0.03, 0.10, 1.2))):
        L = bpy.data.lights.new(f'Вогонь {i}', 'POINT')
        L.energy = pw
        L.color = (1.0, 0.36, 0.09)
        L.shadow_soft_size = 0.09
        lo = bpy.data.objects.new(L.name, L)
        lo.location = (F[0] + dx, F[1] + dy, dz)
        sc.collection.objects.link(lo)
    # холодний контровий місяць
    sun = bpy.data.lights.new('Місяць', 'SUN')
    sun.energy = 0.6
    sun.color = (0.55, 0.65, 1.0)
    sun.angle = math.radians(2)
    so = bpy.data.objects.new('Місяць', sun)
    so.rotation_euler = (math.radians(70), 0, math.radians(160))
    sc.collection.objects.link(so)
    # м'яке заповнення спереду
    A = bpy.data.lights.new('Заповнення', 'AREA')
    A.energy = 14
    A.size = 2.0
    A.color = (1.0, 0.78, 0.6)
    ao = bpy.data.objects.new('Заповнення', A)
    ao.location = (-1.6, -2.6, 1.5)
    sc.collection.objects.link(ao)
    look_at(ao, (0, -0.2, 0.4))
    # ліс на горизонті — силуети
    tree = mat_simple('TREE', (0.012, 0.018, 0.012, 1), rough=0.9, spec=0.1)
    for i in range(140):
        a = random.uniform(math.radians(5), math.radians(175))
        d = random.uniform(70, 130)
        x, y = d * math.cos(a), d * math.sin(a)
        h = random.uniform(6, 11)
        for k in range(3):
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=h * (0.26 - k * 0.06), radius2=0.0, depth=h * (0.55 - k * 0.1))
            t = obj_from_bm(f'Ялина {i}.{k}', bm, tree)
            t.location = (x, y, h * (0.28 + k * 0.22))
    # іскри
    spark = mat_simple('SPARK', (0, 0, 0, 1), emission=((1.0, 0.3, 0.04, 1), 7))
    for i in range(22):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.0016)
        s = obj_from_bm(f'Іскра {i}', bm, spark)
        s.location = (F[0] + random.gauss(0, 0.06), F[1] + random.gauss(0, 0.06), random.uniform(0.25, 0.75))
        s.visible_shadow = False


# ───────────────────────── студія: білий фон, ловець тіней, софтбокси
def studio(floor_z=0.0):
    W.use_nodes = True
    nt = W.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Color'].default_value = (0.05, 0.05, 0.05, 1)
    bg.inputs['Strength'].default_value = 1.0
    nt.links.new(bg.outputs['Background'], out.inputs['Surface'])
    sc.render.film_transparent = True
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=8.0)
    fl = obj_from_bm('Підлога', bm, mat_simple('FLOOR', (0.8, 0.8, 0.8, 1), rough=0.8))
    fl.location = (0, 0, floor_z)
    fl.is_shadow_catcher = True

    def area(name, loc, target, size, size_y, energy, color=(1, 1, 1)):
        L = bpy.data.lights.new(name, 'AREA')
        L.shape = 'RECTANGLE'
        L.size, L.size_y, L.energy, L.color = size, size_y, energy, color
        o = bpy.data.objects.new(name, L)
        o.location = loc
        sc.collection.objects.link(o)
        look_at(o, target)
        return o
    return area


def look_at(o, target):
    d = Vector(target) - o.location
    o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def camera(loc, target, lens=50, fstop=None, focus=None, ortho=None):
    cd = bpy.data.cameras.new('Камера')
    cd.lens = lens
    cd.sensor_width = 36
    if ortho:
        cd.type = 'ORTHO'
        cd.ortho_scale = ortho
    co = bpy.data.objects.new('Камера', cd)
    co.location = loc
    sc.collection.objects.link(co)
    look_at(co, target)
    sc.camera = co
    if fstop:
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = fstop
        cd.dof.focus_distance = focus or (Vector(target) - Vector(loc)).length
    return co


def res(w, h):
    sc.render.resolution_x = int(w * SCALE)
    sc.render.resolution_y = int(h * SCALE)
    sc.render.resolution_percentage = 100


def bounce(cpos, tgt):
    """тепле відбите світло від вогню біля камери (для крупних планів)"""
    L = bpy.data.lights.new('Відбите', 'AREA')
    L.energy, L.size, L.color = 5.0, 0.5, (1.0, 0.62, 0.36)
    o = bpy.data.objects.new('Відбите', L)
    o.location = Vector(cpos) + Vector((0.12, -0.05, -0.12))
    sc.collection.objects.link(o)
    look_at(o, tgt)


# ───────────────────────── студія Iron Shop (як у blender_render.py репозиторію сайту)
def shop_setup():
    sc.render.film_transparent = False
    sc.render.image_settings.color_mode = 'RGB'
    sc.view_settings.exposure = EXPOSURE
    sc.cycles.adaptive_threshold = 0.03
    W.use_nodes = True
    nt = W.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Color'].default_value = (0.36, 0.32, 0.28, 1)
    bg.inputs['Strength'].default_value = 0.18          # як у кадрів шафи (README сайту)
    nt.links.new(bg.outputs['Background'], out.inputs['Surface'])
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=SHOP_GLB)
    for o in [o for o in bpy.data.objects if o not in before]:
        if o.type != 'MESH':
            continue
        if any(s.material and s.material.name.startswith('wall') for s in o.material_slots):
            # виріб невисокий (0,8 м) і камера ближче, ніж для стійки 007: щоб плями світла з вікна
            # потрапили в кадр, стіну з її текстурою опускаємо на 0,6 м і зсуваємо праворуч на 0,3 м
            o.matrix_world.translation += Vector((0.3, 0.0, -0.6))
        for s in o.material_slots:
            p = s.material.node_tree.nodes.get('Principled BSDF') if s.material else None
            if p:
                p.inputs['Roughness'].default_value = 0.92
                p.inputs['Specular IOR Level'].default_value = 0.25

    def area(name, loc, target, size, power, color):
        L = bpy.data.lights.new(name, 'AREA')
        L.energy, L.color, L.shape, L.size = power, color, 'RECTANGLE', size
        o = bpy.data.objects.new(name, L)
        sc.collection.objects.link(o)
        o.location = loc
        look_at(o, target)
        return o
    area('key', (-2.7, -2.4, 3.2), (0, 0.2, 0.7), 1.3, 500, (1.0, 0.965, 0.93))
    area('fill', (2.6, -3.4, 1.6), (0, 0, 0.8), 2.6, 120, (0.93, 0.96, 1.0))
    area('top', (0.3, -0.4, 3.4), (0, 0, 0.8), 2.0, 70, (1, 0.98, 0.95))
    res(1200, 1600)


def shop_cam(pos, fov=30.0, fy=None, look=None, fstop=None):
    """level=True (look=None): камера горизонтальна, кадр зсунуто на висоту fy — вертикалі прямі"""
    cd = bpy.data.cameras.new('cam')
    cd.sensor_fit = 'VERTICAL'
    cd.sensor_height = 24.0
    cd.angle_y = math.radians(fov)
    cd.clip_start, cd.clip_end = 0.05, 40
    co = bpy.data.objects.new('cam', cd)
    sc.collection.objects.link(co)
    sc.camera = co
    co.location = pos
    if look is None:
        co.rotation_euler = (math.radians(90), 0, 0)
        cd.shift_y = ((fy - pos[2]) / -pos[1]) / (2 * math.tan(math.radians(fov) / 2))
    else:
        look_at(co, look)
        if fstop:
            cd.dof.use_dof = True
            cd.dof.focus_distance = (Vector(look) - Vector(pos)).length
            cd.dof.aperture_fstop = fstop
    return co


def proj_box(objs, co, step=5):
    from bpy_extras.object_utils import world_to_camera_view
    bpy.context.view_layer.update()
    xs, ys = [], []
    for o in objs:
        if o.hide_render or o.type != 'MESH':
            continue
        for v in verts_world(o, step):
            p = world_to_camera_view(sc, co, Vector(v))
            xs.append(p.x)
            ys.append(p.y)
    return min(xs), max(xs), min(ys), max(ys)


def verts_world(o, step=1):
    import numpy as np
    c = np.empty(len(o.data.vertices) * 3)
    o.data.vertices.foreach_get('co', c)
    c = c.reshape(-1, 3)[::step]
    M = np.array(o.matrix_world)
    return (c @ M[:3, :3].T + M[:3, 3]).tolist()


def auto_frame(objs, co, fill_w=0.8, fill_h=0.8, cx=0.5, cy=0.5):
    """кут огляду й зсув кадру: виріб займає fill_w ширини (або fill_h висоти) і стоїть у (cx, cy)"""
    cd = co.data
    aspect = sc.render.resolution_x / sc.render.resolution_y
    for _ in range(4):
        x0, x1, y0, y1 = proj_box(objs, co)
        k = max((x1 - x0) / fill_w, (y1 - y0) / fill_h)
        cd.angle_y = 2 * math.atan(math.tan(cd.angle_y / 2) * k)
        cd.shift_x *= 1 / k
        cd.shift_y *= 1 / k
        x0, x1, y0, y1 = proj_box(objs, co)
        cd.shift_x += ((x0 + x1) / 2 - cx) * aspect
        cd.shift_y += ((y0 + y1) / 2 - cy)
    return proj_box(objs, co)


def rot_pt(p, yaw):
    return tuple(Matrix.Rotation(math.radians(yaw), 3, 'Z') @ Vector(p))


def dims_points(co, pts3d, path):
    """точки розмірів у пікселях кадру → JSON (розміри домальовує ks_dims.py, як dims_overlay сайту)"""
    from bpy_extras.object_utils import world_to_camera_view
    bpy.context.view_layer.update()
    W_, H_ = sc.render.resolution_x, sc.render.resolution_y
    out = {}
    for k, p in pts3d.items():
        c = world_to_camera_view(sc, co, Vector(p))
        out[k] = [c.x * W_, (1 - c.y) * H_]
    json.dump(out, open(path, 'w'), indent=1)


def shop_view(kind):
    shop_setup()
    hide_ground = ('Лопать', 'Ребро кілка')        # частина кілка в ґрунті: у студії не показуємо
    if kind == 'hero':
        prod = import_product('studio', yaw=-37)
        for o in prod:
            if o.name.startswith(hide_ground):
                o.hide_render = True
        co = shop_cam((0, -2.8, 1.2), fov=30, fy=0.42)
        auto_frame(prod, co, fill_w=0.80, fill_h=0.70, cx=0.5, cy=0.45)
    elif kind == 'dims':
        yaw = -37
        prod = import_product('studio', yaw=yaw)
        for o in prod:
            if o.name.startswith(hide_ground):
                o.hide_render = True
        co = shop_cam((0, -2.8, 1.2), fov=30, fy=0.42)
        auto_frame(prod, co, fill_w=0.66, fill_h=0.60, cx=0.57, cy=0.45)
        # розміри: висота над ґрунтом 805 (верх стрижня) і ⌀400 решітки — над решіткою, по діаметру, перпендикулярному до погляду
        pts = json.load(open(os.path.join(D, 'studio_pts.json')))
        C = Vector(rot_pt(pts['grate'], yaw))
        v = C - co.location
        dvec = Vector((v.y, -v.x, 0)).normalized()
        if dvec.x < 0:
            dvec = -dvec
        x0, x1, _, _ = proj_box(prod, co)
        P = {'top': (0, 0, 0.805), 'bot': (-0.07, 0, 0.0),
             'g0': tuple(C - dvec * 0.2), 'g1': tuple(C + dvec * 0.2),
             'g0u': tuple(C - dvec * 0.2 + Vector((0, 0, 0.16))), 'g1u': tuple(C + dvec * 0.2 + Vector((0, 0, 0.16)))}
        dims_points(co, P, OUT[:-4] + '_dims.json')
    elif kind == 'detail':
        yaw = 8
        prod = import_product('studio', yaw=yaw)
        for o in prod:
            if o.name.startswith(hide_ground):
                o.hide_render = True
        a = math.radians(-25 + yaw)
        ux, uy = math.cos(a), math.sin(a)
        tgt = Vector((-0.12 * ux, -0.12 * uy, 0.318))
        nrm = Vector((-uy, ux, 0.0))
        if nrm.y > 0:
            nrm = -nrm
        tgt = Vector((-0.16 * ux, -0.16 * uy, 0.315))
        rot = Matrix.Rotation(math.radians(-28), 3, 'Z')
        cpos = tgt + rot @ (nrm * 0.95) + Vector((0, 0, 0.34))
        shop_cam(tuple(cpos), fov=28, look=tuple(tgt + Vector((0.0, 0.0, -0.03))), fstop=5.0)
    elif kind == 'hook':
        yaw = -35                                     # пластина гака — до камери, за кадром стіна
        prod = import_product('studio', yaw=yaw)
        for o in prod:
            if o.name.startswith(hide_ground):
                o.hide_render = True
        pts = json.load(open(os.path.join(D, 'studio_pts.json')))
        hp = Vector(rot_pt(pts['hook'], yaw))
        n = Vector(rot_pt(pts['hook_normal'], yaw))
        kettle(tuple(hp), tuple(n))
        if n.y > 0:
            n = -n
        rot = Matrix.Rotation(math.radians(24), 3, 'Z')
        tgt = hp + Vector((0.0, 0.0, -0.08))
        cpos = tgt + rot @ (n * 1.45) + Vector((0, 0, 0.22))
        shop_cam(tuple(cpos), fov=30, look=tuple(tgt), fstop=6.3)
    elif kind == 'kit':
        prod = import_product('kit')
        groups = {
            'bar': [o for o in prod if o.name.startswith('Стрижень')],
            'stake': [o for o in prod if o.name.startswith(('Лопать', 'Ребро кілка', 'Педаль', 'Гільза', 'Косинка'))],
            'hook': [o for o in prod if o.name.startswith(('Втулка гака', 'Гак'))],
        }
        used = set(o.name for g in groups.values() for o in g)
        groups['grate'] = [o for o in prod if o.name not in used]
        # розкладка «стовпчиками» під вертикальний кадр: (поворот навколо Z, °; центр групи x, y)
        place = {'bar': (90, -0.43, 0.0), 'grate': (90, -0.13, 0.0), 'hook': (90, 0.25, 0.27), 'stake': (90, 0.25, -0.24)}
        for k, objs in groups.items():
            ang, tx, ty = place[k]
            vs = [Vector(v) for o in objs for v in verts_world(o, 3)]
            c = Vector(((min(v.x for v in vs) + max(v.x for v in vs)) / 2, (min(v.y for v in vs) + max(v.y for v in vs)) / 2, 0))
            M = Matrix.Translation(Vector((tx, ty, 0))) @ Matrix.Rotation(math.radians(ang), 4, 'Z') @ Matrix.Translation(-c)
            for o in objs:
                o.data.transform(M)
        fix_wood(prod)
        co = shop_cam((0.0, -1.55, 2.55), fov=30, look=(0.0, 0.02, 0.0))
        auto_frame(prod, co, fill_w=0.84, fill_h=0.80, cx=0.5, cy=0.46)


# ───────────────────────── збирання сцени
if SHOP:
    shop_view(VIEW[5:])
elif OUTDOOR:
    pts = json.load(open(os.path.join(D, 'hero_pts.json')))
    prod = import_product('hero')
    hook = pts['hook']
    gr = pts['grate']
    hx, hy = hook[0], hook[1]
    F = (gr[0] * 0.62 + hx * 0.38, gr[1] * 0.6 + hy * 0.4 - 0.01)
    outdoor(F)
    kettle(hook, pts['hook_normal'])
    skillet((gr[0] + 0.01, gr[1] - 0.005, gr[2] + 0.0005), math.radians(-25))
    if VIEW == 'hero':
        res(1800, 1200)
        cpos = Vector((0.92, -1.10, 0.50))
        camera(tuple(cpos), (0.0, -0.10, 0.43), lens=31, fstop=5.6)
        bounce(cpos, (0.0, -0.1, 0.45))
    elif VIEW == 'fire':                                   # те саме, вертикальний кадр 3:4 для магазину
        res(1200, 1600)
        cpos = Vector((0.92, -1.10, 0.50))
        camera(tuple(cpos), (0.0, -0.10, 0.41), lens=38, fstop=5.6)
        bounce(cpos, (0.0, -0.1, 0.45))
    elif VIEW == 'handle':
        res(1600, 1067)
        # ручка модуля решітки: в моделі на −x від осі, повернута разом із модулем
        a = math.radians(pts['phi_g'])
        ux, uy = math.cos(a), math.sin(a)                  # напрям важеля в плані
        tgt = Vector((-0.10 * ux, -0.10 * uy, 0.305))
        nrm = Vector((-uy, ux, 0.0))                        # нормаль пластини ручки
        if nrm.y > 0:
            nrm = -nrm
        rot = Matrix.Rotation(math.radians(-24), 3, 'Z')
        cpos = tgt + rot @ (nrm * 0.66) + Vector((0, 0, 0.16))
        camera(tuple(cpos), tuple(tgt + Vector((0.0, 0, -0.012))), lens=50, fstop=3.5)
        bounce(cpos, tgt)
    elif VIEW == 'hook':
        res(1600, 1067)
        hp = Vector(hook)
        n = Vector(pts['hook_normal'])
        if n.y > 0:
            n = -n
        rot = Matrix.Rotation(math.radians(38), 3, 'Z')
        cpos = hp + rot @ (n * 0.66) + Vector((0.0, 0.0, -0.06))
        camera(tuple(cpos), tuple(hp + Vector((0.0, 0.0, -0.10))), lens=40, fstop=3.5)
        bounce(cpos, hp + Vector((0, 0, -0.1)))
elif VIEW == 'studio':
    prod = import_product('studio')
    for o in prod:
        if o.name.startswith(('Лопать', 'Ребро кілка')):
            o.hide_render = True
    area = studio(0.0)
    area('Ключове', (-1.4, -2.0, 2.1), (0.0, 0.0, 0.4), 1.6, 1.2, 140)
    side = [area('Контур лівий', (-1.9, 1.3, 1.2), (0, 0, 0.45), 0.4, 2.0, 110, (0.95, 0.97, 1.0)),
            area('Контур правий', (1.9, 1.0, 1.3), (0, 0, 0.45), 0.4, 2.0, 120, (1.0, 0.98, 0.95)),
            area('Заповнення', (1.8, -2.2, 0.7), (0, 0, 0.4), 1.5, 1.0, 35)]
    area('Верх', (0.3, -0.4, 2.6), (0.0, 0.0, 0.3), 2.0, 2.0, 70)
    # контурні й заповнювальне світло — лише на виріб: без довгих смуг тіні на підлозі
    only = bpy.data.collections.new('Лише виріб')
    for o in prod:
        only.objects.link(o)
    for L in side:
        L.light_linking.receiver_collection = only
    res(1500, 1500)
    camera((1.55, -2.05, 1.05), (0.097, -0.098, 0.44), lens=90, fstop=16)
elif VIEW == 'kit':
    prod = import_product('kit')
    area = studio(0.0)
    area('Ключове', (-0.9, -0.7, 2.4), (0.0, 0.0, 0.0), 3.0, 2.4, 230)
    side = [area('Бік', (1.8, -0.6, 1.0), (0, 0, 0), 0.6, 1.6, 70),
            area('Контур', (0.4, 1.9, 1.1), (0, 0, 0), 1.6, 0.4, 70)]
    # бокове й контурне світло — лише на деталі: без смуг тіні й «відбитків» ребер на підлозі
    only = bpy.data.collections.new('Лише виріб')
    for o in prod:
        only.objects.link(o)
    for L in side:
        L.light_linking.receiver_collection = only
    res(1500, 1500)
    camera((0.035, 0.055, 3.0), (0.035, 0.055, 0.0), ortho=1.12)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(D, f'{VIEW}.blend'))
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print('OK', OUT)
