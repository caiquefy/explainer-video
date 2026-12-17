"""t07 — close rasante numa laje de concreto rachada: um filete de agua avanca pela superficie e
escorre para dentro da fenda; gotas brilham. Luz fria de dia nublado + reflexo quente."""
import sys, os, math, random
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path += [AQUI, os.path.dirname(AQUI)]
import bpy, bmesh
import comum as C, cr
from mathutils import Vector

a = C.iniciar("cycles", amostras=96, exposicao=-1.6)
C.bib.ceu_hdri("qwantani_sunset_puresky", forca=0.25, rotacao_graus=200)

# laje deitada (plano XY, topo em z=0): parede() em pe + rotacao de -90 graus em X => frente para +Z
pedra = cr.concreto("concrete_wall_008", escala=3.0, cor=(0.5, 0.42, 0.34), nome="Laje")
cr.rugosidade(pedra, 0.8, 0.0)
laje = cr.parede("Laje", 1.6, 2.4, pedra, res=300, relevo=0.004, escala_ruido=10, espessura=0.25,
                 local=(0, 0, 0), rot=(math.pi / 2, 0, 0), semente=8)
pts = cr.fenda(laje, (-0.7, 0.02), (0.75, 0.12), larg=0.06, prof=0.15, n=90, desvio=0.03, semente=21)
laje.rotation_euler.x = -math.pi / 2          # a face (que olhava para -Y) agora olha para +Z
laje.location = (0, 0, 0)
for o in bpy.data.objects:
    if o.name.startswith("Cortador"):
        o.parent = laje

# no sistema da laje deitada, um ponto (x, z) da fenda vira (x, z, 0) no mundo
def mundo(x, z, h=0.0):
    return Vector((x, z, h))

# filete de agua: curva sobre a laje ate a fenda; bevel_factor_end anima o avanco
cx, cz = pts[len(pts) // 2][0]
cu = bpy.data.curves.new("Filete", "CURVE"); cu.dimensions = "3D"
sp = cu.splines.new("BEZIER"); caminho = [mundo(cx - 0.18, cz - 0.9, 0.004), mundo(cx - 0.05, cz - 0.55, 0.004), mundo(cx + 0.04, cz - 0.25, 0.004), mundo(cx, cz, -0.01), mundo(cx + 0.01, cz + 0.01, -0.06)]
sp.bezier_points.add(len(caminho) - 1)
for bp, pz in zip(sp.bezier_points, caminho):
    bp.co = pz; bp.handle_left_type = bp.handle_right_type = "AUTO"
cu.bevel_depth = 0.013; cu.bevel_resolution = 6; cu.resolution_u = 24
fil = bpy.data.objects.new("Filete", cu); a.sc.collection.objects.link(fil)
fil.scale = (1, 1, 1)
agua = C.mat_principled("Agua", **{"Base Color": (0.75, 0.88, 1.0, 1), "Roughness": 0.01, "IOR": 1.333, "Transmission Weight": 1.0})
fil.data.materials.append(agua)
for f, v in ((0, 0.05), (30, 0.72), (C.QUADROS, 1.0)):
    cu.bevel_factor_end = v
    cu.keyframe_insert("bevel_factor_end", frame=f)
# achatado (agua espalhada na laje)
fil.scale.z = 0.3

# poca que se forma na borda da fenda e agua dentro da fenda
bpy.ops.mesh.primitive_circle_add(vertices=48, radius=0.05, fill_type="NGON", location=(cx, cz - 0.02, 0.0015))
poca = bpy.context.object; poca.scale = (1.6, 0.6, 1)
poca.data.materials.append(agua)
for f, s in ((0, 0.0), (34, 0.0), (C.QUADROS, 1.0)):
    poca.scale = (1.6 * s + 1e-4, 0.6 * s + 1e-4, 1)
    poca.keyframe_insert("scale", frame=f)

# gotas correndo pelo filete
rnd = random.Random(3)
for i in range(7):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.006)
    g = bpy.context.object; g.scale = (1, 1.4, 0.6); g.data.materials.append(agua)
    cf = g.constraints.new("FOLLOW_PATH"); cf.target = fil; cf.use_fixed_location = True
    t0 = rnd.uniform(-0.3, 0.6)
    for f in (0, C.QUADROS + 1):
        cf.offset_factor = max(0, min(1, t0 + 0.55 * f / C.QUADROS))
        cf.keyframe_insert("offset_factor", frame=f)

C.sol_lampada(a, 9, 160, forca=4.0, cor=(1.0, 0.7, 0.45), angulo=1.5)
cr.lampada(a, "Brilho", "AREA", (cx + 0.3, cz + 0.5, 0.35), (cx, cz - 0.2, 0), 60, cor=(0.7, 0.85, 1.0), tam=0.8)
foco = cr.foco_em(a, (cx, cz - 0.06, 0.0))
C.camera(a, [(0, (cx - 0.2, cz - 0.42, 0.26), (cx - 0.02, cz - 0.12, 0.0), 35), (1, (cx - 0.08, cz - 0.3, 0.18), (cx, cz - 0.04, -0.01), 40)],
         foco=foco, f_stop=4.0)
C.brilho(a, "FOG_GLOW", limiar=1.0, tamanho=7, forca=0.5)
C.finalizar(a, "t07-agua-na-rachadura")
