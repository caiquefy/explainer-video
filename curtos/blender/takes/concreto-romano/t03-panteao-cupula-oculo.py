"""t03 — interior da cupula com caixotoes; feixe de luz volumetrico entrando pelo oculo.
Camera no chao olhando para cima, girando devagar."""
import sys, os, math
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path += [AQUI, os.path.dirname(AQUI)]
import bpy, bmesh
import comum as C, cr
from mathutils import Vector

a = C.iniciar("eevee", amostras=48, exposicao=-0.2)
C.tryset(a.sc.eevee, volumetric_end=120.0, volumetric_tile_size="4", volumetric_samples=96, use_fast_gi=False)
C.mundo_cor(a, (0.9, 0.75, 0.55), 0.04)

R, Z0 = 21.7, 21.7
pedra = cr.concreto("concrete_wall_008", escala=0.35, cor=(1.0, 0.86, 0.7), nome="Cupula interna")

# cupula: grade lat/long com caixotoes (inset duplo) e oculo aberto
lats = [0, 6, 14, 23, 32, 41, 50, 58, 66, 72, 78.5]
seg = 28
bm = bmesh.new()
an = []
for la in lats:
    t = math.radians(la)
    an.append([bm.verts.new((math.cos(math.tau * j / seg) * R * math.cos(t), math.sin(math.tau * j / seg) * R * math.cos(t), Z0 + R * math.sin(t))) for j in range(seg)])
cofres = []
for i in range(len(lats) - 1):
    for j in range(seg):
        f1 = bm.faces.new([an[i][j], an[i + 1][j], an[i + 1][(j + 1) % seg], an[i][(j + 1) % seg]])
        if 1 <= i <= 5:
            cofres.append(f1)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
for f in bm.faces:                       # normais para dentro
    if f.normal.dot(f.calc_center_median() - Vector((0, 0, Z0))) > 0:
        f.normal_flip()
cofres = [f for f in cofres if f.is_valid]
r1 = bmesh.ops.inset_individual(bm, faces=cofres, thickness=0.55, depth=-0.45, use_even_offset=True)
r2 = bmesh.ops.inset_individual(bm, faces=cofres, thickness=0.35, depth=-0.35, use_even_offset=True)
r3 = bmesh.ops.inset_individual(bm, faces=cofres, thickness=0.3, depth=-0.3, use_even_offset=True)
cup = cr.objeto("Cupula", bm, pedra)
sol = cup.modifiers.new("Esp", "SOLIDIFY"); sol.thickness = 1.5

# tambor (parede), cornijas, colunas e nichos
def cil(nome, c, r, h, m, v=128, inv=False):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=h, location=c, end_fill_type="NOTHING")
    o = bpy.context.object; o.name = nome; o.data.materials.append(m)
    cr.liso(o)
    return o
marmore = C.mat_principled("Marmore", **{"Base Color": (0.84, 0.78, 0.68, 1), "Roughness": 0.28})
cr._ruido_cor(marmore, (0.74, 0.68, 0.58), (0.93, 0.88, 0.8), escala=3)
porfido = C.mat_principled("Porfido", **{"Base Color": (0.35, 0.08, 0.06, 1), "Roughness": 0.25})
nicho = C.mat_principled("Nicho", **{"Base Color": (0.08, 0.06, 0.05, 1), "Roughness": 0.9})
amarelo = C.mat_principled("Giallo", **{"Base Color": (0.75, 0.55, 0.28, 1), "Roughness": 0.3})
cil("Tambor", (0, 0, Z0 / 2), R + 0.3, Z0, pedra)
for zc in (9.0, Z0 - 0.3):
    bpy.ops.mesh.primitive_torus_add(major_radius=R - 0.1, minor_radius=0.45, major_segments=128, location=(0, 0, zc))
    bpy.context.object.data.materials.append(marmore)
for k in range(16):
    ang = math.tau * k / 16
    p = Vector((math.cos(ang), math.sin(ang), 0)) * (R - 1.0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.55, depth=8.6, location=(p.x, p.y, 4.3))
    bpy.context.object.data.materials.append(amarelo if k % 2 else porfido)
    q = Vector((math.cos(ang + math.pi / 16), math.sin(ang + math.pi / 16), 0)) * (R + 1.05)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(q.x, q.y, 14.5))
    n = bpy.context.object; n.scale = (2.4, 2.6, 4.0); n.rotation_euler.z = ang + math.pi / 16
    n.data.materials.append(nicho)

# piso: xadrez de marmore e porfido
bpy.ops.mesh.primitive_circle_add(vertices=128, radius=R + 0.3, fill_type="NGON", location=(0, 0, 0))
piso = bpy.context.object
mp = C.mat_principled("Piso", **{"Roughness": 0.2})
nt = mp.node_tree; p = nt.nodes.get("Principled BSDF")
geo = nt.nodes.new("ShaderNodeNewGeometry"); ck = nt.nodes.new("ShaderNodeTexChecker"); ck.inputs["Scale"].default_value = 0.18
ck.inputs["Color1"].default_value = (0.8, 0.74, 0.64, 1); ck.inputs["Color2"].default_value = (0.32, 0.1, 0.07, 1)
nt.links.new(geo.outputs["Position"], ck.inputs["Vector"]); nt.links.new(ck.outputs["Color"], p.inputs["Base Color"])
piso.data.materials.append(mp)

# sol entrando pelo oculo + ar empoeirado
C.sol_lampada(a, 70, 200, forca=14.0, cor=(1.0, 0.86, 0.66), angulo=0.4)
C.nevoa(a, centro=(0, 0, 22), tamanho=(46, 46, 46), densidade=0.008, cor=(1.0, 0.93, 0.82), anisotropia=0.75)
cr.lampada(a, "Rebote", "AREA", (3, -2, 0.5), (3, -2, 40), 14000, cor=(1.0, 0.78, 0.55), tam=14)
bpy.ops.mesh.primitive_circle_add(vertices=64, radius=7, fill_type="NGON", location=(0, 0, 45.5))
ceu = bpy.context.object; ceu.visible_shadow = False
ceu.data.materials.append(C.mat_emissao("Ceu oculo", (0.75, 0.85, 1.0), 6.0))

C.camera(a, [(0, (-6.0, -9.0, 1.7), (2.0, 4.0, 34.0), 16), (1, (-3.5, -10.5, 1.9), (-1.0, 3.0, 36.0), 16.5)],
         roll=(0, 14), tremor=0.01)
C.brilho(a, "FOG_GLOW", limiar=1.0, tamanho=8, forca=0.7)
C.finalizar(a, "t03-panteao-cupula-oculo")
