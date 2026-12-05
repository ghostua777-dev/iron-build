# Фотореалістичний рендер виробів у Blender Cycles (та сама студія і ті самі ракурси, що й у three.js-сценах).
# Запуск: /home/claude/bpyenv/bin/python blender_render.py '{"product":"cabinet","jobs":[{"view":"hero","color":"black","name":"..."}],"samples":96}'
import bpy, sys, json, math, os, time
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

HERE = os.path.dirname(os.path.abspath(__file__))
GLB = os.path.join(HERE, 'glb')
W, H = 1200, 1600
cfg = json.loads(sys.argv[1])
PRODUCT = cfg['product']                       # 'rack' | 'cabinet'
SAMPLES = int(cfg.get('samples', 96))
OUT = cfg.get('out', os.path.join(HERE, 'out_cycles'))
os.makedirs(OUT, exist_ok=True)
VIEWS = json.load(open(os.path.join(GLB, 'views.json')))['rack.html' if PRODUCT == 'rack' else 'cabinet.html']
MM = 0.001

def b(p):                                      # three.js (x, y, z) → Blender (x, −z, y)
    return Vector((p[0], -p[2], p[1]))

# ---------- сцена ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = SAMPLES
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = float(cfg.get('adaptive', 0.03))
scene.cycles.use_denoising = True
for d in ('OPENIMAGEDENOISE', 'OPTIX'):
    try: scene.cycles.denoiser = d; break
    except Exception: pass
scene.cycles.max_bounces = 5; scene.cycles.diffuse_bounces = 3; scene.cycles.glossy_bounces = 2
scene.cycles.transmission_bounces = 2; scene.cycles.transparent_max_bounces = 8
scene.cycles.caustics_reflective = False; scene.cycles.caustics_refractive = False
scene.cycles.blur_glossy = 0.5; scene.cycles.sample_clamp_indirect = 6.0
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = W, H, int(cfg.get('percent', 100))
scene.render.image_settings.file_format = 'PNG'; scene.render.image_settings.color_mode = 'RGB'
scene.render.film_transparent = False
VT = cfg.get('view_transform', 'AgX'); LOOK = cfg.get('look', 'AgX - Medium High Contrast')
try: scene.view_settings.view_transform = VT
except Exception as e: print('view transform', VT, e)
try: scene.view_settings.look = LOOK
except Exception as e: print('look', LOOK, e)
scene.view_settings.exposure = float(cfg.get('exposure', 0.0))

# світ: тепле розсіяне світло кімнати
world = bpy.data.worlds.new('room'); scene.world = world; world.use_nodes = True
bg = world.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (0.36, 0.32, 0.28, 1); bg.inputs['Strength'].default_value = float(cfg.get('world', 0.55))

def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]

studio = import_glb(os.path.join(GLB, 'studio.glb'))
prod_files = {'rack': ['rack.glb'], 'cabinet': ['cabinet-closed.glb', 'cabinet-open.glb']}[PRODUCT]
products = {}
for f in prod_files:
    objs = import_glb(os.path.join(GLB, f))
    root = bpy.data.objects.new('ROOT_' + f, None); scene.collection.objects.link(root)
    for o in objs:
        if o.parent is None: o.parent = root
    products[f] = (root, objs)

# ---------- матеріали ----------
def principled(name, color, rough, metal=0.0, coat=0.0, coat_rough=0.4, spec=0.5):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*color, 1); p.inputs['Roughness'].default_value = rough; p.inputs['Metallic'].default_value = metal
    for k, v in (('Coat Weight', coat), ('Coat Roughness', coat_rough), ('Specular IOR Level', spec)):
        if k in p.inputs: p.inputs[k].default_value = v
    return m
def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

PAINTS = {
    'rack': {'white': ('#e3e5e5', 0.42, 0.18), 'ral7026': ('#374345', 0.42, 0.25), 'black': ('#121315', 0.38, 0.35)},
    'cabinet': {'black': ('#262728', 0.62, 0.0)},
}
MATS = {
    'steel': principled('steel', srgb('#c9cdd1'), 0.26, 1.0),
    'zinc': principled('zinc', srgb('#c3c8cc'), 0.36, 1.0),
    'dark': principled('dark', srgb('#0b0c0d'), 0.85),
    'cap': principled('cap', srgb('#141517'), 0.5),
    'foot': principled('foot', srgb('#bfc2c4'), 0.48),
    'rubber': principled('rubber', srgb('#2a2c2f'), 0.8),
    'hub': principled('hub', srgb('#d9dbdc'), 0.42),
    'pocket': principled('pocket', srgb('#0f1011'), 0.85),
    'screw': principled('screw', srgb('#2c2d2f'), 0.4, 0.3),
    'gap': principled('gap', srgb('#262728'), 0.62),
}
AO_DIST = {'rack': 0.012, 'cabinet': float(cfg.get('ao_dist', 0.008))}
AO_MIN = {'rack': 0.55, 'cabinet': float(cfg.get('ao_min', 0.28))}
def set_paint(color):
    # фарба + затінення в заглибленнях (прорізи, стики), як на студійних фото: гравіювання читається
    hx, rough, coat = PAINTS[PRODUCT][color]
    m = bpy.data.materials.get('paint_render')
    if not m:
        m = principled('paint_render', srgb(hx), rough, 0.0, coat, 0.35)
        nt = m.node_tree; p = nt.nodes['Principled BSDF']
        ao = nt.nodes.new('ShaderNodeAmbientOcclusion'); ao.name = 'AO'; ao.samples = int(cfg.get('ao_samples', 4)); ao.inputs['Distance'].default_value = AO_DIST[PRODUCT]
        mix = nt.nodes.new('ShaderNodeMix'); mix.name = 'AOMIX'; mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
        mix.inputs['Factor'].default_value = 1.0
        rmp = nt.nodes.new('ShaderNodeMapRange'); rmp.name = 'AORANGE'
        rmp.inputs['To Min'].default_value = AO_MIN[PRODUCT]; rmp.inputs['To Max'].default_value = 1.0
        nt.links.new(ao.outputs['AO'], rmp.inputs['Value'])
        comb = nt.nodes.new('ShaderNodeCombineColor'); comb.name = 'AOCOL'
        for ch in ('Red', 'Green', 'Blue'): nt.links.new(rmp.outputs['Result'], comb.inputs[ch])
        base = nt.nodes.new('ShaderNodeRGB'); base.name = 'BASE'
        nt.links.new(base.outputs[0], mix.inputs[6]); nt.links.new(comb.outputs[0], mix.inputs[7])
        nt.links.new(mix.outputs[2], p.inputs['Base Color'])
    nt = m.node_tree; p = nt.nodes['Principled BSDF']
    nt.nodes['BASE'].outputs[0].default_value = (*srgb(hx), 1); p.inputs['Roughness'].default_value = rough
    if 'Coat Weight' in p.inputs: p.inputs['Coat Weight'].default_value = coat
    return m

def material_name(slot_mat):
    return (slot_mat.name.split('.')[0] if slot_mat else '')

def assign(color):
    paint = set_paint(color)
    for root, objs in products.values():
        for o in objs:
            if o.type != 'MESH': continue
            for i, s in enumerate(o.material_slots):
                n = material_name(s.material) if s.material else ''
                if n.startswith('paint') or n == '': o.material_slots[i].material = paint
                elif n in MATS: o.material_slots[i].material = MATS[n]
                elif n == 'logo': prepare_logo(s.material)
    for o in studio:
        if o.type != 'MESH': continue
        for s in o.material_slots:
            if not s.material: continue
            p = s.material.node_tree.nodes.get('Principled BSDF')
            if p:
                p.inputs['Roughness'].default_value = 0.92
                if 'Specular IOR Level' in p.inputs: p.inputs['Specular IOR Level'].default_value = 0.25

def prepare_logo(m):
    # прорізи лазером: темні літери, решта площини прозора (маска — tex/logo_rack.png: білі літери на чорному)
    if m.get('ready'): return
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != 'OUTPUT_MATERIAL': nt.nodes.remove(n)
    img = nt.nodes.new('ShaderNodeTexImage'); img.image = bpy.data.images.load(os.path.join(HERE, 'tex', 'logo_rack.png')); img.image.colorspace_settings.name = 'Non-Color'
    p = nt.nodes.new('ShaderNodeBsdfPrincipled'); p.inputs['Base Color'].default_value = (0.004, 0.004, 0.004, 1); p.inputs['Roughness'].default_value = 0.9
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    nt.links.new(p.outputs[0], out.inputs['Surface']); nt.links.new(img.outputs['Color'], p.inputs['Alpha'])
    m['ready'] = True

# ---------- світло ----------
def area(name, loc, target, size, power, color=(1, 0.97, 0.93), shape='RECTANGLE', size_y=None):
    l = bpy.data.lights.new(name, 'AREA'); l.energy = power; l.color = color; l.shape = shape; l.size = size
    if size_y: l.size_y = size_y
    o = bpy.data.objects.new(name, l); scene.collection.objects.link(o); o.location = loc
    d = Vector(target) - Vector(loc); o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return o
KEY = area('key', b((-2.7, 3.2, 2.4)), b((0, 0.7, -0.2)), 1.3, float(cfg.get('key', 1900)), (1.0, 0.965, 0.93))
FILL = area('fill', b((2.6, 1.6, 3.4)), b((0, 0.8, 0)), 2.6, float(cfg.get('fill', 420)), (0.93, 0.96, 1.0))
TOPL = area('top', b((0.3, 3.4, 0.4)), b((0, 0.8, 0)), 2.0, float(cfg.get('top', 260)), (1, 0.98, 0.95))

# ---------- камера ----------
cam_data = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', cam_data); scene.collection.objects.link(cam); scene.camera = cam
cam_data.sensor_fit = 'VERTICAL'; cam_data.sensor_height = 24.0; cam_data.clip_start = 0.05; cam_data.clip_end = 40

def rot_y(p, yaw):                             # three.js: обертання навколо осі Y
    a = math.radians(yaw); x, y, z = p
    return (x * math.cos(a) + z * math.sin(a), y, -x * math.sin(a) + z * math.cos(a))

def setup_view(v):
    cam_data.angle_y = math.radians(v.get('fov', 30))
    pos = v['cam']
    cam.location = b(pos)
    cam_data.shift_x = 0.0
    if v.get('level'):
        cam.rotation_euler = (math.radians(90), 0, 0)
        focus = pos[2]
        cam_data.shift_y = ((v['fy'] - pos[1]) / focus) / (2 * math.tan(math.radians(v.get('fov', 30)) / 2))
        cam_data.dof.use_dof = False
    else:
        cam_data.shift_y = 0.0
        lk = v['look']; t = b(rot_y((lk[0] * MM, lk[1] * MM, lk[2] * MM), v['yaw']))
        d = t - cam.location; cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        ap = v.get('aperture', 0)
        cam_data.dof.use_dof = bool(ap)
        if ap:
            cam_data.dof.focus_distance = d.length
            f = 12.0 / math.tan(math.radians(v.get('fov', 30)) / 2)          # фокусна відстань, мм (сенсор 24 мм по висоті)
            cam_data.dof.aperture_fstop = f / (2 * ap * 1000)

def show_product(fname, yaw):
    for f, (root, objs) in products.items():
        vis = f == fname
        root.rotation_euler = (0, 0, math.radians(yaw))
        for o in objs: o.hide_render = not vis; o.hide_viewport = not vis

# ---------- розміри ----------
def dims_overlay(png, v, kind):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(png).convert('RGB'); d = ImageDraw.Draw(im, 'RGBA'); S = min(W, H) / 1200
    fl = ImageFont.truetype(os.path.join(HERE, 'tex', 'manrope-800-latin.ttf'), int(34 * S))
    fc = ImageFont.truetype(os.path.join(HERE, 'tex', 'manrope-800-cyr.ttf'), int(34 * S))
    def pr(x, y, z):
        p = b(rot_y((x * MM, y * MM, z * MM), v['yaw'])); c = world_to_camera_view(scene, cam, p)
        return (c.x * W, (1 - c.y) * H)
    col = (251, 248, 243, 255)
    def ln(a, c, w=2.2, op=1.0): d.line([a, c], fill=(251, 248, 243, int(255 * op)), width=max(1, round(w * S)))
    def arrow(a, c):
        dx, dy = c[0] - a[0], c[1] - a[1]; l = math.hypot(dx, dy); ux, uy = dx / l, dy / l; L, Wd = 15 * S, 5.5 * S
        d.polygon([c, (c[0] - ux * L - uy * Wd, c[1] - uy * L + ux * Wd), (c[0] - ux * L + uy * Wd, c[1] - uy * L - ux * Wd)], fill=col)
    def dim(a, c): ln(a, c); arrow(a, c); arrow(c, a)
    def label(p, num, anchor='m'):
        # «1800» латиницею, « мм» кирилицею
        t1, t2 = num, ' мм'
        w1 = d.textlength(t1, font=fl); w2 = d.textlength(t2, font=fc); tw = w1 + w2
        x = p[0] - (tw if anchor == 'r' else tw / 2); y = p[1] - 20 * S
        for (tx, font, s) in ((x, fl, t1), (x + w1, fc, t2)):
            d.text((tx, y), s, font=font, fill=col, stroke_width=round(3 * S), stroke_fill=(40, 32, 26, 90))
    if kind == 'rack':
        top, hx, hz, half_w, half_d, wz, nums = 1737.5, -330, -261.5, 262, 261.5, 340, ('1738', '523', '530')
        x_edge = -262
    else:
        top, hx, hz, half_w, half_d, wz, nums = 1800, -450 - 70, -300, 450, 300, 300 + 80, ('1800', '600', '900')
        x_edge = -452
    h0, h1 = pr(hx, 0, hz), pr(hx, top, hz)
    ln(pr(x_edge, top, hz), pr(hx - 18, top, hz), 1.4, 0.75); ln(pr(x_edge, 0, hz), pr(hx - 18, 0, hz), 1.4, 0.75); dim(h0, h1)
    label(((h0[0] + h1[0]) / 2 - 18 * S, (h0[1] + h1[1]) / 2), nums[0], 'r')
    d0, d1 = pr(hx, 0, -half_d), pr(hx, 0, half_d)
    ln(pr(x_edge, 0, half_d), pr(hx - 18, 0, half_d), 1.4, 0.75); dim(d0, d1)
    label(((d0[0] + d1[0]) / 2 - 30 * S, (d0[1] + d1[1]) / 2 + 26 * S), nums[1], 'r')
    w0, w1 = pr(-half_w, 0, wz), pr(half_w, 0, wz)
    ln(pr(-half_w, 0, half_d + 2), pr(-half_w, 0, wz + 18), 1.4, 0.75); ln(pr(half_w, 0, half_d + 2), pr(half_w, 0, wz + 18), 1.4, 0.75); dim(w0, w1)
    label(((w0[0] + w1[0]) / 2 + 10 * S, (w0[1] + w1[1]) / 2 + 34 * S), nums[2])
    im.save(png)

# ---------- рендер ----------
for job in cfg['jobs']:
    t0 = time.time()
    v = VIEWS[job['view']]
    fname = prod_files[0] if PRODUCT == 'rack' else ('cabinet-open.glb' if v.get('open') else 'cabinet-closed.glb')
    show_product(fname, v['yaw'])
    assign(job.get('color', 'black'))
    setup_view(v)
    scene.cycles.samples = int(job.get('samples', SAMPLES))
    out = os.path.join(OUT, job['name'] + '.png')
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    if v.get('dims'): dims_overlay(out, v, PRODUCT)
    print(job['name'], round(time.time() - t0, 1), 's', flush=True)
