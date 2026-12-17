"""t02 — estudio escuro: feixe de luz branca entra num prisma de vidro e sai em arco-iris; camera orbita."""
import sys, os, math; sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
import comum as C
from mathutils import Vector

a = C.iniciar("cycles", amostras=96, exposicao=0.0)
C.mundo_cor(a, (0.004, 0.005, 0.008), 1.0)

# chao com textura da biblioteca (concreto escuro, brilho leve)
bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
chao = bpy.context.object
m = C.bib.material_pbr("concrete_floor_02", escala=0.6, nome="Chao estudio")
p = m.node_tree.nodes.get("Principled BSDF")
mix = m.node_tree.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
mix.inputs["Factor"].default_value = 1.0; mix.inputs["B"].default_value = (0.06, 0.06, 0.07, 1)
lk = [l for l in m.node_tree.links if l.to_socket == p.inputs["Base Color"]][0]
src = lk.from_socket; m.node_tree.links.remove(lk)
m.node_tree.links.new(src, mix.inputs["A"]); m.node_tree.links.new(mix.outputs["Result"], p.inputs["Base Color"])
chao.data.materials.append(m)

# prisma triangular de vidro (equilatero, 0,9 m de lado, 0,9 m de altura)
bm = bmesh.new()
r = 0.9 / math.sqrt(3)
base = [bm.verts.new((r * math.cos(math.radians(90 + 120 * i)), r * math.sin(math.radians(90 + 120 * i)), 0.0)) for i in range(3)]
topo = [bm.verts.new((v.co.x, v.co.y, 0.9)) for v in base]
bm.faces.new(base[::-1]); bm.faces.new(topo)
for i in range(3):
    j = (i + 1) % 3
    bm.faces.new((base[i], base[j], topo[j], topo[i]))
me = bpy.data.meshes.new("Prisma"); bm.to_mesh(me); bm.free()
prisma = bpy.data.objects.new("Prisma", me); a.sc.collection.objects.link(prisma)
prisma.location = (0, 0, 0.0)
prisma.rotation_euler.z = math.radians(-20)
bev = prisma.modifiers.new("Bevel", "BEVEL"); bev.width = 0.012; bev.segments = 3
vidro = C.mat_principled("Vidro", **{"Base Color": (1, 1, 1, 1), "Roughness": 0.0, "IOR": 1.52, "Transmission Weight": 1.0})
pv = vidro.node_tree.nodes.get("Principled BSDF")
for nome, val in (("Transmission Dispersion Scale", 1.0), ("Transmission Dispersion Abbe Number", 18.0)):
    try:
        pv.inputs[nome].default_value = val
    except Exception as e:
        print("[aviso] dispersion", e)
prisma.data.materials.append(vidro)

# feixe branco de entrada (vem da esquerda, sobe levemente) e leque de cores na saida
def feixe(nome, p0, p1, larg0, larg1, cor, forca):
    d = (Vector(p1) - Vector(p0)); L = d.length; d.normalize()
    lado = d.cross(Vector((0, 0, 1))).normalized()
    bm = bmesh.new()
    vs = [bm.verts.new(Vector(p0) + lado * larg0 / 2 + Vector((0, 0, larg0 / 2))),
          bm.verts.new(Vector(p0) - lado * larg0 / 2 + Vector((0, 0, larg0 / 2))),
          bm.verts.new(Vector(p1) - lado * larg1 / 2 + Vector((0, 0, larg1 / 2))),
          bm.verts.new(Vector(p1) + lado * larg1 / 2 + Vector((0, 0, larg1 / 2)))]
    bm.faces.new(vs)
    me = bpy.data.meshes.new(nome); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(nome, me); a.sc.collection.objects.link(o)
    mat = C.mat_emissao(nome, cor, forca)
    o.data.materials.append(mat)
    o.visible_shadow = False
    return o

entrada = (-0.33, -0.05, 0.45)
feixe("Feixe branco", (-9, -2.2, 0.62), entrada, 0.05, 0.05, (1, 1, 1), 40)
cores = [(1, 0.02, 0.02), (1, 0.35, 0.0), (1, 0.85, 0.0), (0.1, 1, 0.1), (0.0, 0.6, 1), (0.1, 0.15, 1), (0.55, 0.0, 1)]
saida = Vector((0.3, 0.05, 0.45))
for i, c in enumerate(cores):
    ang = math.radians(-14 - i * 3.2)
    fim = saida + Vector((math.cos(ang), math.sin(ang), 0)) * 9 + Vector((0, 0, -0.25 - i * 0.03))
    feixe(f"Cor {i}", saida, fim, 0.03, 0.22, c, 14)
# manchas coloridas no chao (o arco-iris projetado)
for i, c in enumerate(cores):
    ang = math.radians(-14 - i * 3.2)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(saida.x + math.cos(ang) * 4.5, saida.y + math.sin(ang) * 4.5, 0.002))
    o = bpy.context.object; o.scale = (0.9, 0.12, 1); o.rotation_euler.z = ang
    o.data.materials.append(C.mat_emissao(f"Mancha {i}", c, 1.5))

# luz de recorte suave no prisma
ld = bpy.data.lights.new("Recorte", "AREA"); ld.energy = 60; ld.size = 2.0; ld.color = (0.8, 0.85, 1)
lo = bpy.data.objects.new("Recorte", ld); a.sc.collection.objects.link(lo)
lo.location = (1.5, 2.5, 3.0); lo.rotation_euler = (math.radians(40), 0, math.radians(150))

foco = bpy.data.objects.new("Foco", None); a.sc.collection.objects.link(foco); foco.location = (0, 0, 0.45)
R = 5.2
def orb(g, h):
    t = math.radians(g)
    return (math.sin(t) * R, -math.cos(t) * R, h)
C.camera(a, [(0, orb(-70, 1.5), (0.5, -0.5, 0.35), 30), (1, orb(-48, 1.7), (0.6, -0.45, 0.35), 32)],
         foco=foco, f_stop=2.8)
C.brilho(a, "FOG_GLOW", limiar=0.9, tamanho=8)
C.finalizar(a, "t02-prisma-arco-iris")
