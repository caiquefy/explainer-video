"""t10 — subaquatico: na pedra do pier, agulhas e placas de cristal (tobermorita / phillipsita) crescem;
raios de luz atravessam a agua azul; particulas em suspensao. Camera avanca devagar."""
import sys, os, math, random
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path += [AQUI, os.path.dirname(AQUI)]
import bpy, bmesh
import comum as C, cr
from mathutils import Vector, noise

a = C.iniciar("eevee", amostras=48, exposicao=1.3)
C.tryset(a.sc.eevee, volumetric_end=60.0, volumetric_tile_size="4", volumetric_samples=96)
C.mundo_cor(a, (0.02, 0.18, 0.28), 1.0)

# rocha (concreto do pier coberto pelo mar)
pedra = cr.concreto("rock_wall_08", escala=1.5, cor=(0.55, 0.62, 0.6), nome="Pedra submersa")
cr.parede("Rocha", 30, 30, pedra, res=420, relevo=0.25, escala_ruido=0.5, espessura=0.5,
          local=(0, 2, 0), rot=(0, 0, 0), semente=2)

# aglomerados de agulhas/placas de cristal nascendo
agulha = cr._malha_cristal("agulha")
cristal = C.mat_principled("Cristal mar", **{"Base Color": (0.85, 0.95, 1.0, 1), "Roughness": 0.08, "IOR": 1.5,
                                             "Transmission Weight": 0.7, "Coat Weight": 0.5})
pc = cristal.node_tree.nodes.get("Principled BSDF")
pc.inputs["Emission Color"].default_value = (0.6, 0.9, 1.0, 1); pc.inputs["Emission Strength"].default_value = 0.3
rnd = random.Random(4)
centros = [(-0.6, 1.2), (0.5, 2.0), (-0.2, 3.0), (1.1, 0.6), (-1.3, 2.4), (0.2, 0.2), (0.9, 3.4)]
for ci, (cx, cy) in enumerate(centros):
    cz = noise.fractal(Vector((cx * 0.5 + 2 * 13.1, (cy - 2) * 0.5 + 2 * 7.7, 0)), 0.55, 2.1, 6) * 0.25
    for k in range(rnd.randint(30, 45)):
        o = bpy.data.objects.new(f"Agulha {ci}.{k}", agulha); a.sc.collection.objects.link(o)
        o.location = (cx + rnd.gauss(0, 0.05), cy + rnd.gauss(0, 0.05), cz - 0.02)
        o.rotation_euler = (rnd.gauss(0, 0.55), rnd.gauss(0, 0.55), rnd.uniform(0, math.tau))
        L = rnd.uniform(0.12, 0.34) * (1.3 if ci == 0 else 1.0)
        r = L * rnd.uniform(0.18, 0.32)
        t = rnd.uniform(0, 30)
        o.scale = (r, r, 0.0); o.keyframe_insert("scale", frame=int(t))
        o.scale = (r, r, L); o.keyframe_insert("scale", frame=int(t + rnd.uniform(30, 44)))
        if not o.data.materials:
            o.data.materials.append(cristal)

# superficie vista de baixo
bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, 9))
sup = bpy.context.object; sup.rotation_euler.x = math.pi
sup.data.materials.append(C.mat_agua("Superficie", rug=0.02, bump=0.6, escala=0.4))

# agua: volume azul com absorcao + raios (spots estreitos vindos de cima)
C.nevoa(a, centro=(0, 2, 4), tamanho=(40, 40, 10), densidade=0.03, cor=(0.45, 0.8, 0.95), anisotropia=0.8)
for i in range(6):
    x, y = rnd.uniform(-3, 3), rnd.uniform(0, 6)
    cr.lampada(a, f"Raio {i}", "SPOT", (x, y + 2.5, 8.8), (x + 0.6, y, 0), rnd.uniform(8000, 16000),
               cor=(0.6, 0.9, 1.0), tam=0.05, spot=(rnd.uniform(4, 9), 0.4))
C.sol_lampada(a, 70, 170, forca=4.0, cor=(0.55, 0.85, 1.0), angulo=4)

# particulas em suspensao
neve = C.mat_emissao("Particulas", (0.8, 0.95, 1.0), 1.5)
C.pontos(a, 300, (-3, -1.5, 0.2), (3, 6, 3.5), 0.004, neve, semente=9)

foco = cr.foco_em(a, (-0.6, 1.2, 0.2))
C.camera(a, [(0, (0.3, -2.2, 0.9), (-0.5, 1.4, 0.15), 28), (1, (0.0, -1.2, 0.65), (-0.6, 1.4, 0.18), 30)],
         foco=foco, f_stop=2.8, tremor=0.01)
C.brilho(a, "FOG_GLOW", limiar=0.9, tamanho=8, forca=0.6)
C.finalizar(a, "t10-cristais-no-mar")
