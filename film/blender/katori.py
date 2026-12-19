"""Steel katori and a thread of ghee. blender -b -P katori.py -- <pour|end> <start> <end> <outdir> [step] [samples] [scale%]"""
import bpy, math, sys, os
a = sys.argv[sys.argv.index("--") + 1:]
shot, f0, f1, out = a[0], int(a[1]), int(a[2]), a[3]
step = int(a[4]) if len(a) > 4 else 1
samples = int(a[5]) if len(a) > 5 else 64
scale = int(a[6]) if len(a) > 6 else 100
FPS, FREEZE = 24, 168
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene

def smooth(x): x = max(0, min(1, x)); return x * x * x * (x * (6 * x - 15) + 10)
def lerp(p, q, t): return p + (q - p) * t

def mat(name, **k):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    for key, v in k.items(): b.inputs[key.replace("_", " ")].default_value = v
    return m, b

def lathe(name, prof, seg=192):
    v = [(r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z) for r, z in prof for i in range(seg)]
    f = [(j * seg + i, j * seg + (i + 1) % seg, (j + 1) * seg + (i + 1) % seg, (j + 1) * seg + i) for j in range(len(prof) - 1) for i in range(seg)]
    me = bpy.data.meshes.new(name); me.from_pydata(v, [], f); me.update()
    for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); S.collection.objects.link(o); return o

# ---- bowl. units: 1 = 1 cm
def inner_r(z):  # inner wall radius at height z above the inside floor
    t = max(0, min(1, z / 3.6)); return 4.35 * (1 - (1 - t) ** 2.7) ** 0.5 + 0.25 * t
N = 60
inner = [(max(inner_r(3.6 * (i / N) ** 1.8), .001), .12 + 3.6 * (i / N) ** 1.8) for i in range(N + 1)]
rt, zt = inner[-1]
rim = [(rt + .09 + .13 * math.cos(q), zt + .02 + .13 * math.sin(q)) for q in [math.pi * .9 - i * math.pi * 1.5 / 14 for i in range(15)]]
outer = [(r + .10, z - .06) for r, z in reversed(inner[6:-2])]
foot = [(1.9, .0), (1.8, -.02), (.001, -.02)]
bowl = lathe("bowl", inner + rim + outer + foot)
steel, b = mat("steel", Base_Color=(.80, .785, .765, 1), Metallic=1, Roughness=.17, Anisotropic=.55)
nt = steel.node_tree
tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ"); w = nt.nodes.new("ShaderNodeTexNoise")
w.noise_dimensions = "1D"; w.inputs["Scale"].default_value = 38; w.inputs["Detail"].default_value = 6
mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = .11; mr.inputs["To Max"].default_value = .25
nt.links.new(tc.outputs["Object"], sep.inputs[0]); nt.links.new(sep.outputs["Z"], w.inputs["W"])
nt.links.new(w.outputs[0], mr.inputs["Value"]); nt.links.new(mr.outputs[0], b.inputs["Roughness"])
tan = nt.nodes.new("ShaderNodeTangent"); tan.direction_type = "RADIAL"; tan.axis = "Z"; nt.links.new(tan.outputs[0], b.inputs["Tangent"])
bowl.data.materials.append(steel)

# ---- ghee: one closed surface, pool + ripples + thread
ghee, g = mat("ghee", Base_Color=(1, .90, .56, 1), Roughness=.015, IOR=1.46, Transmission_Weight=1)
vol = ghee.node_tree.nodes.new("ShaderNodeVolumeAbsorption"); vol.inputs["Color"].default_value = (1, .66, .10, 1); vol.inputs["Density"].default_value = .30
ghee.node_tree.links.new(vol.outputs[0], ghee.node_tree.nodes["Material Output"].inputs["Volume"])
SEG, NB, NS, NT = 160, 26, 90, 150
def ghee_profile(t, level, thread):
    R = inner_r(level) + .015; p = []
    for i in range(NB + 1):
        z = level * (i / NB) ** 1.8; p.append((max(inner_r(z) + .015, .0015), .12 + z))
    top = .12 + level; tr = .105
    for i in range(1, NS + 1):
        u = i / NS; r = lerp(R, tr * 1.0 if thread else .0015, u ** .8)
        men = .055 * math.exp(-(R - r) / .10)
        d = max(r - tr, 0)
        rip = thread * .016 * math.exp(-d * .85) * math.sin(5.2 * d - 9.5 * t) * min(1, d / .3)
        fil = thread * (.42 * math.exp(-d / .105) + .07 * math.exp(-d / .5))
        p.append((r, top + men + rip + fil))
    if thread:
        z0 = p[-1][1]
        for i in range(1, NT + 1):
            u = i / NT; z = z0 + 15 * u
            rad = tr * (1 + 1.5 * u ** 1.3) * (1 + .045 * math.sin(2.3 * z + 13 * t) + .02 * math.sin(5.1 * z + 21 * t)) if u > .01 else tr
            p.append((rad, z))
        p.append((.0015, z0 + 15.05))
    return p
obj = None
def set_ghee(t, level, thread):
    global obj
    pr = ghee_profile(t, level, thread)
    if obj: old = obj.data; bpy.data.objects.remove(obj); bpy.data.meshes.remove(old)
    obj = lathe("ghee", pr, SEG)
    if thread:
        base = .12 + level + .4
        for v in obj.data.vertices:
            h = v.co.z - base
            if h > 0:
                k = min(h / 5, 1) ** 1.5
                v.co.x += k * .10 * math.sin(.55 * h + 2.1 * t); v.co.y += k * .07 * math.sin(.43 * h + 1.6 * t + 1)
    obj.data.materials.append(ghee)

# ---- dark stone
bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, -.03)); fl = bpy.context.object
stone, sb = mat("stone", Base_Color=(.012, .0105, .0095, 1), Roughness=.34)
n = stone.node_tree.nodes; l = stone.node_tree.links
tx = n.new("ShaderNodeTexNoise"); tx.inputs["Scale"].default_value = .9; tx.inputs["Detail"].default_value = 12
co = n.new("ShaderNodeTexCoord"); l.new(co.outputs["Object"], tx.inputs["Vector"])
m2 = n.new("ShaderNodeMapRange"); m2.inputs["To Min"].default_value = .22; m2.inputs["To Max"].default_value = .52; l.new(tx.outputs[0], m2.inputs["Value"]); l.new(m2.outputs[0], sb.inputs["Roughness"])
bp = n.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .10; bp.inputs["Distance"].default_value = .1; l.new(tx.outputs[0], bp.inputs["Height"]); l.new(bp.outputs[0], sb.inputs["Normal"])
fl.data.materials.append(stone)

# ---- light
from mathutils import Vector
def soft(loc, target, sx, sy, power, col):
    d = bpy.data.lights.new("a", "AREA"); d.shape = "RECTANGLE"; d.size, d.size_y = sx, sy; d.energy = power; d.color = col
    o = bpy.data.objects.new("a", d); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); S.collection.objects.link(o); return o
soft((-8, 15, 23), (0, 0, 2), 16, 8, 8500, (1, .80, .56))     # window behind
soft((19, 5, 9), (0, 0, 2), 2.2, 16, 2600, (1, .93, .85))     # right edge strip
soft((-20, -5, 8), (0, 0, 2), 2.5, 13, 900, (.80, .88, 1))    # left cool edge
soft((2, -8, 24), (0, 0, 2), 9, 9, 700, (1, .9, .78))         # faint top
W = bpy.data.worlds.new("w"); S.world = W; W.use_nodes = True; W.node_tree.nodes["Background"].inputs[0].default_value = (.004, .0035, .003, 1)

cam = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cam); S.collection.objects.link(co); S.camera = co
cam.dof.use_dof = True; cam.dof.aperture_blades = 9
def look(loc, tgt, lens, fstop, focus):
    co.location = loc; co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam.lens = lens; cam.dof.aperture_fstop = fstop; cam.dof.focus_distance = (Vector(focus) - Vector(loc)).length
def orbit(az, el, d, tgt):
    az, el = math.radians(az), math.radians(el)
    return (tgt[0] + d * math.cos(el) * math.sin(az), tgt[1] - d * math.cos(el) * math.cos(az), tgt[2] + d * math.sin(el))

def frame(f):
    if shot == "pour":
        t = min(f, FREEZE) / FPS
        lev = .55 + 1.25 * min(f, FREEZE) / FREEZE
        set_ghee(t, lev, 1)
        a1 = f / FREEZE; a2 = smooth(max(0, (f - FREEZE) / 170) ** .62)
        az = -14 + 9 * a1 + 62 * a2; el = 21 + 3 * a1 - 5 * a2; d = lerp(27, 22.5, smooth(a1)) + 9 * a2
        cam.shift_x = -.19 * a2
        tgt = (0 , 0, 2.6 + .5 * a2)
        look(orbit(az, el, d, tgt), tgt, 70, .22, (0, -.2, lev + .5))
    else:
        set_ghee(0, 1.8, 0)
        u = smooth(f / 110); cam.shift_x = -.19; el = lerp(24, 88.5, u); d = lerp(32, 44, u); tgt = (0, 0, lerp(2.2, 1.6, u))
        look(orbit(lerp(-30, 0, u), el, d, tgt), tgt, 70, lerp(.3, .9, u), (0, 0, 2))

R = S.render; R.engine = "CYCLES"; c = S.cycles
p = bpy.context.preferences.addons["cycles"].preferences; p.compute_device_type = "METAL"; p.get_devices()
for dv in p.devices: dv.use = dv.type == "METAL"
c.device = "GPU"; c.samples = samples; c.use_adaptive_sampling = True; c.adaptive_threshold = .02; c.use_denoising = True; c.denoiser = "OPENIMAGEDENOISE"
try: c.denoising_use_gpu = True
except Exception: pass
c.max_bounces = 14; c.transmission_bounces = 12; c.glossy_bounces = 6; c.sample_clamp_indirect = 6; c.caustics_refractive = True; c.seed = 7
R.use_persistent_data = False
R.resolution_x, R.resolution_y, R.resolution_percentage = 1920, 1080, scale
S.view_settings.view_transform = "AgX"; S.view_settings.look = "AgX - Medium High Contrast"; S.view_settings.exposure = .35
R.image_settings.file_format = "JPEG"; R.image_settings.quality = 96
os.makedirs(out, exist_ok=True)
for f in range(f0, f1 + 1, step):
    import time; t_ = time.time()
    p_ = f"{out}/{f:04d}.jpg"
    if os.path.exists(p_): continue
    frame(f); R.filepath = p_; bpy.ops.render.render(write_still=True); print('FRAME', f, round(time.time() - t_, 1), flush=True)
