# Медальниці: фотореалістичний рендер у Blender Cycles — сталева пластина 2 мм у фарбі RAL 7026 на стіні,
# денне світло з вікна (тінь від рами на стіні), три кадри на малюнок: загальний, спереду з шириною 450 мм, крупний план.
# Контури — з medal_trace.py (силует із фото власника, ширина 450 мм).
# Запуск: /home/claude/bpyenv/bin/python medal_render.py '{"shapes":"medal_shapes.json","jobs":[{"design":"moi-peremohy","view":"hero"}]}'
import bpy, sys, json, math, os, time
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

HERE = os.path.dirname(os.path.abspath(__file__))
cfg = json.loads(sys.argv[1])
SHAPES = json.load(open(cfg.get('shapes', os.path.join(HERE, 'medal_shapes.json'))))
OUT = cfg.get('out', os.path.join(HERE, 'out_medal')); os.makedirs(OUT, exist_ok=True)
W, H = 1200, 1600
MM = 0.001
ZC = 1.40                                         # висота центру медальниці на стіні, м

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'
scene.cycles.samples = int(cfg.get('samples', 64))
scene.cycles.use_adaptive_sampling = True; scene.cycles.adaptive_threshold = float(cfg.get('adaptive', 0.025))
scene.cycles.use_denoising = True
for d in ('OPENIMAGEDENOISE', 'OPTIX'):
    try: scene.cycles.denoiser = d; break
    except Exception: pass
scene.cycles.max_bounces = 5; scene.cycles.diffuse_bounces = 3; scene.cycles.glossy_bounces = 2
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

world = bpy.data.worlds.new('room'); scene.world = world; world.use_nodes = True
bg = world.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (*srgb('#a99886'), 1)
bg.inputs['Strength'].default_value = float(cfg.get('world', 0.35))

# ---------- стіна: тепла штукатурка, як у студії інших виробів ----------
def mat_wall():
    m = bpy.data.materials.new('wall'); m.use_nodes = True; nt = m.node_tree; p = nt.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*srgb(cfg.get('wall', '#9b8b7b')), 1); p.inputs['Roughness'].default_value = 0.93
    if 'Specular IOR Level' in p.inputs: p.inputs['Specular IOR Level'].default_value = 0.2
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
    p.inputs['Base Color'].default_value = (*srgb(cfg.get('paint', '#374345')), 1); p.inputs['Roughness'].default_value = 0.46
    for k, v in (('Coat Weight', 0.3), ('Coat Roughness', 0.28), ('Specular IOR Level', 0.5)):
        if k in p.inputs: p.inputs[k].default_value = v
    tc = nt.nodes.new('ShaderNodeTexCoord'); nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 900.0
    nz.inputs['Detail'].default_value = 4.0; bm = nt.nodes.new('ShaderNodeBump'); bm.inputs['Strength'].default_value = 0.12; bm.inputs['Distance'].default_value = 0.00015
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector']); nt.links.new(nz.outputs['Fac'], bm.inputs['Height']); nt.links.new(bm.outputs['Normal'], p.inputs['Normal'])
    return m
PAINT = mat_paint()

# ---------- світло: вікно ліворуч угорі (сонце крізь раму) + м'яке заповнення ----------
SUN_DIR = Vector(cfg.get('sun_dir', (0.55, 0.62, -0.56))).normalized()       # куди світить: праворуч, у стіну, донизу
sun_d = bpy.data.lights.new('sun', 'SUN'); sun_d.energy = float(cfg.get('sun', 3.2)); sun_d.angle = math.radians(float(cfg.get('sun_angle', 2.2)))
sun_d.color = (1.0, 0.95, 0.88)
sun = bpy.data.objects.new('sun', sun_d); scene.collection.objects.link(sun)
sun.rotation_euler = SUN_DIR.to_track_quat('-Z', 'Y').to_euler()
# рама вікна між сонцем і стіною: тінь рами й межа світлої плями на стіні
def box(name, size, loc, rot):
    bpy.ops.mesh.primitive_cube_add(size=1); o = bpy.context.object; o.name = name; o.scale = size; o.location = loc; o.rotation_euler = rot
    o.visible_camera = False; o.visible_glossy = False; o.visible_diffuse = False; o.visible_transmission = False
    return o
def window_frame(center, w=1.5, h=1.9, bar=0.07, out=3.0):
    # площина з вікном: чотири смуги навколо отвору + хрестовина; розвернута поперек променя
    rot = SUN_DIR.to_track_quat('-Z', 'Y').to_euler()
    q = rot.to_quaternion(); ex = q @ Vector((1, 0, 0)); ey = q @ Vector((0, 1, 0))
    parts = [((w + 2 * out, out, 0.02), ey * (h / 2 + out / 2)), ((w + 2 * out, out, 0.02), ey * -(h / 2 + out / 2)),
             ((out, h, 0.02), ex * (w / 2 + out / 2)), ((out, h, 0.02), ex * -(w / 2 + out / 2)),
             ((bar, h, 0.02), ex * 0.0), ((w, bar, 0.02), ey * 0.12)]
    for i, (sz, off) in enumerate(parts):
        o = box('frame%d' % i, sz, Vector(center) + off, rot)
        o.data.materials.append(fm)
WC = Vector(cfg.get('window_at', (-0.95, -1.05, 2.45)))
window_frame(WC)
def area(name, loc, target, size, power, color=(1, 1, 1)):
    l = bpy.data.lights.new(name, 'AREA'); l.energy = power; l.size = size; l.color = color
    o = bpy.data.objects.new(name, l); scene.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
fill_power = float(cfg.get('fill', 90))
area('fill', (1.6, -2.2, 1.7), (0, 0, ZC), 2.2, fill_power, (0.93, 0.96, 1.0))

# ---------- медальниця з контурів ----------
def build(design):
    sh = SHAPES[design]
    cu = bpy.data.curves.new('medal_' + design, 'CURVE'); cu.dimensions = '2D'; cu.fill_mode = 'BOTH'
    cu.extrude = 0.001 - 0.00025                  # товщина 2 мм разом із фаскою
    cu.bevel_depth = 0.00025; cu.bevel_resolution = 2
    for poly in sh['polys']:
        sp = cu.splines.new('POLY'); sp.points.add(len(poly) - 1)
        for i, (x, y) in enumerate(poly): sp.points[i].co = (x * MM, y * MM, 0, 1)
        sp.use_cyclic_u = True
    o = bpy.data.objects.new('medal_' + design, cu); scene.collection.objects.link(o)
    o.rotation_euler = (math.radians(90), 0, 0); o.location = (0, -0.0016, ZC)   # 0,6 мм від стіни: без «злипання» тіней
    o.data.materials.append(PAINT)
    return o, sh

# ---------- камера й ракурси ----------
cam_data = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_data); scene.collection.objects.link(cam); scene.camera = cam
cam_data.sensor_fit = 'VERTICAL'; cam_data.sensor_height = 24.0; cam_data.clip_start = 0.02; cam_data.clip_end = 30
def look(loc, target, fov, dof=None):
    cam.location = Vector(loc); d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); cam_data.angle_y = math.radians(fov)
    cam_data.shift_x = cam_data.shift_y = 0.0
    cam_data.dof.use_dof = bool(dof)
    if dof:
        cam_data.dof.focus_distance = d.length
        f = 12.0 / math.tan(math.radians(fov) / 2); cam_data.dof.aperture_fstop = dof
def view(kind, sh):
    fx, fy = sh['focus']
    if kind == 'hero':     # трохи збоку й згори, медальниця ≈ 80 % ширини кадру
        look((0.34, -2.15, ZC + 0.16), (0.0, 0.0, ZC - 0.005), 20.0)
    elif kind == 'front':  # строго спереду: для розміру
        look((0.0, -2.6, ZC), (0.0, 0.0, ZC), 17.5)
    elif kind == 'detail': # крупний план малюнка й напису, видно товщину 2 мм і краї різу
        t = (fx * MM, 0.0, ZC + fy * MM)
        look((t[0] - 0.20, -0.36, t[2] + 0.07), t, 30.0, dof=float(cfg.get('fstop', 2.2)))

def dims_overlay(png, sh):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(png).convert('RGB'); d = ImageDraw.Draw(im, 'RGBA'); S = im.size[0] / 1200
    fl = ImageFont.truetype(os.path.join(HERE, 'tex', 'manrope-800-latin.ttf'), int(34 * S))
    fc = ImageFont.truetype(os.path.join(HERE, 'tex', 'manrope-800-cyr.ttf'), int(34 * S))
    hw, hh = sh['width'] / 2, sh['height'] / 2
    def pr(x, z):
        c = world_to_camera_view(scene, cam, Vector((x * MM, -0.003, ZC + z * MM))); return (c.x * im.size[0], (1 - c.y) * im.size[1])
    col = (251, 248, 243, 255)
    y = -hh - 34
    a, b = pr(-hw, y), pr(hw, y)
    for x in (-hw, hw): d.line([pr(x, -hh - 6), pr(x, y - 12)], fill=(251, 248, 243, 190), width=max(1, round(1.4 * S)))
    d.line([a, b], fill=col, width=max(1, round(2.2 * S)))
    for p, s in ((a, 1), (b, -1)):
        L, Wd = 15 * S, 5.5 * S; d.polygon([p, (p[0] + s * L, p[1] - Wd), (p[0] + s * L, p[1] + Wd)], fill=col)
    t1, t2 = '450', ' мм'; w1 = d.textlength(t1, font=fl); w2 = d.textlength(t2, font=fc)
    x0 = (a[0] + b[0]) / 2 - (w1 + w2) / 2; y0 = a[1] + 12 * S
    for (tx, font, s) in ((x0, fl, t1), (x0 + w1, fc, t2)):
        d.text((tx, y0), s, font=font, fill=col, stroke_width=round(3 * S), stroke_fill=(40, 32, 26, 90))
    im.save(png)

made = {}
for job in cfg['jobs']:
    t0 = time.time()
    des = job['design']
    for k, (o, _) in made.items(): o.hide_render = k != des
    if des not in made: made[des] = build(des)
    o, sh = made[des]; o.hide_render = False
    view(job['view'], sh)
    scene.cycles.samples = int(job.get('samples', cfg.get('samples', 64)))
    out = os.path.join(OUT, job.get('name', f'medal-hanger-ral7026-{des}-{job["view"]}') + '.png')
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    if job['view'] == 'front' and job.get('dims', True): dims_overlay(out, sh)
    print(os.path.basename(out), round(time.time() - t0, 1), 's', flush=True)
