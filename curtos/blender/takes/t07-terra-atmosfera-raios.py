"""t07 — a Terra vista do espaco: continentes e oceanos (textura NASA), nuvens em camada separada,
borda da atmosfera brilhando azul, sol de lado com o terminador alaranjado (por do sol visto de cima),
estrelas sutis; camera desliza ao longo da borda. Texturas na Biblioteca (dominio publico)."""
import sys, os, math; sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import bpy
import comum as C
from mathutils import Vector

a = C.iniciar("cycles", amostras=48, exposicao=0.0)
TEX = os.path.join(str(C.bib.LIB), "texturas", "planetas", "terra-nasa")
R = 6.371
SOL = Vector((1.0, 0.25, 0.25)).normalized()     # luz vindo da direita, um pouco de tras


def no(nt, tipo, **inp):
    n = nt.nodes.new(tipo)
    for k, v in inp.items():
        n.inputs[k].default_value = v
    return n


def esfera(nome, raio, seg=256):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=raio, segments=seg, ring_count=seg // 2)
    o = bpy.context.object; o.name = nome
    bpy.ops.object.shade_smooth()
    return o


def fator_sol(nt, L, a0, a1):
    """MapRange de dot(normal, SOL): a0 -> 0, a1 -> 1."""
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    dot = nt.nodes.new("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"; dot.inputs[1].default_value = SOL
    L.new(geo.outputs["Normal"], dot.inputs[0])
    mr = no(nt, "ShaderNodeMapRange", **{"From Min": a0, "From Max": a1})
    L.new(dot.outputs["Value"], mr.inputs["Value"])
    return mr.outputs["Result"], dot.outputs["Value"]


# ---- estrelas sutis
w = C.mundo_cor(a, (0, 0, 0), 1.0)
nt, L = w.node_tree, w.node_tree.links
bg = nt.nodes.get("Background")
vor = no(nt, "ShaderNodeTexVoronoi", Scale=900.0)
mr = no(nt, "ShaderNodeMapRange", **{"From Min": 0.0, "From Max": 0.035, "To Min": 3.0, "To Max": 0.0})
L.new(vor.outputs["Distance"], mr.inputs["Value"])
cut = no(nt, "ShaderNodeMath"); cut.operation = "MULTIPLY"
nz = no(nt, "ShaderNodeTexNoise", Scale=40.0)
gt = no(nt, "ShaderNodeMath"); gt.operation = "GREATER_THAN"; gt.inputs[1].default_value = 0.55
L.new(nz.outputs["Fac"], gt.inputs[0]); L.new(mr.outputs["Result"], cut.inputs[0]); L.new(gt.outputs["Value"], cut.inputs[1])
L.new(cut.outputs["Value"], bg.inputs["Strength"])
bg.inputs["Color"].default_value = (0.85, 0.9, 1.0, 1)

# ---- superficie
terra = esfera("Terra", R)
m = bpy.data.materials.new("Terra"); C.nodes_on(m)
nt, L = m.node_tree, m.node_tree.links
p = nt.nodes.get("Principled BSDF")
tc = nt.nodes.new("ShaderNodeTexCoord")
dia = nt.nodes.new("ShaderNodeTexImage"); dia.image = bpy.data.images.load(os.path.join(TEX, "terra_dia_4096.jpg"))
noite = nt.nodes.new("ShaderNodeTexImage"); noite.image = bpy.data.images.load(os.path.join(TEX, "terra_noite_4096.jpg"))
L.new(tc.outputs["UV"], dia.inputs["Vector"]); L.new(tc.outputs["UV"], noite.inputs["Vector"])
# realce de cor (a textura vem apagada) + tom laranja perto do terminador
hs = no(nt, "ShaderNodeHueSaturation", Saturation=1.25, Value=1.25)
L.new(dia.outputs["Color"], hs.inputs["Color"])
term, dotv = fator_sol(nt, L, 0.28, 0.0)              # 1 perto do terminador / noite, 0 no dia pleno
mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
mix.inputs["B"].default_value = (1.0, 0.55, 0.3, 1)
f2 = no(nt, "ShaderNodeMath"); f2.operation = "MULTIPLY"; f2.inputs[1].default_value = 0.85
L.new(term, f2.inputs[0]); L.new(f2.outputs["Value"], mix.inputs["Factor"])
L.new(hs.outputs["Color"], mix.inputs["A"]); L.new(mix.outputs["Result"], p.inputs["Base Color"])
# oceano liso (brilho especular do sol), terra aspera
sep = nt.nodes.new("ShaderNodeSeparateColor"); L.new(dia.outputs["Color"], sep.inputs["Color"])
oce = no(nt, "ShaderNodeMath"); oce.operation = "SUBTRACT"
L.new(sep.outputs["Blue"], oce.inputs[0]); L.new(sep.outputs["Red"], oce.inputs[1])
rug = no(nt, "ShaderNodeMapRange", **{"From Min": 0.0, "From Max": 0.1, "To Min": 0.8, "To Max": 0.32})
L.new(oce.outputs["Value"], rug.inputs["Value"]); L.new(rug.outputs["Result"], p.inputs["Roughness"])
# luzes das cidades so na noite
noct, _ = fator_sol(nt, L, 0.02, -0.15)
bw = nt.nodes.new("ShaderNodeRGBToBW"); L.new(noite.outputs["Color"], bw.inputs["Color"])
em = no(nt, "ShaderNodeMath"); em.operation = "MULTIPLY"
L.new(bw.outputs["Val"], em.inputs[0]); L.new(noct, em.inputs[1])
em2 = no(nt, "ShaderNodeMath"); em2.operation = "MULTIPLY"; em2.inputs[1].default_value = 2.5
L.new(em.outputs["Value"], em2.inputs[0])
p.inputs["Emission Color"].default_value = (1.0, 0.65, 0.3, 1)
L.new(em2.outputs["Value"], p.inputs["Emission Strength"])
terra.data.materials.append(m)

# ---- nuvens: camada separada, finas e com estrutura (ruido fbm deformado)
nuv = esfera("Nuvens", R * 1.006)
mn = bpy.data.materials.new("Nuvens Terra"); C.nodes_on(mn)
nt, L = mn.node_tree, mn.node_tree.links
p = nt.nodes.get("Principled BSDF"); p.inputs["Base Color"].default_value = (1, 1, 1, 1); p.inputs["Roughness"].default_value = 0.95
tco = nt.nodes.new("ShaderNodeTexCoord")
warp = no(nt, "ShaderNodeTexNoise", Scale=2.0, Detail=4.0)
L.new(tco.outputs["Object"], warp.inputs["Vector"])
mixv = nt.nodes.new("ShaderNodeMix"); mixv.data_type = "VECTOR"; mixv.inputs["Factor"].default_value = 0.35
L.new(tco.outputs["Object"], mixv.inputs["A"]); L.new(warp.outputs["Color"], mixv.inputs["B"])
nz = no(nt, "ShaderNodeTexNoise", Scale=1.6, Detail=15.0, Roughness=0.68, Lacunarity=2.2)
L.new(mixv.outputs["Result"], nz.inputs["Vector"])
cr = no(nt, "ShaderNodeMapRange", **{"From Min": 0.52, "From Max": 0.72, "To Max": 0.9})
L.new(nz.outputs["Fac"], cr.inputs["Value"]); L.new(cr.outputs["Result"], p.inputs["Alpha"])
nuv.data.materials.append(mn)
nuv.visible_shadow = True

# ---- atmosfera: casca com brilho de borda (fresnel) azul no dia, laranja no terminador, apagada na noite
atm = esfera("Atmosfera", R * 1.028, seg=192)
ma = bpy.data.materials.new("Atmosfera"); C.nodes_on(ma)
nt, L = ma.node_tree, ma.node_tree.links
nt.nodes.remove(nt.nodes.get("Principled BSDF"))
out = nt.nodes.get("Material Output")
lw = no(nt, "ShaderNodeLayerWeight", Blend=0.35)
pw = no(nt, "ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 3.0
L.new(lw.outputs["Facing"], pw.inputs[0])
lado, dotv = fator_sol(nt, L, -0.25, 0.35)
fx = no(nt, "ShaderNodeMath"); fx.operation = "MULTIPLY"
L.new(pw.outputs["Value"], fx.inputs[0]); L.new(lado, fx.inputs[1])
corr = nt.nodes.new("ShaderNodeValToRGB")
cr_ = corr.color_ramp
cr_.elements[0].position = 0.0; cr_.elements[0].color = (1.0, 0.35, 0.08, 1)
cr_.elements[1].position = 0.55; cr_.elements[1].color = (0.12, 0.38, 1.0, 1)
pos = no(nt, "ShaderNodeMapRange", **{"From Min": -0.1, "From Max": 0.45})
L.new(dotv, pos.inputs["Value"]); L.new(pos.outputs["Result"], corr.inputs["Fac"])
emi = no(nt, "ShaderNodeEmission")
L.new(corr.outputs["Color"], emi.inputs["Color"])
st = no(nt, "ShaderNodeMath"); st.operation = "MULTIPLY"; st.inputs[1].default_value = 9.0
L.new(fx.outputs["Value"], st.inputs[0]); L.new(st.outputs["Value"], emi.inputs["Strength"])
tr = no(nt, "ShaderNodeBsdfTransparent")
add = nt.nodes.new("ShaderNodeAddShader")
L.new(tr.outputs[0], add.inputs[0]); L.new(emi.outputs[0], add.inputs[1])
L.new(add.outputs[0], out.inputs["Surface"])
atm.data.materials.append(ma)
atm.visible_shadow = False

ld = bpy.data.lights.new("Sol", "SUN"); ld.energy = 4.0; ld.angle = math.radians(0.53)
so = bpy.data.objects.new("Sol", ld); a.sc.collection.objects.link(so)
so.rotation_euler = SOL.to_track_quat("Z", "Y").to_euler()
for f, z in ((0, 200.0), (C.QUADROS + 1, 202.0)):
    terra.rotation_euler.z = math.radians(z); terra.keyframe_insert("rotation_euler", index=2, frame=f)
    nuv.rotation_euler.z = math.radians(z + 0.6); nuv.keyframe_insert("rotation_euler", index=2, frame=f)

# camera: Terra ocupando a parte de baixo, borda curva no alto, desliza lateralmente
C.camera(a, [(0, (-2.0, -15.5, 5.2), (0.6, 0, 3.6), 30), (1, (1.2, -15.6, 5.0), (1.4, 0, 3.4), 31)])
C.brilho(a, "FOG_GLOW", limiar=1.0, tamanho=7, forca=0.5)
C.finalizar(a, "t07-terra-atmosfera-raios")
