"""Cena "Por que o ceu e azul" — ceu fisico do Blender sobre o mar, com nuvens volumetricas;
o sol desce do meio-dia ao por do sol seguindo um plano de tempos (plano.json).

Uso (headless, Blender 5.x):
  blender -b --factory-startup -P curtos/blender/ceu_azul.py -- --t 0 --out meiodia.png
  blender -b --factory-startup -P curtos/blender/ceu_azul.py -- --t 4 --out por-do-sol.png
  blender -b --factory-startup -P curtos/blender/ceu_azul.py -- --plano plano.json --anim --out frames/f_
  ... -- --plano plano.json --sem-render --save-blend "C:/Projetos IA/Biblioteca/cenas-base/ceu-azul.blend"

plano.json: {"dur": 31.5, "chaves": [{"t": 0, "elev": 58, "az": 75, "cam_pitch": 14, "cam_fov": 69, "cam_y": -60}, ...]}
  (tambem aceita a lista de chaves direto). Campos ausentes numa chave repetem o valor anterior.
  t em segundos; elev/az = elevacao/azimute do sol em graus (az 0 = na frente da camera);
  cam_pitch = graus acima do horizonte; cam_fov = campo de visao vertical em graus; cam_y = posicao da camera (m).
  As chaves sao interpoladas com cubica monotona (suave, sem passar do valor).
--dur sobrescreve a duracao. Sem --plano usa o plano padrao de 4 s.
Assets: nenhum externo (Sky Texture Multiple Scattering + Ocean + nuvens procedurais).
"""
import bpy, sys, math, json, argparse

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--plano", default="")
ap.add_argument("--dur", type=float, default=0.0)
ap.add_argument("--fps", type=int, default=30)
ap.add_argument("--frame", type=int, default=0, help="quadro para render unico")
ap.add_argument("--t", type=float, default=None, help="tempo (s) para render unico; alternativa a --frame")
ap.add_argument("--anim", action="store_true")
ap.add_argument("--out", default="//render")
ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--sem-nuvens", action="store_true")
ap.add_argument("--engine", choices=["cycles", "eevee"], default="cycles")
ap.add_argument("--save-blend", default="")
ap.add_argument("--sem-render", action="store_true")
args = ap.parse_args(argv)

PLANO_PADRAO = [
    {"t": 0.0, "elev": 58.0, "az": 75.0, "cam_pitch": 14.0, "cam_fov": 69.0, "cam_y": -60.0},
    {"t": 1.6, "elev": 22.0, "az": 40.0},
    {"t": 3.0, "elev": 4.0, "az": 10.0, "cam_pitch": 12.0},
    {"t": 4.0, "elev": 0.35, "az": 4.0, "cam_pitch": 11.0, "cam_fov": 66.0, "cam_y": -54.0},
]
CAMPOS = ["elev", "az", "cam_pitch", "cam_fov", "cam_y"]


def carregar_plano():
    chaves, dur = PLANO_PADRAO, 0.0
    if args.plano:
        d = json.load(open(args.plano, encoding="utf-8"))
        chaves = d["chaves"] if isinstance(d, dict) else d
        dur = float(d.get("dur", 0)) if isinstance(d, dict) else 0.0
    chaves = sorted(chaves, key=lambda k: k["t"])
    cheio, ult = [], dict(PLANO_PADRAO[0])
    for k in chaves:
        ult = {**ult, **k}
        cheio.append(dict(ult))
    dur = args.dur or dur or cheio[-1]["t"]
    return cheio, dur


def monotona(xs, ys):
    """Interpolador cubico monotono (Fritsch-Carlson)."""
    n = len(xs)
    if n == 1:
        return lambda x: ys[0]
    d = [(ys[i + 1] - ys[i]) / ((xs[i + 1] - xs[i]) or 1e-9) for i in range(n - 1)]
    m = [d[0]] + [0.0 if d[i - 1] * d[i] <= 0 else (d[i - 1] + d[i]) / 2 for i in range(1, n - 1)] + [d[-1]]
    for i in range(n - 1):
        if d[i] == 0:
            m[i] = m[i + 1] = 0.0
        else:
            a, b = m[i] / d[i], m[i + 1] / d[i]
            s = a * a + b * b
            if s > 9:
                tau = 3 / math.sqrt(s)
                m[i], m[i + 1] = tau * a * d[i], tau * b * d[i]

    def f(x):
        if x <= xs[0]:
            return ys[0]
        if x >= xs[-1]:
            return ys[-1]
        i = max(j for j in range(n - 1) if xs[j] <= x)
        h = xs[i + 1] - xs[i]
        t = (x - xs[i]) / h
        h00, h10 = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t
        h01, h11 = -2 * t**3 + 3 * t**2, t**3 - t**2
        return h00 * ys[i] + h10 * h * m[i] + h01 * ys[i + 1] + h11 * h * m[i + 1]
    return f


CHAVES, DUR = carregar_plano()
FPS = args.fps
N = max(1, round(DUR * FPS))
CURVA = {c: monotona([k["t"] for k in CHAVES], [float(k[c]) for k in CHAVES]) for c in CAMPOS}


def em(t):
    return {c: CURVA[c](t) for c in CAMPOS}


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


def nodes_on(idblock):
    try:
        idblock.use_nodes = True
    except Exception:
        pass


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
cy.volume_bounces = 1
tryset(cy, volume_step_rate=10.0, volume_preview_step_rate=10.0, volume_max_steps=96)
cy.caustics_reflective = False
cy.caustics_refractive = False

if args.engine == "eevee":
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            r.engine = eng
            break
        except Exception:
            pass
    ee = sc.eevee
    tryset(ee, taa_render_samples=args.samples, use_raytracing=True, volumetric_start=50.0, volumetric_end=40000.0,
           volumetric_tile_size="4", volumetric_samples=128, volumetric_shadow_samples=32, use_volumetric_shadows=True,
           use_shadows=True)
    print("[eevee]", r.engine)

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

vs = sc.view_settings
tryset(vs, view_transform="AgX")
for look in ("AgX - Punchy", "Punchy", "AgX - Medium High Contrast"):
    try:
        vs.look = look
        break
    except Exception:
        pass

# ---------------- ceu fisico ----------------
world = bpy.data.worlds.new("Ceu")
sc.world = world
nodes_on(world)
nt = world.node_tree
nt.nodes.clear()
sky = nt.nodes.new("ShaderNodeTexSky")
for st in ("MULTIPLE_SCATTERING", "NISHITA", "SINGLE_SCATTERING"):
    try:
        sky.sky_type = st
        break
    except Exception:
        pass
tryset(sky, sun_disc=True, sun_size=math.radians(0.9), sun_intensity=1.0, altitude=20.0)
DUST = "dust_density" if hasattr(sky, "dust_density") else ("aerosol_density" if hasattr(sky, "aerosol_density") else None)
OZONE = "ozone_density" if hasattr(sky, "ozone_density") else None
AIR = "air_density" if hasattr(sky, "air_density") else None
# saturacao extra no fim da tarde (o AgX dessatura cores muito claras)
hs = nt.nodes.new("ShaderNodeHueSaturation")
bg = nt.nodes.new("ShaderNodeBackground")
out = nt.nodes.new("ShaderNodeOutputWorld")
nt.links.new(sky.outputs["Color"], hs.inputs["Color"])
nt.links.new(hs.outputs["Color"], bg.inputs["Color"])
nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
bg.inputs["Strength"].default_value = 0.25


def baixo(el):
    """0 com o sol alto, 1 com o sol no horizonte."""
    return max(0.0, min(1.0, (14.0 - el) / 14.0))


# ---------------- mar ----------------
bpy.ops.mesh.primitive_plane_add(size=2)
sea = bpy.context.object
sea.name = "Mar"
oc = sea.modifiers.new("Ocean", "OCEAN")
oc.geometry_mode = "GENERATE"
oc.resolution = 12
oc.spatial_size = 40
oc.repeat_x = oc.repeat_y = 16
oc.wave_scale = 0.55
oc.wave_scale_min = 0.01
oc.choppiness = 0.9
oc.wind_velocity = 7.5
oc.wave_alignment = 0.25
oc.wave_direction = math.radians(80)
oc.random_seed = 7
TILE = oc.spatial_size * oc.repeat_x
sea.location = (-TILE / 2, -90, 0)   # tiles crescem em +X/+Y a partir da origem


def water_mat(name, longe=False):
    m = bpy.data.materials.new(name)
    nodes_on(m)
    n, L = m.node_tree.nodes, m.node_tree.links
    p = n.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (0.004, 0.02, 0.03, 1)
    p.inputs["Roughness"].default_value = 0.06 if not longe else 0.09
    p.inputs["IOR"].default_value = 1.333
    geo = n.new("ShaderNodeNewGeometry")
    mp = n.new("ShaderNodeMapping")
    s = 0.6 if not longe else 0.05
    mp.inputs["Scale"].default_value = (s, s * 2.5, s)
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 4.0
    nz.inputs["Detail"].default_value = 12
    nz.inputs["Roughness"].default_value = 0.6
    bp = n.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.22 if not longe else 0.4
    bp.inputs["Distance"].default_value = 0.05
    L.new(geo.outputs["Position"], mp.inputs["Vector"])
    L.new(mp.outputs["Vector"], nz.inputs["Vector"])
    L.new(nz.outputs["Fac"], bp.inputs["Height"])
    L.new(bp.outputs["Normal"], p.inputs["Normal"])
    return m


sea.data.materials.append(water_mat("Agua do mar"))
bpy.ops.object.shade_smooth()
bpy.ops.mesh.primitive_plane_add(size=40000, location=(0, 0, -0.7))   # abaixo dos vales das ondas (senao aparece placa lisa)
far = bpy.context.object
far.name = "MarLonge"
far.data.materials.append(water_mat("Agua longe", longe=True))

# ---------------- nuvens volumetricas (cumulos esparsos) ----------------
if not args.sem_nuvens:
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 9000, 1900))
    nuv = bpy.context.object
    nuv.name = "Nuvens"
    nuv.scale = (26000, 18000, 900)
    m = bpy.data.materials.new("Nuvens cumulos")
    nodes_on(m)
    n, L = m.node_tree.nodes, m.node_tree.links
    n.remove(n.get("Principled BSDF"))
    o = n.get("Material Output")
    geo = n.new("ShaderNodeNewGeometry")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / 1500, 1 / 1500, 1 / 700)
    big = n.new("ShaderNodeTexNoise")          # onde ha nuvem (cobertura)
    big.inputs["Scale"].default_value = 1.0
    big.inputs["Detail"].default_value = 3
    det = n.new("ShaderNodeTexNoise")          # textura de couve-flor
    det.inputs["Scale"].default_value = 5.0
    det.inputs["Detail"].default_value = 8
    det.inputs["Roughness"].default_value = 0.55
    mix = n.new("ShaderNodeMath"); mix.operation = "MULTIPLY_ADD"; mix.inputs[1].default_value = 0.35
    # topo arredondado / base reta: altura relativa dentro do cubo
    sep = n.new("ShaderNodeSeparateXYZ")
    tco = n.new("ShaderNodeTexCoord")
    alt = n.new("ShaderNodeMapRange")            # z local -0.5..0.5 -> perfil vertical
    alt.inputs["From Min"].default_value = -0.5; alt.inputs["From Max"].default_value = 0.5
    alt.inputs["To Min"].default_value = 0.0; alt.inputs["To Max"].default_value = 1.0
    perfil = n.new("ShaderNodeFloatCurve")
    c = perfil.mapping.curves[0]
    c.points[0].location = (0.0, 0.0); c.points[1].location = (1.0, 0.0)
    c.points.new(0.08, 0.9); c.points.new(0.4, 0.75); c.points.new(0.85, 0.25)
    perfil.mapping.update()
    sub = n.new("ShaderNodeMath"); sub.operation = "SUBTRACT"
    cov = n.new("ShaderNodeMapRange")            # limiar -> densidade
    cov.inputs["From Min"].default_value = 0.0; cov.inputs["From Max"].default_value = 0.12
    cov.inputs["To Min"].default_value = 0.0; cov.inputs["To Max"].default_value = 0.012
    vol = n.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (1, 1, 1, 1)
    vol.inputs["Anisotropy"].default_value = 0.6
    L.new(geo.outputs["Position"], mp.inputs["Vector"])
    L.new(mp.outputs["Vector"], big.inputs["Vector"])
    L.new(mp.outputs["Vector"], det.inputs["Vector"])
    L.new(det.outputs["Fac"], mix.inputs[0])
    L.new(big.outputs["Fac"], mix.inputs[2])            # big + 0.35*det
    L.new(tco.outputs["Object"], sep.inputs["Vector"])
    L.new(sep.outputs["Z"], alt.inputs["Value"])
    L.new(alt.outputs["Result"], perfil.inputs["Value"])
    # densidade = (big + .35 det) - limiar, limiar maior em cima e embaixo
    lim = n.new("ShaderNodeMath"); lim.operation = "MULTIPLY_ADD"   # limiar = 1.22 - 0.4*perfil
    lim.inputs[1].default_value = -0.4
    lim.inputs[2].default_value = 1.22
    L.new(perfil.outputs["Value"], lim.inputs[0])
    L.new(mix.outputs["Value"], sub.inputs[0])
    L.new(lim.outputs["Value"], sub.inputs[1])
    L.new(sub.outputs["Value"], cov.inputs["Value"])
    L.new(cov.outputs["Result"], vol.inputs["Density"])
    L.new(vol.outputs["Volume"], o.inputs["Volume"])
    nuv.data.materials.append(m)
    nuv.visible_shadow = True

# ---------------- camera ----------------
cam_data = bpy.data.cameras.new("Cam")
cam_data.sensor_fit = "VERTICAL"
cam_data.sensor_height = 36
cam_data.clip_end = 60000
cam = bpy.data.objects.new("Cam", cam_data)
sc.collection.objects.link(cam)
sc.camera = cam

# ---------------- animacao a partir do plano ----------------
for f in range(1, N + 1):
    t = (f - 1) / FPS
    v = em(t)
    el = v["elev"]
    sky.sun_elevation = math.radians(el)
    sky.sun_rotation = math.radians(v["az"])
    sky.keyframe_insert("sun_elevation", frame=f)
    sky.keyframe_insert("sun_rotation", frame=f)
    lo = baixo(el)
    if DUST:
        setattr(sky, DUST, 1.0 + 3.0 * lo ** 3)
        sky.keyframe_insert(DUST, frame=f)
    if AIR:
        setattr(sky, AIR, 1.0 + 0.6 * lo ** 2)
        sky.keyframe_insert(AIR, frame=f)
    hs.inputs["Saturation"].default_value = 1.0 + 0.3 * lo ** 1.5
    hs.inputs["Saturation"].keyframe_insert("default_value", frame=f)
    vs.exposure = -1.5 + 2.4 * lo ** 1.6
    vs.keyframe_insert("exposure", frame=f)
    oc.time = 1.0 + t
    oc.keyframe_insert("time", frame=f)
    cam.location = (0, v["cam_y"], 2.2 + 0.4 * (v["cam_y"] + 60) / 6)
    cam.rotation_euler = (math.radians(90 + v["cam_pitch"]), 0, 0)
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_euler", frame=f)
    cam_data.lens = (cam_data.sensor_height / 2) / math.tan(math.radians(v["cam_fov"]) / 2)
    cam_data.keyframe_insert("lens", frame=f)

if args.save_blend:
    bpy.ops.wm.save_as_mainfile(filepath=args.save_blend)
if args.sem_render:
    sys.exit(0)

r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGB"
r.filepath = args.out
if args.anim:
    bpy.ops.render.render(animation=True)
else:
    f = args.frame or (round(args.t * FPS) + 1 if args.t is not None else 1)
    sc.frame_set(min(max(1, f), N))
    bpy.ops.render.render(write_still=True)
print("[ok] render concluido")
