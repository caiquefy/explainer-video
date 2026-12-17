"""t08 — dentro da fenda: duas paredes de pedra rugosa, luz dourada entrando por cima; cristais de calcita
crescem das duas paredes e vao fechando o vao. A camera atravessa a fenda."""
import sys, os, math, random
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path += [AQUI, os.path.dirname(AQUI)]
import bpy, bmesh
import comum as C, cr
from mathutils import Vector

a = C.iniciar("cycles", amostras=80, exposicao=0.3)
C.mundo_cor(a, (0.6, 0.7, 0.9), 0.15)

pedra = cr.concreto("rock_wall_08", escala=2.5, cor=(1.0, 0.85, 0.66), nome="Paredes fenda")
G = 0.16           # meia abertura
for lado in (-1, 1):
    w = cr.parede(f"Parede {lado}", 3.2, 1.2, pedra, res=260, relevo=0.03, escala_ruido=4.0, espessura=0.3,
                  local=(lado * G, 1.2, 0.0), rot=(math.pi / 2, 0, math.radians(-90 * lado)), semente=5 + lado)

cal = cr.calcita("Calcita fenda", brilho=0.15, cor=(0.97, 0.94, 0.88))
base = cr._malha_cristal("calcita")
rnd = random.Random(7)
for i in range(520):
    lado = rnd.choice((-1, 1))
    y = rnd.uniform(-0.3, 2.8)
    z = rnd.uniform(-0.55, 0.5)
    o = bpy.data.objects.new(f"Cristal {i}", base); a.sc.collection.objects.link(o)
    o.location = (lado * (G - rnd.uniform(0.0, 0.02)), y, z)
    o.rotation_euler = [rnd.uniform(0, math.tau) for _ in range(3)]
    s = rnd.uniform(0.02, 0.07)
    alvo = (s * rnd.uniform(0.8, 1.6), s, s * rnd.uniform(0.8, 1.3))
    t = rnd.uniform(0, 40) + max(0, (y - 0.2)) * 6       # crescem primeiro perto da camera, depois adiante
    o.scale = (0, 0, 0); o.keyframe_insert("scale", frame=int(t))
    o.scale = alvo; o.keyframe_insert("scale", frame=int(t + rnd.uniform(18, 34)))
    o.data.materials.append(cal) if not o.data.materials else None

# sol rasante entrando pela abertura de cima + poeira no ar
C.sol_lampada(a, 62, 170, forca=9.0, cor=(1.0, 0.75, 0.45), angulo=1.0)
C.nevoa(a, centro=(0, 1.2, 0), tamanho=(0.6, 4, 1.4), densidade=0.35, cor=(1, 0.9, 0.75), anisotropia=0.7)
cr.lampada(a, "Fundo", "AREA", (0, 3.4, 0.0), (0, 0, 0), 30, cor=(0.5, 0.65, 1.0), tam=0.4)

foco = cr.foco_em(a, (0, 0.8, 0.0))
C.camera(a, [(0, (0.0, -0.6, 0.06), (0.0, 1.5, -0.02), 22), (1, (0.02, 0.3, 0.0), (0.0, 2.5, 0.03), 22)],
         foco=foco, f_stop=4.0, roll=(-4, 4), tremor=0.002)
C.brilho(a, "FOG_GLOW", limiar=1.0, tamanho=7, forca=0.6)
C.finalizar(a, "t08-cristais-fechando")
