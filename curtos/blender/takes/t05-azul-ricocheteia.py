"""t05 — close de 'moleculas' (esferas translucidas) e um raio azul quicando entre elas, deixando rastro."""
import sys, os, math, random; sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import bpy
import comum as C
from mathutils import Vector

a = C.iniciar("eevee", amostras=64, exposicao=0.8)
C.mundo_cor(a, (0.006, 0.012, 0.035), 1.0)
C.nevoa(a, centro=(0, 3, 0), tamanho=(20, 20, 20), densidade=0.01, cor=(0.4, 0.6, 1.0), anisotropia=0.3)
rnd = random.Random(11)
mol = C.mat_principled("Molecula", **{"Base Color": (0.55, 0.75, 1.0, 1), "Roughness": 0.25, "Transmission Weight": 0.5, "Emission Color": (0.2, 0.45, 1.0, 1), "Emission Strength": 0.25,
                                       "IOR": 1.33, "Coat Weight": 0.6})
centros = []
for i in range(70):
    c = Vector((rnd.uniform(-3.2, 3.2), rnd.uniform(-1.5, 6), rnd.uniform(-3.5, 3.5)))
    r = rnd.uniform(0.12, 0.26)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=c, segments=48, ring_count=24)
    o = bpy.context.object
    bpy.ops.object.shade_smooth()
    o.data.materials.append(mol)
    centros.append((c, r))
# caminho do raio: visita moleculas proximas em ziguezague (deterministico)
ordem = sorted(centros, key=lambda cr: cr[0].y)[:40]
cam_alvo = Vector((0, 1.5, 0))
pts = [Vector((-4.5, 0.5, 2.8))]
atual = pts[0]
livres = [c for c, r in ordem if (c - cam_alvo).length < 3.2]
for _ in range(9):
    livres.sort(key=lambda c: (c - atual).length)
    prox = livres.pop(min(2, len(livres) - 1))
    pts.append(prox)
    atual = prox
pts.append(Vector((4.5, 2.5, -3.0)))
cu = bpy.data.curves.new("Raio", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.018; cu.bevel_resolution = 4
sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
for p, v in zip(sp.points, pts):
    p.co = (*v, 1)
raio = bpy.data.objects.new("Raio", cu); a.sc.collection.objects.link(raio)
raio.data.materials.append(C.mat_emissao("Raio azul", (0.1, 0.45, 1.0), 25.0))
cu.bevel_factor_mapping_end = "SPLINE"
for f, v in ((1, 0.0), (C.QUADROS, 1.0)):
    cu.bevel_factor_end = v
    cu.keyframe_insert("bevel_factor_end", frame=f)
# cabeca do raio: luz pontual azul acompanhando o fim do rastro
ld = bpy.data.lights.new("Cabeca", "POINT"); ld.energy = 60; ld.color = (0.3, 0.55, 1.0); ld.shadow_soft_size = 0.05
cab = bpy.data.objects.new("Cabeca", ld); a.sc.collection.objects.link(cab)
fl = bpy.data.lights.new("Preenche", "AREA"); fl.energy = 400; fl.size = 6; fl.color = (0.5, 0.7, 1.0)
flo = bpy.data.objects.new("Preenche", fl); a.sc.collection.objects.link(flo); flo.location = (-4, -3, 5); flo.rotation_euler = (0.7, 0, -0.9)
segs = [(pts[i + 1] - pts[i]).length for i in range(len(pts) - 1)]
tot = sum(segs)
for f in range(0, C.QUADROS + 2):
    u = max(0.0, min(1.0, (f - 1) / (C.QUADROS - 1))) * tot
    for i, s in enumerate(segs):
        if u <= s or i == len(segs) - 1:
            cab.location = pts[i].lerp(pts[i + 1], min(1.0, u / s))
            break
        u -= s
    cab.keyframe_insert("location", frame=f)
foco = bpy.data.objects.new("Foco", None); a.sc.collection.objects.link(foco); foco.location = cam_alvo
R = 6.0
C.camera(a, [(0, (math.sin(-0.35) * R, 1.5 - math.cos(-0.35) * R, 0.6), cam_alvo, 42),
             (1, (math.sin(0.05) * R, 1.5 - math.cos(0.05) * R, 0.2), cam_alvo, 44)], foco=foco, f_stop=2.0)
C.brilho(a, "FOG_GLOW", limiar=0.9, tamanho=8, forca=1.0)
C.finalizar(a, "t05-azul-ricocheteia")
