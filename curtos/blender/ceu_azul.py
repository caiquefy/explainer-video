"""Cena "Por que o ceu e azul" — ceu fisico do Blender sobre o mar, sol do meio-dia ao por do sol.

Uso (headless):
  blender -b --factory-startup -P curtos/blender/ceu_azul.py -- --frame 1 --out meiodia.png
  blender -b --factory-startup -P curtos/blender/ceu_azul.py -- --frame 120 --out por-do-sol.png
  blender -b --factory-startup -P curtos/blender/ceu_azul.py -- --anim --out frames/f_
Salvar a cena-base na Biblioteca:
  blender -b --factory-startup -P curtos/blender/ceu_azul.py -- --sem-render --save-blend "C:/Projetos IA/Biblioteca/cenas-base/ceu-azul.blend"
Sem assets externos: ceu = Sky Texture (Multiple Scattering/Nishita), mar = Ocean modifier.
"""
import bpy, sys, math, argparse

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--frame", type=int, default=1)
ap.add_argument("--anim", action="store_true")
ap.add_argument("--out", default="//render")
ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--save-blend", default="", help="salva a cena montada (.blend); ex.: <BIBLIOTECA>/cenas-base/ceu-azul.blend")
ap.add_argument("--sem-render", action="store_true")
args = ap.parse_args(argv)

FPS, SEG = 30, 4.0
N = int(FPS * SEG)                    # 120 quadros
SUN_START, SUN_END = 58.0, 0.35       # elevacao do sol (graus)
AZ_START, AZ_END = 75.0, 4.0           # sol: de lado (tarde) ate a frente da camera (oeste)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, N
sc.render.fps = FPS


def tryset(obj, **kw):
    for k, v in kw.items():
        try:
            setattr(obj, k, v)
        except Exception as e:
            print(f"[aviso] {type(obj).__name__}.{k}: {e}")


def sun_curve(t):
    # passa rapido pela tarde e devagar perto do horizonte, onde a cor muda
    return SUN_END + (SUN_START - SUN_END) * (1 - t) ** 2.4


# ---------------- render ----------------
r = sc.render
r.engine = "CYCLES"
r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, 100
cy = sc.cycles
cy.samples = args.samples
cy.use_adaptive_sampling = True
cy.use_denoising = True
tryset(cy, denoiser="OPTIX")
cy.max_bounces = 6
cy.glossy_bounces = 3
cy.transmission_bounces = 2
cy.caustics_reflective = False
cy.caustics_refractive = False

prefs = bpy.context.preferences.addons["cycles"].preferences
for dev_type in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = dev_type
        try:
            prefs.refresh_devices()
        except AttributeError:
            prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type == dev_type]
        if gpus:
            for d in prefs.devices:
                d.use = d.type == dev_type
            cy.device = "GPU"
            print(f"[gpu] {dev_type}: {[d.name for d in gpus]}")
            break
    except Exception as e:
        print("[gpu]", dev_type, e)
else:
    print("[gpu] nenhuma GPU, usando CPU")

vs = sc.view_settings
tryset(vs, view_transform="AgX")
for look in ("AgX - Punchy", "Punchy", "AgX - Medium High Contrast", "Medium High Contrast"):
    try:
        vs.look = look
        print("[cor] look =", look)
        break
    except Exception:
        pass

# ---------------- ceu fisico ----------------
world = bpy.data.worlds.new("Ceu")
sc.world = world
tryset(world, use_nodes=True)
nt = world.node_tree
nt.nodes.clear()
sky = nt.nodes.new("ShaderNodeTexSky")
for st in ("MULTIPLE_SCATTERING", "NISHITA", "SINGLE_SCATTERING"):
    try:
        sky.sky_type = st
        print("[ceu] sky_type =", st)
        break
    except Exception:
        pass
tryset(sky, sun_disc=True, sun_size=math.radians(0.9), sun_intensity=1.0,
       altitude=20.0)
for name, val in (("air_density", 1.0), ("dust_density", 1.0), ("aerosol_density", 1.0), ("ozone_density", 1.0)):
    if hasattr(sky, name):
        tryset(sky, **{name: val})
bg = nt.nodes.new("ShaderNodeBackground")
out = nt.nodes.new("ShaderNodeOutputWorld")
nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
bg.inputs["Strength"].default_value = 0.25

# animacao: elevacao do sol + exposicao compensando a queda de luz
for f in range(1, N + 1):
    t = (f - 1) / (N - 1)
    el = sun_curve(t)
    sky.sun_elevation = math.radians(el)
    sky.keyframe_insert("sun_elevation", frame=f)
    sky.sun_rotation = math.radians(AZ_END + (AZ_START - AZ_END) * (1 - t) ** 1.5)
    sky.keyframe_insert("sun_rotation", frame=f)
    for dn in ("dust_density", "aerosol_density"):
        if hasattr(sky, dn):   # mais particulas perto do horizonte -> por do sol mais vermelho
            setattr(sky, dn, 1.0 + 4.0 * (1 - el / SUN_START) ** 4)
            sky.keyframe_insert(dn, frame=f)
    # a luz cai muito perto do horizonte; abrir a exposicao (meio stop -> ~2,6 stops)
    low = max(0.0, min(1.0, (12.0 - el) / 12.6))
    sc.view_settings.exposure = -1.5 + 2.6 * low ** 1.6
    sc.view_settings.keyframe_insert("exposure", frame=f)

# ---------------- mar ----------------
bpy.ops.mesh.primitive_plane_add(size=2)
sea = bpy.context.object
sea.name = "Mar"
oc = sea.modifiers.new("Ocean", "OCEAN")
oc.geometry_mode = "GENERATE"
oc.resolution = 10
oc.spatial_size = 50
oc.repeat_x = oc.repeat_y = 14
oc.wave_scale = 0.9
oc.choppiness = 0.6
oc.wind_velocity = 9.0
oc.wave_alignment = 0.35
oc.wave_direction = math.radians(80)
oc.random_seed = 7
oc.time = 1.0
oc.keyframe_insert("time", frame=1)
oc.time = 1.0 + SEG
oc.keyframe_insert("time", frame=N)
sea.location = (-350, -80, 0)   # tiles crescem em +X/+Y a partir da origem
for fc in (sea.animation_data.action.fcurves if hasattr(sea.animation_data.action, "fcurves") else []):
    for k in fc.keyframe_points:
        k.interpolation = "LINEAR"


def water_mat(name, bump_scale):
    m = bpy.data.materials.new(name)
    tryset(m, use_nodes=True)
    n = m.node_tree.nodes
    p = n.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (0.004, 0.018, 0.028, 1)
    p.inputs["Roughness"].default_value = 0.035
    p.inputs["IOR"].default_value = 1.333
    if bump_scale:
        tc = n.new("ShaderNodeTexCoord")
        mp = n.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (bump_scale, bump_scale * 2.5, bump_scale)
        nz = n.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 5.0
        nz.inputs["Detail"].default_value = 8
        bp = n.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = 0.5
        L = m.node_tree.links
        L.new(tc.outputs["Object"], mp.inputs["Vector"])
        L.new(mp.outputs["Vector"], nz.inputs["Vector"])
        L.new(nz.outputs["Fac"], bp.inputs["Height"])
        L.new(bp.outputs["Normal"], p.inputs["Normal"])
    return m


sea.data.materials.append(water_mat("Agua", 0.9))   # ondulacao fina sobre as ondas
bpy.ops.object.shade_smooth()

# mar distante (alem dos tiles do Ocean) ate o horizonte
bpy.ops.mesh.primitive_plane_add(size=40000, location=(0, 0, -0.08))
far = bpy.context.object
far.name = "MarLonge"
far.data.materials.append(water_mat("AguaLonge", 0.15))

# ---------------- camera ----------------
cam_data = bpy.data.cameras.new("Cam")
cam_data.lens = 26
cam_data.sensor_fit = "VERTICAL"
cam_data.sensor_height = 36
cam = bpy.data.objects.new("Cam", cam_data)
sc.collection.objects.link(cam)
sc.camera = cam
cam.location = (0, -60, 2.2)
cam.rotation_euler = (math.radians(90 + 14), 0, 0)   # horizonte no terco inferior
# leve avanco/subida da camera ao longo do plano
cam.keyframe_insert("location", frame=1)
cam.location = (0, -54, 2.6)
cam.rotation_euler = (math.radians(90 + 11), 0, 0)
cam.keyframe_insert("location", frame=N)
cam.keyframe_insert("rotation_euler", frame=N)
cam.rotation_euler = (math.radians(90 + 14), 0, 0)
cam.keyframe_insert("rotation_euler", frame=1)

if args.save_blend:
    bpy.ops.wm.save_as_mainfile(filepath=args.save_blend)

# ---------------- render ----------------
if args.sem_render:
    sys.exit(0)
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGB"
if args.anim:
    r.filepath = args.out
    bpy.ops.render.render(animation=True)
else:
    sc.frame_set(args.frame)
    r.filepath = args.out
    bpy.ops.render.render(write_still=True)
print("[ok] render concluido")
