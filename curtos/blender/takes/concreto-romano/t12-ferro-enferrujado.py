"""t12 — close de vergalhoes expostos e enferrujados saindo de concreto quebrado; luz fria, fundo escuro.
A camera desliza e gira devagar em volta das barras."""
import sys, os, math, random
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path += [AQUI, os.path.dirname(AQUI)]
import bpy, bmesh
import comum as C, cr
from mathutils import Vector, noise

a = C.iniciar("cycles", amostras=96, exposicao=-0.3)
C.mundo_cor(a, (0.02, 0.025, 0.035), 1.0)

conc = cr.concreto("concrete_wall_008", escala=5.0, cor=(0.4, 0.42, 0.45), nome="Concreto quebrado", fator=1.0)
# mancha de ferrugem no concreto em volta das barras (ruido escuro-laranja)
nt = conc.node_tree; pr = nt.nodes.get("Principled BSDF")
geo = nt.nodes.new("ShaderNodeNewGeometry")
nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 9; nz.inputs["Detail"].default_value = 10
nt.links.new(geo.outputs["Position"], nz.inputs["Vector"])
mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.58; mr.inputs["From Max"].default_value = 0.72
nt.links.new(nz.outputs["Fac"], mr.inputs["Value"])
src = cr.entrada_de(nt, pr.inputs["Base Color"])
nt.links.new(cr.mix_cor(nt, src, (0.28, 0.09, 0.02), mr.outputs["Result"]), pr.inputs["Base Color"])

# bloco quebrado: grade grossa deslocada (borda arrancada na frente)
bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=220, y_segments=160, size=0.5)
for v in bm.verts:
    x, y = v.co.x * 1.4, v.co.y * 1.0
    borda = max(0.0, (y + 0.05) * 3.0)                     # perto da borda (y>-0.05) o concreto foi arrancado
    q = Vector((x * 2.5, y * 2.5, 0.4))
    v.co = Vector((x, y, noise.fractal(q, 0.5, 2.0, 6) * 0.02 - borda * 0.1 + noise.noise(q * 4) * 0.006 * (1 + borda * 2)))
bloco = cr.objeto("Concreto", bm, conc)
bloco.modifiers.new("Esp", "SOLIDIFY").thickness = 0.3

# vergalhoes: curvas com bevel e nervuras (bump), saindo da quebra e entortados
ferro = C.mat_principled("Vergalhao", **{"Roughness": 0.85, "Metallic": 0.0})
nf = ferro.node_tree; pf = nf.nodes.get("Principled BSDF")
gf = nf.nodes.new("ShaderNodeNewGeometry")
_nz = nf.nodes.new("ShaderNodeTexNoise"); _nz.inputs["Scale"].default_value = 70; _nz.inputs["Detail"].default_value = 10
nf.links.new(gf.outputs["Position"], _nz.inputs["Vector"])
_mr = nf.nodes.new("ShaderNodeMapRange"); _mr.inputs["From Min"].default_value = 0.4; _mr.inputs["From Max"].default_value = 0.65
nf.links.new(_nz.outputs["Fac"], _mr.inputs["Value"])
nf.links.new(cr.mix_cor(nf, (0.05, 0.02, 0.008), (0.42, 0.14, 0.03), _mr.outputs["Result"]), pf.inputs["Base Color"])
wv = nf.nodes.new("ShaderNodeTexWave"); wv.inputs["Scale"].default_value = 140; wv.bands_direction = "X"
nf.links.new(gf.outputs["Position"], wv.inputs["Vector"])
ad = nf.nodes.new("ShaderNodeMath"); ad.operation = "MULTIPLY_ADD"; ad.inputs[1].default_value = 0.5
nf.links.new(_nz.outputs["Fac"], ad.inputs[0]); nf.links.new(wv.outputs["Fac"], ad.inputs[2])
bpn = nf.nodes.new("ShaderNodeBump"); bpn.inputs["Strength"].default_value = 0.7
nf.links.new(ad.outputs[0], bpn.inputs["Height"]); nf.links.new(bpn.outputs["Normal"], pf.inputs["Normal"])
rnd = random.Random(12)
for i, x in enumerate((-0.42, -0.14, 0.14, 0.42)):
    cu = bpy.data.curves.new(f"Barra {i}", "CURVE"); cu.dimensions = "3D"
    sp = cu.splines.new("NURBS")
    dobra = rnd.uniform(-0.12, 0.12)
    pts = [(x, -0.6, -0.08), (x, -0.1, -0.06), (x + dobra * 0.3, 0.12, 0.02 + rnd.uniform(0, 0.05)),
           (x + dobra, 0.3, 0.12 + rnd.uniform(0, 0.1)), (x + dobra * 1.6, 0.42, 0.28 + rnd.uniform(0, 0.12))]
    sp.points.add(len(pts) - 1)
    for p, c in zip(sp.points, pts):
        p.co = (*c, 1)
    sp.use_endpoint_u = True; sp.order_u = 3
    cu.bevel_depth = 0.011; cu.bevel_resolution = 4; cu.use_fill_caps = True
    o = bpy.data.objects.new(f"Barra {i}", cu); a.sc.collection.objects.link(o)
    o.data.materials.append(ferro)
# estribo (barra transversal) parcialmente exposto
cu = bpy.data.curves.new("Estribo", "CURVE"); cu.dimensions = "3D"
sp = cu.splines.new("POLY"); sp.points.add(1)
sp.points[0].co = (-0.6, 0.04, -0.02, 1); sp.points[1].co = (0.6, 0.06, 0.0, 1)
cu.bevel_depth = 0.007; o = bpy.data.objects.new("Estribo", cu); a.sc.collection.objects.link(o); o.data.materials.append(ferro)

# luz fria de chave, recorte branco-azulado, um toque quente de rebote
cr.lampada(a, "Chave", "AREA", (-0.9, -0.6, 1.0), (0, 0.15, 0.05), 90, cor=(0.62, 0.75, 1.0), tam=0.9)
cr.lampada(a, "Recorte", "AREA", (0.6, 1.2, 0.6), (0, 0.2, 0.1), 120, cor=(0.85, 0.92, 1.0), tam=0.5)
cr.lampada(a, "Rebote", "AREA", (0.5, -0.8, -0.1), (0, 0.2, 0.05), 8, cor=(1.0, 0.6, 0.35), tam=0.6)

foco = cr.foco_em(a, (0.0, 0.2, 0.12))
C.camera(a, [(0, (0.55, -0.55, 0.42), (0.0, 0.2, 0.08), 40), (1, (0.25, -0.62, 0.3), (-0.05, 0.22, 0.1), 45)],
         foco=foco, f_stop=2.4, roll=(3, -3))
C.brilho(a, "FOG_GLOW", limiar=1.2, tamanho=7, forca=0.4)
C.finalizar(a, "t12-ferro-enferrujado")
