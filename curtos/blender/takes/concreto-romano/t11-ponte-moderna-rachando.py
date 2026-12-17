"""t11 — viaduto moderno de concreto armado: pilar rachado com manchas de ferrugem escorrendo;
ceu nublado, dolly lateral olhando para cima."""
import sys, os, math, random
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path += [AQUI, os.path.dirname(AQUI)]
import bpy, bmesh
import comum as C, cr
from mathutils import Vector

a = C.iniciar("eevee", amostras=48, exposicao=0.1)
EL, AZ = 35, 150
C.ceu(a, EL, AZ, forca=0.22, poeira=0.6, ar=1.0, saturacao=0.6)
C.sol_lampada(a, EL, AZ, forca=1.6, cor=(0.92, 0.95, 1.0), angulo=8)
C.nuvens(a, centro=(0, 4000, 1500), tamanho=(20000, 14000, 900), escala=1100, densidade=0.02, limiar=1.0, cobertura=0.5, deriva=(30, 0, 0))

conc = cr.concreto("concrete_wall_008", escala=0.6, cor=(0.82, 0.83, 0.84), nome="Concreto moderno", fator=1.0)

# tabuleiro + pilares (ao longo de X)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 8, 21.2))
tb = bpy.context.object; tb.scale = (260, 13, 2.4); tb.data.materials.append(conc)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 8, 23.0))
gd = bpy.context.object; gd.scale = (260, 13.6, 1.2); gd.data.materials.append(conc)
for k in range(-4, 6):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(k * 28, 8, 10))
    p = bpy.context.object; p.scale = (3.2, 5.5, 20); p.data.materials.append(conc)
# pilar principal (k=0) com relevo e fendas de verdade; frente em y = 8 - 2.75 = 5.25 olhando para -Y
pil = cr.parede("Pilar frente", 3.2, 20, conc, res=200, relevo=0.01, escala_ruido=3, espessura=0.5,
                local=(0, 5.2, 10), semente=12)
fendas = []
for s, (p0, p1, lg) in enumerate((((-0.9, 16.5), (0.6, 9.0), 0.05), ((0.8, 13.0), (0.1, 4.0), 0.035), ((-1.2, 7.0), (-0.3, 1.5), 0.03))):
    fendas.append(cr.fenda(pil, p0, p1, larg=lg, prof=0.3, n=70, desvio=0.06, semente=30 + s, y0=5.2, ramo=(s == 0)))

# manchas de ferrugem: decals com alpha escorrendo abaixo de pontos das fendas
ferr = bpy.data.materials.new("Ferrugem escorrida"); C.nodes_on(ferr)
n, L = ferr.node_tree.nodes, ferr.node_tree.links
p = n.get("Principled BSDF")
p.inputs["Base Color"].default_value = (0.26, 0.08, 0.02, 1); p.inputs["Roughness"].default_value = 0.85
tc = n.new("ShaderNodeTexCoord"); sx = n.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["UV"], sx.inputs["Vector"])
gr = n.new("ShaderNodeMath"); gr.operation = "POWER"; gr.inputs[1].default_value = 0.8; L.new(sx.outputs["Y"], gr.inputs[0])
mp = n.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (14, 0.6, 1); L.new(tc.outputs["UV"], mp.inputs["Vector"])
nz = n.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3; nz.inputs["Detail"].default_value = 8; L.new(mp.outputs["Vector"], nz.inputs["Vector"])
cn = n.new("ShaderNodeMapRange"); cn.inputs["From Min"].default_value = 0.35; cn.inputs["From Max"].default_value = 0.6; L.new(nz.outputs["Fac"], cn.inputs["Value"])
bd = n.new("ShaderNodeMath"); bd.operation = "SINE"
xm = n.new("ShaderNodeMath"); xm.operation = "MULTIPLY"; xm.inputs[1].default_value = math.pi; L.new(sx.outputs["X"], xm.inputs[0]); L.new(xm.outputs[0], bd.inputs[0])
m1 = n.new("ShaderNodeMath"); m1.operation = "MULTIPLY"; L.new(gr.outputs[0], m1.inputs[0]); L.new(cn.outputs["Result"], m1.inputs[1])
m2 = n.new("ShaderNodeMath"); m2.operation = "MULTIPLY"; L.new(m1.outputs[0], m2.inputs[0]); L.new(bd.outputs[0], m2.inputs[1])
L.new(m2.outputs[0], p.inputs["Alpha"])
rnd = random.Random(5)
for pts in fendas:
    for k in range(0, len(pts), 9):
        (c, w) = pts[k]
        alto = rnd.uniform(1.2, 3.5)
        bpy.ops.mesh.primitive_plane_add(size=1, location=(c.x, 5.2 - 0.015, c.y - alto / 2))
        d = bpy.context.object; d.rotation_euler.x = math.pi / 2; d.scale = (rnd.uniform(0.15, 0.4), alto, 1)
        d.data.materials.append(ferr)

# chao
bpy.ops.mesh.primitive_plane_add(size=800, location=(0, 0, 0))
bpy.context.object.data.materials.append(C.mat_principled("Terra", **{"Base Color": (0.18, 0.16, 0.12, 1), "Roughness": 0.95}))

C.camera(a, [(0, (-7.5, -6.0, 1.7), (-0.3, 5.2, 11.5), 24), (1, (-2.5, -6.8, 2.0), (0.4, 5.2, 12.0), 24)], foco=12.5, f_stop=4.0, tremor=0.02)
C.brilho(a, "FOG_GLOW", limiar=1.4, tamanho=7, forca=0.4)
C.finalizar(a, "t11-ponte-moderna-rachando")
