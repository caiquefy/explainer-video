"""t04 — vulcao sobre uma baia (como o Vesuvio sobre o golfo de Napoles, de onde vinha a pozolana);
pluma de cinza volumetrica contra ceu laranja; plano aberto deslizando."""
import sys, os, math
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path += [AQUI, os.path.dirname(AQUI)]
import bpy, bmesh
import comum as C, cr
from mathutils import Vector, noise

a = C.iniciar("cycles", amostras=64, exposicao=0.0)
C.tryset(a.sc.cycles, volume_step_rate=4.0, volume_max_steps=96)
EL, AZ = 4, 140
C.ceu(a, EL, AZ, forca=0.3, poeira=3.5, ar=1.6, saturacao=1.3)
C.sol_lampada(a, EL, AZ, forca=4.0, cor=(1.0, 0.55, 0.28))

# terreno: cone vulcanico com cratera e ravinas (alturas calculadas aqui, sem modificador)
S, N = 9000.0, 320
bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=N, y_segments=N, size=S / 2)
for v in bm.verts:
    x, y = v.co.x, v.co.y
    r = math.hypot(x, y)
    h = 1900 * max(0.0, 1 - r / 3600) ** 1.35 - 60
    h -= 260 * max(0.0, 1 - r / 260) ** 0.7                        # cratera
    ang = math.atan2(y, x)
    h += 55 * noise.noise(Vector((math.cos(ang) * 6, math.sin(ang) * 6, r / 900))) * min(1, r / 400)   # ravinas
    h += noise.fractal(Vector((x / 1200, y / 1200, 0.3)), 0.5, 2.0, 6) * 70
    v.co.z = h
terreno = cr.objeto("Vulcao", bm)
cr.liso(terreno, 80)
mt = C.mat_principled("Rocha vulcanica", **{"Base Color": (0.11, 0.09, 0.08, 1), "Roughness": 0.9})
nt = mt.node_tree; p = nt.nodes.get("Principled BSDF")
geo = nt.nodes.new("ShaderNodeNewGeometry"); sep = nt.nodes.new("ShaderNodeSeparateXYZ")
nt.links.new(geo.outputs["Position"], sep.inputs["Vector"])
mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 10; mr.inputs["From Max"].default_value = 400
nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.004; nz.inputs["Detail"].default_value = 8
nt.links.new(geo.outputs["Position"], nz.inputs["Vector"])
mx = nt.nodes.new("ShaderNodeMath"); mx.operation = "MULTIPLY"; nt.links.new(mr.outputs["Result"], mx.inputs[0]); nt.links.new(nz.outputs["Fac"], mx.inputs[1])
verde = cr.mix_cor(nt, (0.06, 0.08, 0.03), (0.16, 0.12, 0.09), mx.outputs[0])
nt.links.new(verde, p.inputs["Base Color"])
terreno.data.materials.append(mt)

# mar da baia
bpy.ops.mesh.primitive_plane_add(size=80000, location=(0, 0, 0))
bpy.context.object.data.materials.append(C.mat_agua("Baia", rug=0.04, bump=0.3, escala=0.02))

# pluma de cinza: volume com ruido, mais larga em cima, deriva para o lado
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1, depth=1, location=(250, 150, 4100))
pl = bpy.context.object; pl.name = "Pluma"; pl.scale = (2200, 2200, 4600)
mp = bpy.data.materials.new("Cinza"); cr.C.nodes_on(mp)
n, L = mp.node_tree.nodes, mp.node_tree.links
n.remove(n.get("Principled BSDF"))
tc = n.new("ShaderNodeTexCoord"); sx = n.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sx.inputs["Vector"])
# raio normalizado vs. largura que cresce com a altura
q = n.new("ShaderNodeVectorMath"); q.operation = "MULTIPLY"; q.inputs[1].default_value = (1, 1, 0)
L.new(tc.outputs["Object"], q.inputs[0])
ln = n.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"; L.new(q.outputs["Vector"], ln.inputs[0])
lw = n.new("ShaderNodeMapRange"); lw.inputs["From Min"].default_value = -0.5; lw.inputs["From Max"].default_value = 0.5
lw.inputs["To Min"].default_value = 0.08; lw.inputs["To Max"].default_value = 0.95
L.new(sx.outputs["Z"], lw.inputs["Value"])
dv = n.new("ShaderNodeMath"); dv.operation = "DIVIDE"; L.new(ln.outputs["Value"], dv.inputs[0]); L.new(lw.outputs["Result"], dv.inputs[1])
forma = n.new("ShaderNodeMapRange"); forma.inputs["From Min"].default_value = 1.0; forma.inputs["From Max"].default_value = 0.3
L.new(dv.outputs["Value"], forma.inputs["Value"])
mpg = n.new("ShaderNodeMapping"); L.new(tc.outputs["Object"], mpg.inputs["Vector"])
mpg.inputs["Scale"].default_value = (3.0, 3.0, 2.2)
for f, z in ((0, 0.0), (C.QUADROS + 1, -0.12)):
    mpg.inputs["Location"].default_value = (0, 0, z)
    mpg.inputs["Location"].keyframe_insert("default_value", frame=f)
nz = n.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 2.4; nz.inputs["Detail"].default_value = 10; nz.inputs["Roughness"].default_value = 0.6
L.new(mpg.outputs["Vector"], nz.inputs["Vector"])
mul = n.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; L.new(forma.outputs["Result"], mul.inputs[0]); L.new(nz.outputs["Fac"], mul.inputs[1])
den = n.new("ShaderNodeMapRange"); den.inputs["From Min"].default_value = 0.32; den.inputs["From Max"].default_value = 0.6
den.inputs["To Max"].default_value = 0.012
L.new(mul.outputs["Value"], den.inputs["Value"])
vol = n.new("ShaderNodeVolumePrincipled")
vol.inputs["Color"].default_value = (0.2, 0.18, 0.17, 1); vol.inputs["Anisotropy"].default_value = 0.3
# brilho de lava na base da pluma
base = n.new("ShaderNodeMapRange"); base.inputs["From Min"].default_value = -0.42; base.inputs["From Max"].default_value = -0.5
base.inputs["To Max"].default_value = 6.0
L.new(sx.outputs["Z"], base.inputs["Value"])
vol.inputs["Emission Color"].default_value = (1.0, 0.3, 0.05, 1)
bm2 = n.new("ShaderNodeMath"); bm2.operation = "MULTIPLY"
L.new(base.outputs["Result"], bm2.inputs[0]); L.new(den.outputs["Result"], bm2.inputs[1])
bm3 = n.new("ShaderNodeMath"); bm3.operation = "MULTIPLY"; bm3.inputs[1].default_value = 250.0
L.new(bm2.outputs[0], bm3.inputs[0])
L.new(bm3.outputs[0], vol.inputs["Emission Strength"])
L.new(den.outputs["Result"], vol.inputs["Density"])
L.new(vol.outputs["Volume"], n.get("Material Output").inputs["Volume"])
pl.data.materials.append(mp)
cr.lampada(a, "Lava", "POINT", (0, 0, 1700), (0, 0, 0), 4.0e5, cor=(1.0, 0.35, 0.08), tam=120)

C.camera(a, [(0, (-4600, -10500, 120), (300, 0, 2300), 62), (1, (-3700, -10650, 150), (500, 0, 2350), 64)], tremor=1.5)
C.brilho(a, "FOG_GLOW", limiar=1.2, tamanho=8, forca=0.6)
C.finalizar(a, "t04-vulcao-cinza")
