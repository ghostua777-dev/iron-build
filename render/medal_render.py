# Медальниці: фотореалістичний рендер у Blender Cycles — сталева пластина 2 мм у фарбі RAL 7026 на стіні.
# Світло: "light":"studio" (на сайті з 06.12.2026: світла стіна, софтбокс ліворуч угорі) або "window" (сонце крізь раму).
# Кадри на малюнок: hero — головне фото під кутом, front — спереду з шириною 450 мм, detail — крупний план;
#   medals — з медалями на стрічках (власник забракував 05.12.2026, на сайт не ставимо).
# Контури — з medal_trace.py (силует із фото власника) або medal_dxf.py (файл різу), ширина 450 мм.
# Запуск: /home/claude/bpyenv/bin/python medal_render.py '{"shapes":"medal_shapes.json","light":"studio","wall":"#d2cac0","key_at":[-1.1,-0.55,2.35],"key":90,"sheen":2.5,"jobs":[{"design":"moi-peremohy","view":"hero"}]}'
import bpy, sys, json, math, os, time, random
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view

HERE = os.path.dirname(os.path.abspath(__file__))
cfg = json.loads(sys.argv[1])
SHAPES = json.load(open(cfg.get('shapes', os.path.join(HERE, 'medal_shapes.json'))))
OUT = cfg.get('out', os.path.join(HERE, 'out_medal')); os.makedirs(OUT, exist_ok=True)
W, H = 1200, 1600
MM = 0.001
ZC = 1.40                                         # висота центру медальниці на стіні, м
PLATE_Y = -0.0016                                 # центр пластини: 0,6 мм від стіни, товщина 2 мм
Y_FRONT, Y_BACK = PLATE_Y - 0.001, PLATE_Y + 0.001

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'
scene.cycles.samples = int(cfg.get('samples', 64))
scene.cycles.use_adaptive_sampling = True; scene.cycles.adaptive_threshold = float(cfg.get('adaptive', 0.02))
scene.cycles.use_denoising = True
for d in ('OPENIMAGEDENOISE', 'OPTIX'):
    try: scene.cycles.denoiser = d; break
    except Exception: pass
scene.cycles.max_bounces = 6; scene.cycles.diffuse_bounces = 3; scene.cycles.glossy_bounces = 3
scene.cycles.caustics_reflective = False; scene.cycles.caustics_refractive = False
scene.cycles.blur_glossy = 0.5; scene.cycles.sample_clamp_indirect = 6.0
scene.render.resolution_x, scene.render.resolution_y = W, H
scene.render.resolution_percentage = int(cfg.get('percent', 100))
scene.render.image_settings.file_format = 'PNG'; scene.render.image_settings.color_mode = 'RGB'
try: scene.view_settings.view_transform = 'AgX'; scene.view_settings.look = 'AgX - Medium High Contrast'
except Exception as e: print('view', e)
scene.view_settings.exposure = float(cfg.get('exposure', -0.6))


def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def setp(p, **kw):
    for k, v in kw.items():
        k = k.replace('_', ' ')
        if k in p.inputs: p.inputs[k].default_value = v


world = bpy.data.worlds.new('room'); scene.world = world; world.use_nodes = True
bg = world.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (*srgb('#a99886'), 1)
bg.inputs['Strength'].default_value = float(cfg.get('world', 0.35))

# ---------- стіна: тепла штукатурка, як у студії інших виробів ----------
def mat_wall():
    m = bpy.data.materials.new('wall'); m.use_nodes = True; nt = m.node_tree; p = nt.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*srgb(cfg.get('wall', '#9b8b7b')), 1); p.inputs['Roughness'].default_value = 0.93
    setp(p, Specular_IOR_Level=0.2)
    tc = nt.nodes.new('ShaderNodeTexCoord'); nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 180.0
    nz.inputs['Detail'].default_value = 8.0; bm = nt.nodes.new('ShaderNodeBump'); bm.inputs['Strength'].default_value = 0.06; bm.inputs['Distance'].default_value = 0.0008
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector']); nt.links.new(nz.outputs['Fac'], bm.inputs['Height']); nt.links.new(bm.outputs['Normal'], p.inputs['Normal'])
    return m
bpy.ops.mesh.primitive_plane_add(size=1); wall = bpy.context.object; wall.name = 'wall'
wall.scale = (6, 4, 1); wall.rotation_euler = (math.radians(90), 0, 0); wall.location = (0, 0, 2.0)
wall.data.materials.append(mat_wall())
bpy.ops.mesh.primitive_plane_add(size=1); floor = bpy.context.object; floor.name = 'floor'
floor.scale = (6, 6, 1); floor.location = (0, -3, 0)
fm = bpy.data.materials.new('floor'); fm.use_nodes = True; fm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*srgb('#7d6f62'), 1)
fm.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.8; floor.data.materials.append(fm)

# ---------- фарба RAL 7026 (порошкова, напівматова, з дрібною «шагренню») ----------
def mat_paint():
    m = bpy.data.materials.new('paint'); m.use_nodes = True; nt = m.node_tree; p = nt.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*srgb(cfg.get('paint', '#374345')), 1); p.inputs['Roughness'].default_value = float(cfg.get('paint_rough', 0.42))
    setp(p, Coat_Weight=0.25, Coat_Roughness=0.3, Specular_IOR_Level=0.5)
    tc = nt.nodes.new('ShaderNodeTexCoord'); nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 700.0
    nz.inputs['Detail'].default_value = 4.0; bm = nt.nodes.new('ShaderNodeBump'); bm.inputs['Strength'].default_value = 0.10; bm.inputs['Distance'].default_value = 0.00012
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector']); nt.links.new(nz.outputs['Fac'], bm.inputs['Height']); nt.links.new(bm.outputs['Normal'], p.inputs['Normal'])
    return m
PAINT = mat_paint()

# ---------- світло ----------
#   window — вікно ліворуч угорі (сонце крізь раму) + м'яке заповнення (кадри front/detail, як у інших виробів);
#   studio — великий м'який софтбокс ліворуч угорі під гострим кутом до стіни: рівний градієнт на стіні,
#            чітка тінь від контуру, видно товщину 2 мм; без тіней від рами (головне фото)
LIGHT = cfg.get('light', 'window')
SUN_DIR = Vector(cfg.get('sun_dir', (0.55, 0.62, -0.56))).normalized()       # куди світить: праворуч, у стіну, донизу
def box(name, size, loc, rot):
    bpy.ops.mesh.primitive_cube_add(size=1); o = bpy.context.object; o.name = name; o.scale = size; o.location = loc; o.rotation_euler = rot
    o.visible_camera = False; o.visible_glossy = False; o.visible_diffuse = False; o.visible_transmission = False
    return o
def window_frame(center, w=1.5, h=1.9, bar=0.07, out=3.0):
    rot = SUN_DIR.to_track_quat('-Z', 'Y').to_euler()
    q = rot.to_quaternion(); ex = q @ Vector((1, 0, 0)); ey = q @ Vector((0, 1, 0))
    parts = [((w + 2 * out, out, 0.02), ey * (h / 2 + out / 2)), ((w + 2 * out, out, 0.02), ey * -(h / 2 + out / 2)),
             ((out, h, 0.02), ex * (w / 2 + out / 2)), ((out, h, 0.02), ex * -(w / 2 + out / 2)),
             ((bar, h, 0.02), ex * 0.0), ((w, bar, 0.02), ey * 0.12)]
    for i, (sz, off) in enumerate(parts):
        o = box('frame%d' % i, sz, Vector(center) + off, rot); o.data.materials.append(fm)
def area(name, loc, target, size, power, color=(1, 1, 1), size_y=None):
    l = bpy.data.lights.new(name, 'AREA'); l.energy = power; l.color = color
    if size_y: l.shape = 'RECTANGLE'; l.size = size; l.size_y = size_y
    else: l.size = size
    o = bpy.data.objects.new(name, l); scene.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o
if LIGHT == 'window':
    sun_d = bpy.data.lights.new('sun', 'SUN'); sun_d.energy = float(cfg.get('sun', 3.2)); sun_d.angle = math.radians(float(cfg.get('sun_angle', 2.2)))
    sun_d.color = (1.0, 0.95, 0.88)
    sun = bpy.data.objects.new('sun', sun_d); scene.collection.objects.link(sun)
    sun.rotation_euler = SUN_DIR.to_track_quat('-Z', 'Y').to_euler()
    window_frame(Vector(cfg.get('window_at', (-0.95, -1.05, 2.45))))
    area('fill', (1.6, -2.2, 1.7), (0, 0, ZC), 2.2, float(cfg.get('fill', 90)), (0.93, 0.96, 1.0))
else:
    ka = cfg.get('key_at', (-1.45, -0.95, ZC + 0.55)); kt = cfg.get('key_to', (0.05, 0.0, ZC - 0.05))
    ks = cfg.get('key_size', (0.8, 1.3))
    area('key', ka, kt, ks[0], float(cfg.get('key', 60)), (1.0, 0.96, 0.9), ks[1])
    area('fill', cfg.get('fill_at', (1.5, -2.3, ZC + 0.3)), (0, 0, ZC), 2.0, float(cfg.get('fill', 22)), (0.92, 0.95, 1.0))
# світла «картка» позаду камери: видно лише у відблисках металу (медалі), стіну не підсвічує
def reflector():
    bpy.ops.mesh.primitive_plane_add(size=1); o = bpy.context.object; o.name = 'reflector'
    o.scale = (1.9, 1.3, 1); o.location = (-0.30, -2.9, ZC - 0.30); o.rotation_euler = (math.radians(-90), 0, 0)
    m = bpy.data.materials.new('refl'); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != 'OUTPUT_MATERIAL': nt.nodes.remove(n)
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (1.0, 0.96, 0.9, 1)
    # градієнт по картці: пласкі грані медалей відбивають перехід світла, а не рівну пляму
    tc = nt.nodes.new('ShaderNodeTexCoord'); gr = nt.nodes.new('ShaderNodeTexGradient'); gr.gradient_type = 'LINEAR'
    sx = nt.nodes.new('ShaderNodeSeparateXYZ'); mx = nt.nodes.new('ShaderNodeMath'); mx.operation = 'MULTIPLY_ADD'
    mx.inputs[1].default_value = 0.55; nt.links.new(tc.outputs['Generated'], sx.inputs['Vector'])
    nt.links.new(sx.outputs['Y'], mx.inputs[0]); nt.links.new(sx.outputs['X'], mx.inputs[2])
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = 0.0; mr.inputs['From Max'].default_value = 1.55
    mr.inputs['To Min'].default_value = 0.05; mr.inputs['To Max'].default_value = float(cfg.get('reflector', 3.2))
    nt.links.new(mx.outputs['Value'], mr.inputs['Value']); nt.links.new(mr.outputs['Result'], em.inputs['Strength'])
    global REFL_MR; REFL_MR = mr
    nt.links.new(em.outputs['Emission'], nt.nodes['Material Output'].inputs['Surface'])
    o.data.materials.append(m)
    o.visible_camera = False; o.visible_diffuse = False; o.visible_shadow = False; o.visible_transmission = False; o.visible_glossy = True
    return o
REFL = reflector()

# ---------- медальниця з контурів ----------
BEVEL = float(cfg.get('bevel', 0.35)) * MM
def build(design):
    sh = SHAPES[design]
    cu = bpy.data.curves.new('medal_' + design, 'CURVE'); cu.dimensions = '2D'; cu.fill_mode = 'BOTH'
    cu.extrude = 0.001 - BEVEL                    # товщина 2 мм разом із фаскою
    cu.bevel_depth = BEVEL; cu.bevel_resolution = 3
    cu.offset = -BEVEL                            # заокруглення всередину контуру: розміри різу точні
    for poly in sh['polys']:
        sp = cu.splines.new('POLY'); sp.points.add(len(poly) - 1)
        for i, (x, y) in enumerate(poly): sp.points[i].co = (x * MM, y * MM, 0, 1)
        sp.use_cyclic_u = True
    o = bpy.data.objects.new('medal_' + design, cu); scene.collection.objects.link(o)
    o.rotation_euler = (math.radians(90), 0, 0); o.location = (0, PLATE_Y, ZC)
    o.data.materials.append(PAINT)
    return o, sh

# ---------- медалі на стрічках (умовні; лише для кадру medals) ----------
def metal(name, base, rough):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; p = nt.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*base, 1); p.inputs['Metallic'].default_value = 1.0
    tc = nt.nodes.new('ShaderNodeTexCoord'); nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 300.0
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value = rough * 0.8; mr.inputs['To Max'].default_value = rough * 1.25
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector']); nt.links.new(nz.outputs['Fac'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], p.inputs['Roughness'])
    return m
METALS = {  # поле медалі матове (піскоструй), рельєф і бортик — поліровані
    'gold':   (metal('gold_f', (1.0, 0.70, 0.30), 0.34), metal('gold_p', (1.0, 0.74, 0.34), 0.16)),
    'silver': (metal('silver_f', (0.90, 0.90, 0.88), 0.32), metal('silver_p', (0.94, 0.94, 0.92), 0.14)),
    'bronze': (metal('bronze_f', (0.74, 0.42, 0.24), 0.38), metal('bronze_p', (0.80, 0.48, 0.28), 0.2)),
}
RIBBONS = [   # смуги поперек стрічки: (межа, колір). Без помаранчево-чорних поєднань (схожі на «георгіївську») і без прапорів
    [(0.5, '#1d5fc4'), (1.0, '#ffd200')],                       # синьо-жовта
    [(0.08, '#f3efe6'), (0.92, '#c4122f'), (1.0, '#f3efe6')],   # червона з білими краями
    [(0.08, '#f3efe6'), (0.92, '#d6336c'), (1.0, '#f3efe6')],   # малинова з білими краями
    [(0.08, '#f3efe6'), (0.92, '#0b7a3e'), (1.0, '#f3efe6')],   # зелена з білими краями
    [(0.1, '#ffd200'), (0.9, '#1d4fa8'), (1.0, '#ffd200')],     # синя з жовтими краями
    [(0.08, '#ece6f2'), (0.92, '#5b2c83'), (1.0, '#ece6f2')],   # фіолетова з білими краями
    [(0.42, '#38a1db'), (0.58, '#ffd400'), (1.0, '#38a1db')],   # блакитна з жовтою смужкою
    [(0.08, '#f3efe6'), (0.92, '#12a4b6'), (1.0, '#f3efe6')],   # бірюзова з білими краями
]
def mat_ribbon(i):
    bands = RIBBONS[i % len(RIBBONS)]
    m = bpy.data.materials.new('ribbon%d' % i); m.use_nodes = True; nt = m.node_tree; p = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    cr = nt.nodes.new('ShaderNodeValToRGB'); cr.color_ramp.interpolation = 'CONSTANT'
    els = cr.color_ramp.elements
    els[0].position = 0.0; els[0].color = (*srgb(bands[0][1]), 1)
    if len(bands) > 1: els[1].position = bands[0][0]; els[1].color = (*srgb(bands[1][1]), 1)
    else: els[1].color = (*srgb(bands[0][1]), 1)
    for j in range(1, len(bands) - 1):
        e = els.new(bands[j][0]); e.color = (*srgb(bands[j + 1][1]), 1)
    nt.links.new(tc.outputs['UV'], sep.inputs['Vector']); nt.links.new(sep.outputs['X'], cr.inputs['Fac'])
    nt.links.new(cr.outputs['Color'], p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.42
    setp(p, Sheen_Weight=0.6, Sheen_Roughness=0.35, Specular_IOR_Level=0.45)
    # дрібний рубчик тканини поперек стрічки
    wv = nt.nodes.new('ShaderNodeTexWave'); wv.wave_type = 'BANDS'; wv.bands_direction = 'Y'
    wv.inputs['Scale'].default_value = 900.0; bm = nt.nodes.new('ShaderNodeBump'); bm.inputs['Strength'].default_value = 0.12
    bm.inputs['Distance'].default_value = 0.0001
    nt.links.new(tc.outputs['UV'], wv.inputs['Vector']); nt.links.new(wv.outputs['Fac'], bm.inputs['Height']); nt.links.new(bm.outputs['Normal'], p.inputs['Normal'])
    return m

def link(o, parent=None, mat=None):
    scene.collection.objects.link(o)
    if mat: o.data.materials.append(mat)
    if parent: o.parent = parent
    return o

def curve2d(name, loops, extrude, bevel, mat, parent):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '2D'; cu.fill_mode = 'BOTH'
    cu.extrude = max(extrude - bevel, 0.00005); cu.bevel_depth = bevel; cu.bevel_resolution = 3; cu.offset = -bevel
    for pts in loops:
        sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
        for i, (x, y) in enumerate(pts): sp.points[i].co = (x, y, 0, 1)
        sp.use_cyclic_u = True
    o = bpy.data.objects.new(name, cu); o.rotation_euler = (math.radians(90), 0, 0)
    return link(o, parent, mat)

def rrect(cx, cy, w, h, r, n=8):
    pts = []
    for (qx, qy, a0) in ((cx + w / 2 - r, cy + h / 2 - r, 0), (cx - w / 2 + r, cy + h / 2 - r, 90),
                         (cx - w / 2 + r, cy - h / 2 + r, 180), (cx + w / 2 - r, cy - h / 2 + r, 270)):
        for j in range(n + 1):
            a = math.radians(a0 + 90 * j / n); pts.append((qx + r * math.cos(a), qy + r * math.sin(a)))
    return pts

def medal_obj(name, kind, R, t, metal_name, label, eye_w):
    """Медаль у власній системі: центр (0,0,0), лице — до −Y. Повертає (порожній батько, висота вушка над центром)."""
    mf, mp = METALS[metal_name]
    root = bpy.data.objects.new(name, None); scene.collection.objects.link(root)
    if kind in ('disc', 'disc2'):
        bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=R, depth=t)
        body = bpy.context.object; body.name = name + '_body'; body.rotation_euler = (math.radians(90), 0, 0)
        bev = body.modifiers.new('b', 'BEVEL'); bev.width = 0.0005; bev.segments = 3; bev.limit_method = 'ANGLE'
        body.data.materials.append(mf); body.parent = root
        for s in body.data.polygons: s.use_smooth = True
        bpy.ops.mesh.primitive_torus_add(major_radius=R - 0.0021, minor_radius=0.0011, major_segments=128, minor_segments=16)
        rim = bpy.context.object; rim.name = name + '_rim'; rim.scale = (1, 1, 0.55)
        rim.rotation_euler = (math.radians(90), 0, 0); rim.location = (0, -t / 2, 0); rim.data.materials.append(mp); rim.parent = root
        for s in rim.data.polygons: s.use_smooth = True
        top = R
        if kind == 'disc2':                               # другий бортик усередині
            bpy.ops.mesh.primitive_torus_add(major_radius=R * 0.64, minor_radius=0.0008, major_segments=128, minor_segments=12)
            r2 = bpy.context.object; r2.name = name + '_ring'; r2.scale = (1, 1, 0.55)
            r2.rotation_euler = (math.radians(90), 0, 0); r2.location = (0, -t / 2, 0); r2.data.materials.append(mp); r2.parent = root
            for s_ in r2.data.polygons: s_.use_smooth = True
    else:                                                 # гранована зірка: 10 граней від центру
        import bmesh
        bmm = bmesh.new(); n = 5
        out = [((R if j % 2 == 0 else R * 0.5) * math.cos(math.pi / 2 + math.pi * j / n),
                (R if j % 2 == 0 else R * 0.5) * math.sin(math.pi / 2 + math.pi * j / n)) for j in range(2 * n)]
        apex = bmm.verts.new((0, 0, t / 2 + 0.0055))
        tv = [bmm.verts.new((x, y, t / 2)) for x, y in out]; bv = [bmm.verts.new((x, y, -t / 2)) for x, y in out]
        N = len(out)
        for j in range(N):
            bmm.faces.new((apex, tv[j], tv[(j + 1) % N])); bmm.faces.new((tv[(j + 1) % N], bv[(j + 1) % N], bv[j], tv[j]))
        bmm.faces.new(list(reversed(bv)))
        bmesh.ops.recalc_face_normals(bmm, faces=bmm.faces)
        me = bpy.data.meshes.new(name + '_body'); bmm.to_mesh(me); bmm.free()
        body = bpy.data.objects.new(name + '_body', me); body.rotation_euler = (math.radians(90), 0, 0)
        link(body, root, mp)
        bev = body.modifiers.new('b', 'BEVEL'); bev.width = 0.00035; bev.segments = 2; bev.limit_method = 'ANGLE'; bev.angle_limit = math.radians(12)
        top = R
    if label:
        fc = bpy.data.curves.new(name + '_txt', 'FONT'); fc.body = label; fc.align_x = 'CENTER'; fc.align_y = 'CENTER'
        fc.size = R * (0.52 if len(label) <= 3 else 0.36 if len(label) <= 4 else 0.3)
        fc.extrude = 0.00028; fc.bevel_depth = 0.00012; fc.bevel_resolution = 2
        tx = bpy.data.objects.new(name + '_txt', fc); tx.rotation_euler = (math.radians(90), 0, 0)
        tx.location = (0, -t / 2 - 0.0004, -R * 0.04)
        link(tx, root, mp)
    # вушко: прямокутна рамка над медаллю, крізь неї протягнута стрічка
    ew, eh, bar = eye_w + 0.005, 0.008, 0.0021
    z0 = top - 0.0016
    ey = curve2d(name + '_eye', [rrect(0, z0 + eh / 2, ew, eh, 0.0022), list(reversed(rrect(0, z0 + eh / 2, ew - 2 * bar, eh - 2 * bar, 0.0008)))],
                 0.0012, 0.0004, mp, root)
    return root, z0 + eh - bar / 2                  # центр верхньої планки вушка

def ribbon_obj(name, samples, width, mat):
    """samples: [(точка, кут повороту навколо Z)] уздовж стрічки; ширина — масив або число."""
    M = 6; verts, faces, uvs = [], [], []
    s = [0.0]
    for i in range(1, len(samples)): s.append(s[-1] + (samples[i][0] - samples[i - 1][0]).length)
    N = len(samples)
    for i, (P, phi) in enumerate(samples):
        T = (samples[min(i + 1, N - 1)][0] - samples[max(i - 1, 0)][0]).normalized()
        A0 = Vector((math.cos(phi), math.sin(phi), 0.0)); A = (A0 - T * A0.dot(T)).normalized(); Nn = A.cross(T).normalized()
        w = width[i] if isinstance(width, list) else width
        for j in range(M + 1):
            u = j / M; verts.append(P + A * ((u - 0.5) * w) - Nn * (0.00035 * (1 - (2 * u - 1) ** 2)))
            uvs.append((u, s[i] / s[-1]))
    for i in range(N - 1):
        for j in range(M):
            a = i * (M + 1) + j; faces.append((a, a + 1, a + M + 2, a + M + 1))
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], faces); me.update()
    uv = me.uv_layers.new(name='UVMap')
    for poly in me.polygons:
        poly.use_smooth = True
        for li in poly.loop_indices: uv.data[li].uv = uvs[me.loops[li].vertex_index]
    o = bpy.data.objects.new(name, me); link(o, None, mat)
    sol = o.modifiers.new('t', 'SOLIDIFY'); sol.thickness = 0.00035; sol.offset = 0.0
    return o

def smooth01(x):
    x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)

# розкладка: (колонка, рівень планки, місце на планці 0…1); колонки — групи планок за x, рівні — згори вниз
LAYOUT = [(0, 0, 0.0), (0, 2, 1.0), (1, 1, 0.6), (2, 0, 0.0), (2, 2, 1.0), (3, 1, 0.0), (3, 0, 1.0)]   # дві стрічки в колонці — по краях, без перекриття
MEDALS = [  # (форма, радіус мм, метал, напис)
    ('disc', 36, 'gold', '42.195'), ('disc2', 31, 'silver', '21.1'), ('star', 38, 'gold', ''), ('disc', 33, 'bronze', '10K'),
    ('disc2', 32, 'silver', '5K'), ('disc2', 38, 'gold', '42.195'), ('disc', 30, 'bronze', '1')]
DROPS = [150, 245, 190, 280, 160, 225, 262]       # мм: центр медалі нижче нижнього краю пластини
SKIP = {'star'}                                   # зірку з кадру прибрали на прохання власника (05.12.2026)

def build_medals(design, sh):
    rnd = random.Random(design)
    pal = rnd.sample(range(len(RIBBONS)), len(RIBBONS))
    bars = sh.get('bars', [])
    if not bars: return [], None
    # колонки: планки, що перекриваються по x
    cols = []
    for b in sorted(bars, key=lambda b: b['x0']):
        for c in cols:
            if b['x0'] < c['x1'] - 10 and b['x1'] > c['x0'] + 10:
                c['bars'].append(b); c['x0'] = min(c['x0'], b['x0']); c['x1'] = max(c['x1'], b['x1']); break
        else: cols.append({'x0': b['x0'], 'x1': b['x1'], 'bars': [b]})
    cols.sort(key=lambda c: c['x0'])
    # не всі планки знайдено: колонки йдуть з рівним кроком — бракує крайньої, зсуваємо сусідню на крок
    while 1 < len(cols) < 4:
        pitch = (cols[-1]['x0'] - cols[0]['x0']) / (len(cols) - 1)
        edge = cols[-1] if cols[-1]['x1'] < 150 else cols[0] if cols[0]['x0'] > -150 else None
        if edge is None: break
        dx = pitch if edge is cols[-1] else -pitch
        cols.append({'x0': edge['x0'] + dx, 'x1': edge['x1'] + dx, 'bars': [{'x0': b['x0'] + dx, 'x1': b['x1'] + dx, 'y': b['y']} for b in edge['bars']]})
        cols.sort(key=lambda c: c['x0'])
    for c in cols: c['bars'].sort(key=lambda b: -b['y'])
    bottom = min(y for p in sh['polys'] for _, y in p)          # нижній край пластини, мм
    items = []
    for k, (ci, lvl, pos) in enumerate(LAYOUT):
        if ci >= len(cols): continue
        bl = cols[ci]['bars']; b = bl[min(lvl, len(bl) - 1)]
        L = b['x1'] - b['x0']; w = min(30.0, 0.4 * L)
        x = b['x0'] + w / 2 + 2 + pos * (L - w - 4)
        kind, R, met, label = MEDALS[k % len(MEDALS)]
        items.append(dict(k=k, x=x, ztop=b['y'], w=w, kind=kind, R=R, metal=met, label=label,
                          zc=bottom - DROPS[k % len(DROPS)], dx=rnd.uniform(-3.0, 3.0), phi=math.radians(rnd.uniform(-6, 6))))
    items = [it for it in items if it['kind'] not in SKIP]     # після жеребкування: решта медалей не зсувається
    # шари (знизу вгору): медаль стоїть попереду всіх нижчих медалей, які перекриває,
    # і всіх стрічок, що проходять за нею до нижчих медалей (стрічка біля своєї медалі виходить уперед)
    for it in sorted(items, key=lambda d: d['zc']):
        it['layer'] = 0; mx = it['x'] + it['dx']
        for o in items:
            if o is it or 'layer' not in o: continue
            hit_medal = math.hypot(o['x'] + o['dx'] - mx, o['zc'] - it['zc']) < o['R'] + it['R'] + 3
            hit_ribbon = abs(o['x'] + o['dx'] / 2 - mx) < it['R'] + o['w'] / 2 + 3
            if hit_medal or hit_ribbon: it['layer'] = max(it['layer'], o['layer'] + 1)
    print('layers', design, [(it['k'], it['layer']) for it in items], flush=True)
    objs = []
    y_rf = Y_FRONT - 0.0003 - 0.000175                          # передня гілка стрічки на пластині
    y_rb = Y_BACK + 0.0003                                       # задня гілка між пластиною й стіною
    for it in items:
        t = 0.003; ym = -(0.0036 + t / 2) - it['layer'] * 0.008
        root, z_eye = medal_obj('medal%d' % it['k'], it['kind'], it['R'] * MM, t, it['metal'], it['label'], it['w'] * MM)
        phi = it['phi']; rz = Matrix.Rotation(phi, 4, 'Z')
        zc = ZC + it['zc'] * MM
        C = Vector((it['x'] * MM + it['dx'] * MM, ym, zc))
        root.matrix_world = Matrix.Translation(C) @ rz
        C_tb = C + Vector((0, 0, z_eye))                         # центр верхньої планки вушка
        rf = 0.0006 + 0.0003 + 0.0002                            # стрічка огинає планку вушка
        # ---- точки стрічки ----
        S = []
        x0 = it['x'] * MM; zt = ZC + it['ztop'] * MM; zb = ZC + bottom * MM
        S.append((Vector((x0, y_rb, zt - 0.012)), 0.0)); S.append((Vector((x0, y_rb, zt - 0.004)), 0.0))
        yc, r = (y_rb + y_rf) / 2, (y_rb - y_rf) / 2
        for j in range(1, 17):                                   # перегин через верх планки
            a = math.pi * j / 16
            S.append((Vector((x0, yc + r * math.cos(a), zt - 0.00025 + 0.00062 * math.sin(a))), 0.0))
        end = C_tb + rz @ Vector((0, -rf, 0))
        n = 160
        for j in range(n + 1):
            f = j / n; z = (zt - 0.0006) - f * (zt - 0.0006 - end.z)
            g = smooth01((zb - 0.004 - z) / max(zb - 0.004 - end.z, 1e-6))     # 0 на пластині → 1 біля медалі
            h = smooth01((z - end.z) / 0.09); h = 1 - h                          # підхід до вушка останні 9 см
            x = x0 + (end.x - x0) * g
            y = y_rf + (end.y - y_rf) * max(h, 0) if z < zb else y_rf
            S.append((Vector((x, y, z)), phi * g + 0.05 * g * (1 - g) * 4 * math.sin(2 * math.pi * (zt - z) / 0.17 + it['k'])))
        for j in range(1, 17):                                   # огинає верхню планку вушка
            a = math.pi * j / 16
            S.append((C_tb + rz @ Vector((0, -rf * math.cos(a), -rf * math.sin(a))), phi))
        for j in range(1, 5):
            S.append((C_tb + rz @ Vector((0, rf, 0.0015 * j)), phi))
        objs.append(ribbon_obj('ribbon%d' % it['k'], S, it['w'] * MM, mat_ribbon(pal[it['k'] % len(pal)])))
        objs.append(root); objs += list(root.children)
    lowest = min(it['zc'] - it['R'] for it in items)
    return objs, lowest

# ---------- камера й ракурси ----------
cam_data = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_data); scene.collection.objects.link(cam); scene.camera = cam
cam_data.sensor_fit = 'VERTICAL'; cam_data.sensor_height = 24.0; cam_data.clip_start = 0.02; cam_data.clip_end = 30
def look(loc, target, fov, dof=None):
    cam.location = Vector(loc); d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); cam_data.angle_y = math.radians(fov)
    cam_data.shift_x = cam_data.shift_y = 0.0
    cam_data.dof.use_dof = bool(dof)
    if dof: cam_data.dof.focus_distance = d.length; cam_data.dof.aperture_fstop = dof
def frame_auto(sh, az, el, dist, fill, vpos=0.5, hpos=0.5, dof=None, sheen=0.0):
    """Камера під кутом az (° праворуч від нормалі стіни) і el (° згори) на відстані dist від центру медальниці;
    кут зору й напрям підбираються так, щоб медальниця займала частку fill ширини кадру,
    а центр її рамки був на (hpos, vpos) кадру (vpos — від верху)."""
    a, e = math.radians(az), math.radians(el)
    C = Vector((0.0, PLATE_Y, ZC))
    loc = C + Vector((dist * math.sin(a) * math.cos(e), -dist * math.cos(a) * math.cos(e), dist * math.sin(e)))
    pts = [Vector((x * MM, yy, ZC + y * MM)) for p in sh['polys'] for (x, y) in p[::2] for yy in (Y_FRONT, Y_BACK)]
    target, fov = C.copy(), 20.0
    for _ in range(6):
        look(loc, target, fov, dof)
        bpy.context.view_layer.update()
        cs = [world_to_camera_view(scene, cam, p) for p in pts]
        x0, x1 = min(c.x for c in cs), max(c.x for c in cs)
        y0, y1 = min(c.y for c in cs), max(c.y for c in cs)
        tn = math.tan(math.radians(fov) / 2)
        R3 = cam.matrix_world.to_3x3(); right, up = R3 @ Vector((1, 0, 0)), R3 @ Vector((0, 1, 0))
        D = (target - loc).length
        target = target + right * (((x0 + x1) / 2 - hpos) * 2 * tn * W / H * D) + up * (((y0 + y1) / 2 - (1 - vpos)) * 2 * tn * D)
        fov = math.degrees(2 * math.atan(tn * (x1 - x0) / fill))
    look(loc, target, fov, dof)
    if dof: cam_data.dof.focus_distance = (C - loc).length          # різкість — на центрі медальниці
    if sheen:   # картка-відбивач у дзеркальному напрямку від камери: м'який відблиск на напівматовій фарбі
        p = loc - C; r = Vector((-p.x, p.y, -p.z)).normalized()
        REFL.location = C + r * float(cfg.get('sheen_dist', 1.1)); REFL.scale = (1.1, 0.8, 1)
        REFL.rotation_euler = (C - REFL.location).to_track_quat('Z', 'Y').to_euler()
        REFL_MR.inputs['To Max'].default_value = sheen; REFL_MR.inputs['To Min'].default_value = sheen * 0.05
    bpy.context.view_layer.update()
    print('hero fov %.2f  bbox x %.3f…%.3f  y %.3f…%.3f' % (fov, x0, x1, 1 - y1, 1 - y0), flush=True)

def view(kind, sh, lowest=None, jc=cfg):
    fx, fy = sh['focus']
    if kind == 'hero':     # головне фото: під кутом, медальниця ≈ 88 % ширини кадру, видно товщину й тінь на стіні
        f = jc.get('hero_fstop')
        frame_auto(sh, float(jc.get('hero_az', 26)), float(jc.get('hero_el', 6)), float(jc.get('hero_dist', 1.6)),
                   float(jc.get('hero_fill', 0.88)), float(jc.get('hero_vpos', 0.47)), 0.5, float(f) if f else None,
                   float(jc.get('sheen', 0.0)))
    elif kind == 'medals': # з медалями: увесь «водоспад» стрічок у кадрі, медальниця ≈ 80 % ширини
        top, bot = sh['height'] / 2, lowest
        mid = (top + bot) / 2 * MM
        hf = max((top - bot) + 2 * float(cfg.get('medals_margin', 48)), (450 + 2 * 58) * 4 / 3) * MM
        fov = math.degrees(2 * math.atan(hf / 2 / 2.27))
        look((0.30, -2.25, ZC + mid + 0.12), (0.0, 0.0, ZC + mid - 0.012), fov)
    elif kind == 'front':  # строго спереду: для розміру (під медальницею — розмірна лінія 450 мм)
        if LIGHT == 'studio':
            frame_auto(sh, 0.0, 0.0, 2.2, float(jc.get('front_fill', 0.84)), float(jc.get('front_vpos', 0.45)))
        else:
            look((0.0, -2.6, ZC), (0.0, 0.0, ZC), 17.5)
    elif kind == 'detail': # крупний план малюнка й напису, видно товщину 2 мм і краї різу
        t = (fx * MM, 0.0, ZC + fy * MM)
        look((t[0] - 0.20, -0.36, t[2] + 0.07), t, 30.0, dof=float(cfg.get('fstop', 2.2)))

def dims_overlay(png, sh):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(png).convert('RGB'); d = ImageDraw.Draw(im, 'RGBA'); S = im.size[0] / 1200
    FS = 38 if LIGHT == 'studio' else 34
    fl = ImageFont.truetype(os.path.join(HERE, 'tex', 'manrope-800-latin.ttf'), int(FS * S))
    fc = ImageFont.truetype(os.path.join(HERE, 'tex', 'manrope-800-cyr.ttf'), int(FS * S))
    hw, hh = sh['width'] / 2, sh['height'] / 2
    def pr(x, z):
        c = world_to_camera_view(scene, cam, Vector((x * MM, -0.003, ZC + z * MM))); return (c.x * im.size[0], (1 - c.y) * im.size[1])
    dark = LIGHT == 'studio'                       # на світлій стіні — темні лінії й напис, на теплій сірій — світлі
    col = (52, 58, 60, 255) if dark else (251, 248, 243, 255)
    ext = (52, 58, 60, 150) if dark else (251, 248, 243, 190)
    halo = (236, 231, 224, 120) if dark else (40, 32, 26, 90)
    y = -hh - 34
    a, b = pr(-hw, y), pr(hw, y)
    for x in (-hw, hw): d.line([pr(x, -hh - 6), pr(x, y - 12)], fill=ext, width=max(1, round(1.4 * S)))
    d.line([a, b], fill=col, width=max(1, round(2.2 * S)))
    for p, s in ((a, 1), (b, -1)):
        L, Wd = 15 * S, 5.5 * S; d.polygon([p, (p[0] + s * L, p[1] - Wd), (p[0] + s * L, p[1] + Wd)], fill=col)
    t1, t2 = '450', ' мм'; w1 = d.textlength(t1, font=fl); w2 = d.textlength(t2, font=fc)
    x0 = (a[0] + b[0]) / 2 - (w1 + w2) / 2; y0 = a[1] + 12 * S
    for (tx, font, s) in ((x0, fl, t1), (x0 + w1, fc, t2)):
        d.text((tx, y0), s, font=font, fill=col, stroke_width=round(3 * S), stroke_fill=halo)
    im.save(png)

made, kits = {}, {}
for job in cfg['jobs']:
    t0 = time.time()
    des, kind = job['design'], job['view']
    if des not in made: made[des] = build(des)
    if kind == 'medals' and des not in kits: kits[des] = build_medals(des, made[des][1])
    for k, (o, _) in made.items(): o.hide_render = k != des
    for k, (objs, _) in kits.items():
        for o in objs: o.hide_render = not (k == des and kind == 'medals')
    o, sh = made[des]
    REFL.hide_render = kind not in cfg.get('reflector_views', ['medals']) and not (kind == 'hero' and float(job.get('sheen', cfg.get('sheen', 0))) > 0)
    view(kind, sh, kits[des][1] if kind == 'medals' else None, dict(cfg, **job))
    scene.cycles.samples = int(job.get('samples', cfg.get('samples', 64)))
    out = os.path.join(OUT, job.get('name', f'medal-hanger-ral7026-{des}-{kind}') + '.png')
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    if kind == 'front' and job.get('dims', True): dims_overlay(out, sh)
    print(os.path.basename(out), round(time.time() - t0, 1), 's', flush=True)
