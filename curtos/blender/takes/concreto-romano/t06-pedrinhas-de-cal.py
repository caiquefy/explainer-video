"""t06 — bloco de concreto romano cortado mostrando a secao com pontinhos brancos (clastos de cal) e
graos escuros de tufo; camera orbita, luz de estudio."""
import sys, os, math
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path += [AQUI, os.path.dirname(AQUI)]
import bpy, bmesh
import comum as C, cr
from mathutils import Vector

a = C.iniciar("cycles", amostras=96, exposicao=0.0)
C.mundo_cor(a, (0.012, 0.01, 0.009), 1.0)

# material da secao: matriz bege-cinza + agregado escuro (tufo) + clastos de cal brancos
ms = C.mat_principled("Secao", **{"Roughness": 0.7})
nt = ms.node_tree; p = nt.nodes.get("Principled BSDF"); L = nt.links
geo0 = nt.nodes.new("ShaderNodeNewGeometry")
dz = nt.nodes.new("ShaderNodeTexNoise"); dz.inputs["Scale"].default_value = 90; dz.inputs["Detail"].default_value = 4
L.new(geo0.outputs["Position"], dz.inputs["Vector"])
dsc = nt.nodes.new("ShaderNodeVectorMath"); dsc.operation = "MULTIPLY_ADD"
L.new(dz.outputs["Color"], dsc.inputs[0]); dsc.inputs[1].default_value = (0.006, 0.006, 0.006)
L.new(geo0.outputs["Position"], dsc.inputs[2])
class _G: pass
geo = _G(); geo.outputs = {"Position": dsc.outputs["Vector"]}
nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 30; nz.inputs["Detail"].default_value = 12
L.new(geo.outputs["Position"], nz.inputs["Vector"])
base = cr.mix_cor(nt, (0.26, 0.23, 0.2), (0.4, 0.36, 0.31), nz.outputs["Fac"])
vt = nt.nodes.new("ShaderNodeTexVoronoi"); vt.inputs["Scale"].default_value = 55; vt.inputs["Randomness"].default_value = 1.0
L.new(geo.outputs["Position"], vt.inputs["Vector"])
tufo = nt.nodes.new("ShaderNodeMapRange"); tufo.inputs["From Min"].default_value = 0.3; tufo.inputs["From Max"].default_value = 0.24
L.new(vt.outputs["Distance"], tufo.inputs["Value"])
c1 = cr.mix_cor(nt, base, (0.12, 0.06, 0.045), tufo.outputs["Result"])
vc = nt.nodes.new("ShaderNodeTexVoronoi"); vc.inputs["Scale"].default_value = 40; vc.inputs["Randomness"].default_value = 1.0
mp2 = nt.nodes.new("ShaderNodeMapping"); mp2.inputs["Location"].default_value = (3.1, 1.7, 0.4)
L.new(geo.outputs["Position"], mp2.inputs["Vector"]); L.new(mp2.outputs["Vector"], vc.inputs["Vector"])
sel = nt.nodes.new("ShaderNodeMath"); sel.operation = "GREATER_THAN"; sel.inputs[1].default_value = 0.72
L.new(vc.outputs["Color"], sel.inputs[0])                  # so 1 em cada ~4 celulas vira clasto
cal = nt.nodes.new("ShaderNodeMapRange"); cal.inputs["From Min"].default_value = 0.28; cal.inputs["From Max"].default_value = 0.22
L.new(vc.outputs["Distance"], cal.inputs["Value"])
mk = nt.nodes.new("ShaderNodeMath"); mk.operation = "MULTIPLY"; L.new(sel.outputs[0], mk.inputs[0]); L.new(cal.outputs["Result"], mk.inputs[1])
cor = cr.mix_cor(nt, c1, (0.96, 0.95, 0.9), mk.outputs[0])
L.new(cor, p.inputs["Base Color"])
alt = nt.nodes.new("ShaderNodeMath"); alt.operation = "MULTIPLY_ADD"; alt.inputs[1].default_value = 0.6
L.new(mk.outputs[0], alt.inputs[0]); L.new(nz.outputs["Fac"], alt.inputs[2])
bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.25; bp.inputs["Distance"].default_value = 0.004
L.new(alt.outputs[0], bp.inputs["Height"]); L.new(bp.outputs["Normal"], p.inputs["Normal"])

rude = cr.concreto("chipped_concrete", escala=4.0, cor=(0.95, 0.82, 0.66), nome="Faces brutas")

# bloco 40 cm: faces de corte (x+ e y-) lisas com a secao; o resto bruto
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=0.4)
bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=24, use_grid_fill=True)
from mathutils import noise
for v in bm.verts:
    corte = v.co.x > 0.199 or v.co.y < -0.199
    if not corte:
        v.co += v.normal * 0.0
        d = noise.fractal(v.co * 9, 0.6, 2.0, 5) * 0.012
        v.co += v.co.normalized() * d
bmesh.ops.translate(bm, verts=bm.verts[:], vec=(0, 0, 0.2))
bloco = cr.objeto("Bloco", bm)
bloco.data.materials.append(ms); bloco.data.materials.append(rude)
for f in bloco.data.polygons:
    n = f.normal
    f.material_index = 0 if (n.x > 0.9 or n.y < -0.9) else 1

# chao de estudio (fundo infinito escuro)
bpy.ops.mesh.primitive_plane_add(size=8, location=(0, 0, 0))
bpy.context.object.data.materials.append(C.mat_principled("Estudio", **{"Base Color": (0.035, 0.03, 0.028, 1), "Roughness": 0.5}))

cr.lampada(a, "Chave", "AREA", (1.2, -1.0, 1.1), (0.1, -0.1, 0.2), 45, cor=(1.0, 0.9, 0.78), tam=0.8)
cr.lampada(a, "Recorte", "AREA", (-0.8, 1.0, 0.9), (0, 0, 0.25), 70, cor=(1.0, 0.68, 0.38), tam=0.5)
cr.lampada(a, "Preench", "AREA", (-1.0, -1.2, 0.4), (0, 0, 0.2), 20, cor=(0.6, 0.7, 1.0), tam=1.0)

foco = cr.foco_em(a, (0.17, -0.17, 0.22))
R = 0.95
def orb(g, h):
    t = math.radians(g)
    return (math.sin(t) * R, -math.cos(t) * R, h)
C.camera(a, [(0, orb(25, 0.5), (0.04, -0.04, 0.2), 45), (1, orb(58, 0.42), (0.04, -0.04, 0.2), 48)], foco=foco, f_stop=2.8)
C.brilho(a, "FOG_GLOW", limiar=1.2, tamanho=7, forca=0.4)
C.finalizar(a, "t06-pedrinhas-de-cal")
