"""Modulos comuns das tomadas de fundo (Blender 5.x, headless).

Cada tomada (curtos/blender/takes/tNN-*.py) faz:
    import comum as C
    a = C.iniciar(engine="eevee"|"cycles", amostras=64)
    ... monta a cena ...
    C.camera(a, chaves=[(0, pos, alvo, lente), (1, pos, alvo, lente)], foco=..., f_stop=...)
    C.finalizar(a, salvar_como="t01-sol-entre-nuvens")
e roda com:
    blender -b --factory-startup -P t01-....py -- --previa saida.png      (quadro do meio)
    blender -b --factory-startup -P t01-....py -- --anim pasta/f_         (72 quadros)
    blender -b --factory-startup -P t01-....py -- --anim pasta/f_ --rapido
        modo rapido: 540x960, so os quadros impares 1,3,...,73 (37 = 12 qps cobrindo os mesmos 3 s),
        sem motion blur do Eevee e com Vector Blur no compositor (passe de vetor). Depois o
        renderizar.ps1 -Rapido dobra para 24 qps com RIFE e amplia 2x com Real-ESRGAN.
Vinheta e grao entram no ffmpeg (renderizar.py), igual para todas.
"""
import bpy, sys, os, math, argparse
from mathutils import Vector, Matrix

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.dirname(AQUI))           # curtos/blender (biblioteca.py)
import biblioteca as bib                          # noqa: E402

FPS = 24
QUADROS = 72          # 3,0 s


def _args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--previa", default="")
    ap.add_argument("--anim", default="")
    ap.add_argument("--quadro", type=int, default=0)
    ap.add_argument("--amostras", type=int, default=0)
    ap.add_argument("--escala", type=int, default=100)
    ap.add_argument("--salvar-blend", action="store_true")
    ap.add_argument("--ini", type=int, default=0)
    ap.add_argument("--fim", type=int, default=0)
    ap.add_argument("--sem-blur", action="store_true")
    ap.add_argument("--rapido", action="store_true")
    ap.add_argument("--passo", type=int, default=2, help="modo rapido: renderiza 1 a cada N quadros (2 = 12 qps, 3 = 8 qps)")
    ap.add_argument("--leve", action="store_true", help="modo rapido: Eevee com menos amostras e volume mais grosso")
    return ap.parse_args(argv)


def tryset(obj, **kw):
    for k, v in kw.items():
        try:
            setattr(obj, k, v)
        except Exception as e:
            print(f"[aviso] {type(obj).__name__}.{k}: {e}")


def nodes_on(idb):
    try:
        idb.use_nodes = True
    except Exception:
        pass


class Ctx:
    pass


def iniciar(engine="eevee", amostras=64, look="AgX - Medium High Contrast", exposicao=0.0, motion_blur=True):
    a = Ctx()
    a.args = _args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = a.sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, QUADROS
    sc.render.fps = FPS
    r = sc.render
    r.resolution_x, r.resolution_y = 1080, 1920
    r.resolution_percentage = a.args.escala
    r.film_transparent = False
    amostras = a.args.amostras or amostras
    a.engine = engine
    if engine == "cycles":
        r.engine = "CYCLES"
        cy = sc.cycles
        cy.samples = amostras
        cy.use_adaptive_sampling = True
        cy.adaptive_threshold = 0.02
        cy.use_denoising = True
        tryset(cy, denoiser="OPTIX")
        cy.max_bounces = 8
        cy.glossy_bounces = 4
        cy.transmission_bounces = 8
        cy.volume_bounces = 1
        tryset(cy, volume_step_rate=6.0, volume_max_steps=128)
        cy.caustics_reflective = False
        cy.caustics_refractive = False
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dev
                try:
                    prefs.refresh_devices()
                except AttributeError:
                    prefs.get_devices()
                if any(d.type == dev for d in prefs.devices):
                    for d in prefs.devices:
                        d.use = d.type == dev
                    cy.device = "GPU"
                    break
            except Exception as e:
                print("[gpu]", e)
    else:
        for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
            try:
                r.engine = eng
                break
            except Exception:
                pass
        ee = sc.eevee
        tryset(ee, taa_render_samples=amostras, use_raytracing=True, use_shadows=True,
               use_volumetric_shadows=True, volumetric_tile_size="4", volumetric_samples=96,
               volumetric_shadow_samples=24, volumetric_start=0.1, volumetric_end=2000.0)
        tryset(ee, shadow_pool_size="1024")
        tryset(ee, ray_tracing_method="SCREEN")
    a.vetor_blur = bool(a.args.rapido and motion_blur and not a.args.sem_blur)
    if a.args.rapido:
        r.resolution_x, r.resolution_y = 540, 960
        sc.frame_step = max(1, a.args.passo)  # 2: 1,3,...,73 (12 qps); 3: 1,4,...,73 (8 qps)
        sc.frame_end = QUADROS + 1           # ate 73 (o RIFE precisa do quadro final para interpolar o 72)
        motion_blur = False                  # trocado pelo Vector Blur no compositor
        sc.view_layers[0].use_pass_vector = a.vetor_blur
        sc.view_layers[0].use_pass_z = a.vetor_blur
    r.use_motion_blur = motion_blur and not a.args.sem_blur
    tryset(r, motion_blur_shutter=0.5)
    vs = sc.view_settings
    tryset(vs, view_transform="AgX")
    for lk in (look, look.replace("AgX - ", ""), "AgX - Medium High Contrast"):
        try:
            vs.look = lk
            break
        except Exception:
            pass
    vs.exposure = exposicao
    a.mundo = None
    return a


# ---------------- interpolacao suave ----------------
def suave(u):
    u = max(0.0, min(1.0, u))
    return u * u * u * (u * (6 * u - 15) + 10)      # smootherstep


def keys_suaves(idb, path, frames):
    """Deixa as chaves BEZIER com alcas automaticas (ease in/out)."""
    ad = idb.animation_data
    if not ad or not ad.action:
        return
    try:
        curvas = ad.action.fcurves
    except AttributeError:
        curvas = [fc for lay in ad.action.layers for st in lay.strips for bag in st.channelbags for fc in bag.fcurves]
    for fc in curvas:
        if fc.data_path.startswith(path) or not path:
            for k in fc.keyframe_points:
                k.interpolation = "BEZIER"
                k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"


# ---------------- camera ----------------
def camera(a, chaves, foco=None, f_stop=0.0, sensor=36.0, roll=None, tremor=0.0):
    """chaves: lista de (u 0..1, posicao, alvo, lente_mm). Interpola com smootherstep por quadro
    (curva continua, sem paradas bruscas). foco: objeto ou distancia (m) para DOF; f_stop 0 = sem DOF.
    roll: (graus inicio, graus fim) opcional. tremor: amplitude (m) de leve camera na mao."""
    sc = a.sc
    cd = bpy.data.cameras.new("Cam")
    cd.sensor_fit = "VERTICAL"
    cd.sensor_height = sensor
    cd.clip_start = 0.05
    cd.clip_end = 200000
    cam = bpy.data.objects.new("Cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    if f_stop:
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = f_stop
        if isinstance(foco, (int, float)):
            cd.dof.focus_distance = foco
        elif foco is not None:
            cd.dof.focus_object = foco
    us = [c[0] for c in chaves]

    def lerp_chaves(u):
        if u <= us[0]:
            return chaves[0][1:]
        for i in range(len(chaves) - 1):
            if us[i] <= u <= us[i + 1]:
                w = suave((u - us[i]) / max(1e-9, us[i + 1] - us[i]))
                p0, t0, l0 = chaves[i][1:]
                p1, t1, l1 = chaves[i + 1][1:]
                return (Vector(p0).lerp(Vector(p1), w), Vector(t0).lerp(Vector(t1), w), l0 + (l1 - l0) * w)
        return chaves[-1][1:]

    # mais quadros que o render para o motion blur ter subquadros consistentes
    for f in range(0, QUADROS + 2):
        u = (f - 1) / (QUADROS - 1)
        u_lin = max(0.0, min(1.0, u))
        pos, alvo, lente = lerp_chaves(u_lin)
        pos = Vector(pos)
        if tremor:
            t = f / FPS
            pos = pos + Vector((math.sin(t * 2.1) * tremor, math.sin(t * 1.3 + 1) * tremor * 0.6, math.sin(t * 1.7 + 2) * tremor * 0.8))
        d = (Vector(alvo) - pos).normalized()
        rot = d.to_track_quat("-Z", "Y").to_matrix().to_4x4()
        if roll:
            rr = math.radians(roll[0] + (roll[1] - roll[0]) * suave(u_lin))
            rot = rot @ Matrix.Rotation(rr, 4, "Z")
        cam.matrix_world = Matrix.Translation(pos) @ rot
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_euler", frame=f)
        cd.lens = lente
        cd.keyframe_insert("lens", frame=f)
    a.cam = cam
    return cam


# ---------------- ceu fisico + sol ----------------
def dir_sol(elev, az):
    e, z = math.radians(elev), math.radians(az)
    return Vector((math.sin(z) * math.cos(e), math.cos(z) * math.cos(e), math.sin(e)))


def ceu(a, elev, az, forca=0.25, poeira=1.0, ar=1.0, saturacao=1.0, disco=True):
    w = bpy.data.worlds.new("Ceu")
    a.sc.world = w
    nodes_on(w)
    nt = w.node_tree
    nt.nodes.clear()
    sky = nt.nodes.new("ShaderNodeTexSky")
    for st in ("MULTIPLE_SCATTERING", "NISHITA"):
        try:
            sky.sky_type = st
            break
        except Exception:
            pass
    tryset(sky, sun_disc=disco, sun_size=math.radians(0.9), sun_intensity=1.0, altitude=20.0,
           sun_elevation=math.radians(elev), sun_rotation=math.radians(az))
    for nome, val in (("dust_density", poeira), ("aerosol_density", poeira), ("air_density", ar)):
        if hasattr(sky, nome):
            tryset(sky, **{nome: val})
    hs = nt.nodes.new("ShaderNodeHueSaturation")
    hs.inputs["Saturation"].default_value = saturacao
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = forca
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(sky.outputs["Color"], hs.inputs["Color"])
    nt.links.new(hs.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    a.mundo, a.sky, a.bg = w, sky, bg
    return sky


def mundo_cor(a, cor=(0.0, 0.0, 0.0), forca=1.0, volume=None):
    w = bpy.data.worlds.new("Fundo")
    a.sc.world = w
    nodes_on(w)
    bg = w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (*cor, 1)
    bg.inputs["Strength"].default_value = forca
    a.mundo = w
    return w


def sol_lampada(a, elev, az, forca=4.0, cor=(1, 1, 1), angulo=0.6):
    ld = bpy.data.lights.new("Sol", "SUN")
    ld.energy = forca
    ld.color = cor
    ld.angle = math.radians(angulo)
    tryset(ld, use_shadow=True)
    o = bpy.data.objects.new("Sol", ld)
    a.sc.collection.objects.link(o)
    d = dir_sol(elev, az)
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    return o


# ---------------- materiais ----------------
def mat_principled(nome, **vals):
    m = bpy.data.materials.new(nome)
    nodes_on(m)
    p = m.node_tree.nodes.get("Principled BSDF")
    for k, v in vals.items():
        try:
            p.inputs[k].default_value = v
        except Exception as e:
            print("[aviso] input", k, e)
    return m


def mat_emissao(nome, cor, forca):
    m = bpy.data.materials.new(nome)
    nodes_on(m)
    n = m.node_tree.nodes
    n.remove(n.get("Principled BSDF"))
    em = n.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*cor[:3], 1)
    em.inputs["Strength"].default_value = forca
    m.node_tree.links.new(em.outputs["Emission"], n.get("Material Output").inputs["Surface"])
    return m


def mat_agua(nome="Agua do mar", rug=0.06, bump=0.22, escala=0.6):
    m = bpy.data.materials.new(nome)
    nodes_on(m)
    n, L = m.node_tree.nodes, m.node_tree.links
    p = n.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (0.004, 0.02, 0.03, 1)
    p.inputs["Roughness"].default_value = rug
    p.inputs["IOR"].default_value = 1.333
    geo = n.new("ShaderNodeNewGeometry")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (escala, escala * 2.5, escala)
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 4.0
    nz.inputs["Detail"].default_value = 12
    bp = n.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = bump
    bp.inputs["Distance"].default_value = 0.05
    L.new(geo.outputs["Position"], mp.inputs["Vector"])
    L.new(mp.outputs["Vector"], nz.inputs["Vector"])
    L.new(nz.outputs["Fac"], bp.inputs["Height"])
    L.new(bp.outputs["Normal"], p.inputs["Normal"])
    return m


# ---------------- mar ----------------
def mar(a, centro=(0, 230), tile=40, rep=16, res=12, escala=0.55, chop=0.9, vento=7.5, longe=True):
    bpy.ops.mesh.primitive_plane_add(size=2)
    o = bpy.context.object
    o.name = "Mar"
    oc = o.modifiers.new("Ocean", "OCEAN")
    oc.geometry_mode = "GENERATE"
    oc.resolution = res
    oc.spatial_size = tile
    oc.repeat_x = oc.repeat_y = rep
    oc.wave_scale = escala
    oc.wave_scale_min = 0.01
    oc.choppiness = chop
    oc.wind_velocity = vento
    oc.wave_alignment = 0.25
    oc.wave_direction = math.radians(80)
    oc.random_seed = 7
    T = tile * rep
    o.location = (centro[0] - T / 2, centro[1] - T / 2, 0)
    for f in (0, QUADROS + 1):
        oc.time = 1.0 + f / FPS
        oc.keyframe_insert("time", frame=f)
    keys_suaves(o, "", None)
    ad = o.animation_data
    o.data.materials.append(mat_agua())
    bpy.ops.object.shade_smooth()
    if longe:
        bpy.ops.mesh.primitive_plane_add(size=60000, location=(0, 0, -0.7))
        f = bpy.context.object
        f.name = "MarLonge"
        f.data.materials.append(mat_agua("Agua longe", rug=0.09, bump=0.4, escala=0.05))
    return o


# ---------------- nuvens volumetricas ----------------
def nuvens(a, centro=(0, 6000, 1900), tamanho=(26000, 18000, 900), escala=1500, densidade=0.012,
           limiar=1.22, cobertura=0.4, anisotropia=0.6, cor=(1, 1, 1), deriva=(0, 0, 0)):
    """Cumulos procedurais num cubo. limiar menor = mais nuvem. deriva: deslocamento (m) da textura em 3 s."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=centro)
    o = bpy.context.object
    o.name = "Nuvens"
    o.scale = tamanho
    m = bpy.data.materials.new("Nuvens")
    nodes_on(m)
    n, L = m.node_tree.nodes, m.node_tree.links
    n.remove(n.get("Principled BSDF"))
    out = n.get("Material Output")
    geo = n.new("ShaderNodeNewGeometry")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / escala, 1 / escala, 1 / (escala * 0.47))
    big = n.new("ShaderNodeTexNoise"); big.inputs["Scale"].default_value = 1.0; big.inputs["Detail"].default_value = 3
    det = n.new("ShaderNodeTexNoise"); det.inputs["Scale"].default_value = 5.0; det.inputs["Detail"].default_value = 8
    det.inputs["Roughness"].default_value = 0.55
    mix = n.new("ShaderNodeMath"); mix.operation = "MULTIPLY_ADD"; mix.inputs[1].default_value = 0.35
    tco = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    alt = n.new("ShaderNodeMapRange")
    alt.inputs["From Min"].default_value = -0.5; alt.inputs["From Max"].default_value = 0.5
    perfil = n.new("ShaderNodeFloatCurve")
    c = perfil.mapping.curves[0]
    c.points[0].location = (0.0, 0.0); c.points[1].location = (1.0, 0.0)
    c.points.new(0.08, 0.9); c.points.new(0.4, 0.75); c.points.new(0.85, 0.25)
    perfil.mapping.update()
    lim = n.new("ShaderNodeMath"); lim.operation = "MULTIPLY_ADD"
    lim.inputs[1].default_value = -cobertura; lim.inputs[2].default_value = limiar
    sub = n.new("ShaderNodeMath"); sub.operation = "SUBTRACT"
    cov = n.new("ShaderNodeMapRange")
    cov.inputs["From Min"].default_value = 0.0; cov.inputs["From Max"].default_value = 0.12
    cov.inputs["To Min"].default_value = 0.0; cov.inputs["To Max"].default_value = densidade
    vol = n.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (*cor, 1)
    vol.inputs["Anisotropy"].default_value = anisotropia
    L.new(geo.outputs["Position"], mp.inputs["Vector"])
    L.new(mp.outputs["Vector"], big.inputs["Vector"])
    L.new(mp.outputs["Vector"], det.inputs["Vector"])
    L.new(det.outputs["Fac"], mix.inputs[0]); L.new(big.outputs["Fac"], mix.inputs[2])
    L.new(tco.outputs["Object"], sep.inputs["Vector"]); L.new(sep.outputs["Z"], alt.inputs["Value"])
    L.new(alt.outputs["Result"], perfil.inputs["Value"]); L.new(perfil.outputs["Value"], lim.inputs[0])
    L.new(mix.outputs["Value"], sub.inputs[0]); L.new(lim.outputs["Value"], sub.inputs[1])
    L.new(sub.outputs["Value"], cov.inputs["Value"]); L.new(cov.outputs["Result"], vol.inputs["Density"])
    L.new(vol.outputs["Volume"], out.inputs["Volume"])
    o.data.materials.append(m)
    if any(deriva):
        for f, k in ((0, 0.0), (QUADROS + 1, 1.0)):
            mp.inputs["Location"].default_value = (deriva[0] * k / escala, deriva[1] * k / escala, deriva[2] * k / escala)
            mp.inputs["Location"].keyframe_insert("default_value", frame=f)
    return o


def nevoa(a, centro=(0, 0, 0), tamanho=(200, 200, 60), densidade=0.003, cor=(0.8, 0.9, 1.0), anisotropia=0.7):
    bpy.ops.mesh.primitive_cube_add(size=1, location=centro)
    o = bpy.context.object
    o.name = "Nevoa"
    o.scale = tamanho
    m = bpy.data.materials.new("Nevoa")
    nodes_on(m)
    n = m.node_tree.nodes
    n.remove(n.get("Principled BSDF"))
    vol = n.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (*cor, 1)
    vol.inputs["Density"].default_value = densidade
    vol.inputs["Anisotropy"].default_value = anisotropia
    m.node_tree.links.new(vol.outputs["Volume"], n.get("Material Output").inputs["Volume"])
    o.data.materials.append(m)
    return o


def pontos(a, n, caixa_min, caixa_max, raio, material, semente=1, nome="Particulas"):
    """n esferinhas aleatorias (deterministicas) numa so malha."""
    import random, bmesh
    rnd = random.Random(semente)
    bm = bmesh.new()
    for _ in range(n):
        c = Vector([rnd.uniform(caixa_min[i], caixa_max[i]) for i in range(3)])
        r = raio * rnd.uniform(0.5, 1.4)
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r)
        bmesh.ops.translate(bm, verts=res["verts"], vec=c)
    me = bpy.data.meshes.new(nome)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(nome, me)
    a.sc.collection.objects.link(o)
    o.data.materials.append(material)
    return o


# ---------------- brilho (glare) no compositor ----------------
def _glare(tree, entrada, tipo, **vals):
    gl = tree.nodes.new("CompositorNodeGlare")
    vals = dict(Type=tipo.replace("_", " ").title(), **vals)
    for nome, val in vals.items():
        try:
            gl.inputs[nome].default_value = val
        except Exception as e:
            print("[aviso] glare", nome, e)
    tree.links.new(entrada, gl.inputs["Image"])
    return gl.outputs["Image"]


def brilho(a, tipo="FOG_GLOW", limiar=1.0, tamanho=7, forca=1.0, raios=None):
    """Fog glow suave; raios=(x, y, forca) acrescenta 'sun beams' saindo do ponto (0..1 da tela)."""
    sc = a.sc
    try:
        tree = bpy.data.node_groups.new("Comp", "CompositorNodeTree")
        sc.compositing_node_group = tree
        tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        rl = tree.nodes.new("CompositorNodeRLayers")
        out = tree.nodes.new("NodeGroupOutput")
        img = _glare(tree, rl.outputs["Image"], tipo, Threshold=limiar, Size=tamanho, Strength=forca)
        if raios:
            img = _glare(tree, img, "SUN_BEAMS", Threshold=raios[3] if len(raios) > 3 else 1.0,
                         Strength=raios[2], **{"Sun Position": (raios[0], raios[1])})
        tree.links.new(img, out.inputs[0])
        print("[comp] glare ok")
    except Exception as e:
        print("[aviso] compositor:", e)


# ---------------- vector blur (modo rapido) ----------------
def vetor_blur(a, amostras=16, obturador=0.5):
    """Motion blur no compositor a partir do passe de vetor. obturador 0.5 = o mesmo 180 graus do
    motion blur do Eevee no modo normal (motion_blur_shutter=0.5); a velocidade do passe e medida na
    linha do tempo de 24 qps, entao o pulo de quadros do modo rapido nao muda a quantidade de blur."""
    sc = a.sc
    try:
        tree = getattr(sc, "compositing_node_group", None)
        if tree is None:
            tree = bpy.data.node_groups.new("Comp", "CompositorNodeTree")
            sc.compositing_node_group = tree
            tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
            rl = tree.nodes.new("CompositorNodeRLayers")
            out = tree.nodes.new("NodeGroupOutput")
            tree.links.new(rl.outputs["Image"], out.inputs[0])
        rl = next(n for n in tree.nodes if n.bl_idname == "CompositorNodeRLayers")
        vb = tree.nodes.new("CompositorNodeVecBlur")
        vb.inputs["Samples"].default_value = amostras
        vb.inputs["Shutter"].default_value = obturador
        destinos = [l.to_socket for l in tree.links if l.from_socket == rl.outputs["Image"]]
        for l in [l for l in tree.links if l.from_socket == rl.outputs["Image"]]:
            tree.links.remove(l)
        tree.links.new(rl.outputs["Image"], vb.inputs["Image"])
        tree.links.new(rl.outputs["Depth"], vb.inputs["Depth"])
        tree.links.new(rl.outputs["Vector"], vb.inputs["Speed"])
        for d in destinos:
            tree.links.new(vb.outputs["Image"], d)
        print("[comp] vector blur ok")
    except Exception as e:
        print("[aviso] vector blur:", e)


# ---------------- saida ----------------
LEVE = {"taa": 20, "vol": 48, "vol_sombra": 12}   # tetos do --leve (Eevee)


def aplicar_leve(a):
    """--leve: corta amostras do Eevee e engrossa o volume. Roda no fim, depois dos ajustes da tomada."""
    if a.engine == "cycles":
        a.sc.cycles.samples = min(a.sc.cycles.samples, 64)
        return
    ee = a.sc.eevee
    tryset(ee, taa_render_samples=min(ee.taa_render_samples, LEVE["taa"]))
    tryset(ee, volumetric_samples=min(ee.volumetric_samples, LEVE["vol"]))
    tryset(ee, volumetric_shadow_samples=min(ee.volumetric_shadow_samples, LEVE["vol_sombra"]))
    if str(ee.volumetric_tile_size) in ("1", "2"):
        tryset(ee, volumetric_tile_size="4")
    print(f"[leve] taa {ee.taa_render_samples}  volume {ee.volumetric_samples}  tile {ee.volumetric_tile_size}")


def finalizar(a, salvar_como=None):
    sc, args = a.sc, a.args
    if args.rapido and args.leve:
        aplicar_leve(a)
    if getattr(a, "vetor_blur", False):
        vetor_blur(a)
    if salvar_como:
        dest = os.path.join(str(bib.LIB), "cenas-base", "takes", f"{salvar_como}.blend")
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if args.salvar_blend:
            bpy.ops.wm.save_as_mainfile(filepath=dest, copy=True)
            print("[blend]", dest)
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    if args.previa:
        sc.frame_set(args.quadro or QUADROS // 2)
        sc.render.filepath = args.previa
        bpy.ops.render.render(write_still=True)
    elif args.anim:
        sc.render.filepath = args.anim
        if args.ini:
            sc.frame_start = args.ini
        if args.fim:
            sc.frame_end = args.fim
        bpy.ops.render.render(animation=True)
    print("[ok]")
