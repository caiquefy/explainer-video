"""t05 — macro: pó cinza (cinza vulcanica) e pó branco (cal) caindo e se misturando numa massa
dentro de uma bacia de terracota; fundo escuro, luz de recorte quente."""
import sys, os, math, random
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path += [AQUI, os.path.dirname(AQUI)]
import bpy, bmesh
import comum as C, cr
from mathutils import Vector

a = C.iniciar("cycles", amostras=80, exposicao=0.0)
C.mundo_cor(a, (0.01, 0.008, 0.006), 1.0)


def jorro(nome, x, cor, semente, n=2600, larg=0.022, alto=1.4):
    """Coluna de graos que desce (objeto inteiro anima em Z); afina na queda."""
    rnd = random.Random(semente)
    bm = bmesh.new()
    for _ in range(n):
        z = rnd.uniform(0, alto)
        w = larg * (0.55 + 0.45 * rnd.random())
        c = Vector((x + rnd.gauss(0, w * 0.35), rnd.gauss(0, w * 0.35), z))
        r = rnd.uniform(0.0006, 0.0016)
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r)
        bmesh.ops.translate(bm, verts=res["verts"], vec=c)
    m = C.mat_principled(nome, **{"Base Color": (*cor, 1), "Roughness": 0.8})
    o = cr.objeto(nome, bm, m)
    for f, z in ((0, 0.18), (C.QUADROS + 1, 0.18 - 0.9)):
        o.location.z = z
        o.keyframe_insert("location", index=2, frame=f)
    for fc in _curvas(o):
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR"
    return o


def _curvas(o):
    ad = o.animation_data
    try:
        return list(ad.action.fcurves)
    except AttributeError:
        return [fc for lay in ad.action.layers for st in lay.strips for bag in st.channelbags for fc in bag.fcurves]


jorro("Cinza vulcanica", -0.035, (0.05, 0.048, 0.046), 1)
jorro("Cal", 0.035, (0.92, 0.9, 0.86), 2)

# bacia de terracota
bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=0.16, location=(0, 0, 0.12))
bac = bpy.context.object; bac.scale = (1, 1, 0.55)
bm = bmesh.new(); bm.from_mesh(bac.data)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z > 0.0], context="VERTS")
bm.to_mesh(bac.data); bm.free()
bac.modifiers.new("Esp", "SOLIDIFY").thickness = 0.012
cr.liso(bac, 60)
terr = C.mat_principled("Terracota", **{"Base Color": (0.55, 0.2, 0.09, 1), "Roughness": 0.75})
cr._ruido_cor(terr, (0.45, 0.16, 0.07), (0.62, 0.26, 0.12), escala=40)
bac.data.materials.append(terr)

# massa: cinza e branco em redemoinho (a textura gira)
bpy.ops.mesh.primitive_circle_add(vertices=96, radius=0.155, fill_type="NGON", location=(0, 0, 0.10))
massa = bpy.context.object
mm = C.mat_principled("Massa", **{"Roughness": 0.6})
nt = mm.node_tree; p = nt.nodes.get("Principled BSDF")
tc = nt.nodes.new("ShaderNodeTexCoord"); mpg = nt.nodes.new("ShaderNodeMapping")
nt.links.new(tc.outputs["Object"], mpg.inputs["Vector"])
for f, rz in ((0, 0.0), (C.QUADROS + 1, 2.2)):
    mpg.inputs["Rotation"].default_value = (0, 0, rz)
    mpg.inputs["Rotation"].keyframe_insert("default_value", frame=f)
wv = nt.nodes.new("ShaderNodeTexWave"); wv.wave_type = "RINGS"; wv.inputs["Scale"].default_value = 9.0
wv.inputs["Distortion"].default_value = 14.0; wv.inputs["Detail"].default_value = 6
nt.links.new(mpg.outputs["Vector"], wv.inputs["Vector"])
nt.links.new(cr.mix_cor(nt, (0.07, 0.065, 0.06), (0.8, 0.78, 0.74), wv.outputs["Fac"]), p.inputs["Base Color"])
bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.3
nt.links.new(wv.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
massa.data.materials.append(mm)

# mesa de pedra (esconde os graos que passariam abaixo da bacia)
bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 0, 0.034))
bpy.context.object.data.materials.append(cr.concreto("concrete_floor_02", escala=3.0, cor=(0.35, 0.3, 0.26), nome="Mesa"))
# poeira suspensa
C.nevoa(a, centro=(0, 0, 0.3), tamanho=(1.2, 1.2, 0.6), densidade=0.04, cor=(1, 0.9, 0.8), anisotropia=0.6)

cr.lampada(a, "Recorte", "AREA", (0.35, 0.45, 0.5), (0, 0, 0.18), 45, cor=(1.0, 0.72, 0.42), tam=0.3)
cr.lampada(a, "Chave", "AREA", (-0.5, -0.4, 0.45), (0, 0, 0.15), 22, cor=(1.0, 0.92, 0.82), tam=0.6)
foco = cr.foco_em(a, (0, 0, 0.18))
C.camera(a, [(0, (0.08, -0.62, 0.2), (0, 0, 0.2), 50), (1, (-0.06, -0.55, 0.16), (0, 0, 0.2), 52)], foco=foco, f_stop=2.8)
C.brilho(a, "FOG_GLOW", limiar=1.0, tamanho=7, forca=0.5)
C.finalizar(a, "t05-cinza-e-cal")
