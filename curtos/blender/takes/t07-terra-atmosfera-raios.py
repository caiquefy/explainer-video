"""t07 — a Terra vista do espaco, camada fina de atmosfera brilhando azul na borda, terminador dia/noite;
camera desliza ao longo da borda. Texturas: NASA (dominio publico) na Biblioteca."""
import sys, os, math; sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import bpy
import comum as C
from mathutils import Vector

a = C.iniciar("cycles", amostras=32, exposicao=0.0)
C.tryset(a.sc.cycles, volume_step_rate=2.0, volume_max_steps=256)
TEX = os.path.join(str(C.bib.LIB), "texturas", "planetas", "terra-nasa")
R = 6.371
SOL = Vector((-0.95, 0.1, 0.3)).normalized()      # de onde vem a luz

# ceu de estrelas
w = C.mundo_cor(a, (0, 0, 0), 1.0)
n, L = w.node_tree.nodes, w.node_tree.links
bg = n.get("Background")
vor = n.new("ShaderNodeTexVoronoi"); vor.inputs["Scale"].default_value = 420
vor.feature = "F1"
mr = n.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.0; mr.inputs["From Max"].default_value = 0.06
mr.inputs["To Min"].default_value = 1.6; mr.inputs["To Max"].default_value = 0.0
L.new(vor.outputs["Distance"], mr.inputs["Value"]); L.new(mr.outputs["Result"], bg.inputs["Strength"])
bg.inputs["Color"].default_value = (0.85, 0.9, 1.0, 1)

def esfera(nome, raio, seg=256):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=raio, segments=seg, ring_count=seg // 2)
    o = bpy.context.object; o.name = nome
    bpy.ops.object.shade_smooth()
    return o

terra = esfera("Terra", R)
m = bpy.data.materials.new("Terra"); C.nodes_on(m)
n, L = m.node_tree.nodes, m.node_tree.links
p = n.get("Principled BSDF")
tc = n.new("ShaderNodeTexCoord")
dia = n.new("ShaderNodeTexImage"); dia.image = bpy.data.images.load(os.path.join(TEX, "terra_dia_4096.jpg"))
noite = n.new("ShaderNodeTexImage"); noite.image = bpy.data.images.load(os.path.join(TEX, "terra_noite_4096.jpg"))
L.new(tc.outputs["UV"], dia.inputs["Vector"]); L.new(tc.outputs["UV"], noite.inputs["Vector"])
L.new(dia.outputs["Color"], p.inputs["Base Color"])
# oceano mais liso (pelo azul da textura), terra mais aspera
sep = n.new("ShaderNodeSeparateColor"); L.new(dia.outputs["Color"], sep.inputs["Color"])
oce = n.new("ShaderNodeMath"); oce.operation = "SUBTRACT"
L.new(sep.outputs["Blue"], oce.inputs[0]); L.new(sep.outputs["Red"], oce.inputs[1])
rug = n.new("ShaderNodeMapRange"); rug.inputs["From Min"].default_value = 0.0; rug.inputs["From Max"].default_value = 0.12
rug.inputs["To Min"].default_value = 0.75; rug.inputs["To Max"].default_value = 0.28
L.new(oce.outputs["Value"], rug.inputs["Value"]); L.new(rug.outputs["Result"], p.inputs["Roughness"])
# luzes das cidades so no lado noturno
geo = n.new("ShaderNodeNewGeometry")
dot = n.new("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"; dot.inputs[1].default_value = SOL
L.new(geo.outputs["Normal"], dot.inputs[0])
lado = n.new("ShaderNodeMapRange"); lado.inputs["From Min"].default_value = 0.05; lado.inputs["From Max"].default_value = -0.15
L.new(dot.outputs["Value"], lado.inputs["Value"])
mul = n.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
bw = n.new("ShaderNodeRGBToBW"); L.new(noite.outputs["Color"], bw.inputs["Color"])
L.new(bw.outputs["Val"], mul.inputs[0]); L.new(lado.outputs["Result"], mul.inputs[1])
em = n.new("ShaderNodeMath"); em.operation = "MULTIPLY"; em.inputs[1].default_value = 6.0
L.new(mul.outputs["Value"], em.inputs[0])
p.inputs["Emission Color"].default_value = (1.0, 0.62, 0.28, 1)
L.new(em.outputs["Value"], p.inputs["Emission Strength"])
terra.data.materials.append(m)

# nuvens procedurais numa casca logo acima
nuv = esfera("Nuvens", R * 1.004)
mn = bpy.data.materials.new("Nuvens Terra"); C.nodes_on(mn)
n, L = mn.node_tree.nodes, mn.node_tree.links
p = n.get("Principled BSDF"); p.inputs["Base Color"].default_value = (1, 1, 1, 1); p.inputs["Roughness"].default_value = 0.9
tco = n.new("ShaderNodeTexCoord")
nz = n.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 6.5; nz.inputs["Detail"].default_value = 14; nz.inputs["Roughness"].default_value = 0.62
L.new(tco.outputs["Object"], nz.inputs["Vector"])
cr = n.new("ShaderNodeMapRange"); cr.inputs["From Min"].default_value = 0.56; cr.inputs["From Max"].default_value = 0.72
L.new(nz.outputs["Fac"], cr.inputs["Value"]); L.new(cr.outputs["Result"], p.inputs["Alpha"])
nuv.data.materials.append(mn)

# atmosfera: volume com densidade caindo com a altitude (escala de altura ~ 0,04 R) e espalhamento azul
atm = esfera("Atmosfera", R * 1.03, seg=128)
ma = bpy.data.materials.new("Atmosfera"); C.nodes_on(ma)
n, L = ma.node_tree.nodes, ma.node_tree.links
n.remove(n.get("Principled BSDF"))
geo = n.new("ShaderNodeTexCoord")
ln = n.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"; L.new(geo.outputs["Object"], ln.inputs[0])
alt = n.new("ShaderNodeMath"); alt.operation = "SUBTRACT"; alt.inputs[1].default_value = R
L.new(ln.outputs["Value"], alt.inputs[0])
k = n.new("ShaderNodeMath"); k.operation = "MULTIPLY"; k.inputs[1].default_value = -1 / (R * 0.006)
L.new(alt.outputs["Value"], k.inputs[0])
ex = n.new("ShaderNodeMath"); ex.operation = "EXPONENT"; L.new(k.outputs["Value"], ex.inputs[0])
den = n.new("ShaderNodeMath"); den.operation = "MULTIPLY"; den.inputs[1].default_value = 12.0
L.new(ex.outputs["Value"], den.inputs[0])
sc_ = n.new("ShaderNodeVolumeScatter"); sc_.inputs["Color"].default_value = (0.18, 0.42, 1.0, 1); sc_.inputs["Anisotropy"].default_value = 0.0
L.new(den.outputs["Value"], sc_.inputs["Density"])
L.new(sc_.outputs["Volume"], n.get("Material Output").inputs["Volume"])
atm.data.materials.append(ma)

ld = bpy.data.lights.new("Sol", "SUN"); ld.energy = 5.0; ld.angle = math.radians(0.53)
so = bpy.data.objects.new("Sol", ld); a.sc.collection.objects.link(so)
so.rotation_euler = SOL.to_track_quat("Z", "Y").to_euler()
terra.rotation_euler.z = math.radians(-35)
for f, z in ((0, -35.0), (C.QUADROS + 1, -33.5)):
    terra.rotation_euler.z = math.radians(z); terra.keyframe_insert("rotation_euler", index=2, frame=f)

# camera perto da borda (limbo), olhando o horizonte curvo; desliza
C.camera(a, [(0, (2.2, -9.6, 3.6), (-1.6, 0, 4.4), 30), (1, (0.6, -9.9, 3.3), (-2.4, 0, 4.0), 31)])
C.brilho(a, "FOG_GLOW", limiar=1.0, tamanho=7, forca=0.5)
C.finalizar(a, "t07-terra-atmosfera-raios")
