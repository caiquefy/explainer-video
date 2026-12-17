"""t04 — fundo azul-escuro, duas ondas de luz em 3D: vermelha longa e azul curta, correndo lado a lado.
Centro-alto livre para o grafico (ondas na faixa do meio-baixo)."""
import sys, os, math; sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import bpy
import comum as C

a = C.iniciar("eevee", amostras=64, exposicao=0.0)
C.mundo_cor(a, (0.004, 0.009, 0.03), 1.0)
C.nevoa(a, centro=(0, 4, 0), tamanho=(30, 30, 16), densidade=0.012, cor=(0.35, 0.5, 1.0), anisotropia=0.3)

COMPR = 12.0
N = 400


def onda(nome, lam, amp, z, cor, forca, raio):
    cu = bpy.data.curves.new(nome, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = raio
    cu.bevel_resolution = 6
    sp = cu.splines.new("POLY")
    sp.points.add(N - 1)
    o = bpy.data.objects.new(nome, cu)
    a.sc.collection.objects.link(o)
    o.location = (0, 0, z)
    o.data.materials.append(C.mat_emissao(nome, cor, forca))
    return o, sp, lam, amp


ondas = [onda("Onda vermelha", 2.4, 0.42, 0.55, (1.0, 0.05, 0.03), 9.0, 0.035),
         onda("Onda azul", 2.4 * 400 / 750, 0.42, -0.55, (0.05, 0.35, 1.0), 12.0, 0.035)]
VEL = 1.2   # m/s


def atualizar(cena, *_):
    t = (cena.frame_current + getattr(cena, "frame_subframe", 0.0)) / C.FPS
    for o, sp, lam, amp in ondas:
        for i, p in enumerate(sp.points):
            x = -COMPR / 2 + COMPR * i / (N - 1)
            env = min(1.0, (x + COMPR / 2) / 1.5, (COMPR / 2 - x) / 1.5)   # pontas afinam
            y = math.sin(2 * math.pi * (x - VEL * t) / lam) * amp * max(0.0, env)
            p.co = (x, 0.0, y, 1.0)
        o.data.update_tag() if hasattr(o.data, "update_tag") else None


bpy.app.handlers.frame_change_pre.append(atualizar)
atualizar(a.sc)
# particulas de fundo desfocadas
C.pontos(a, 120, (-8, 6, -6), (8, 14, 6), 0.02, C.mat_emissao("Brilhos", (0.6, 0.75, 1.0), 3.0), semente=5, nome="Brilhos")
C.camera(a, [(0, (-1.2, -7.2, -1.6), (0.2, 0, -0.9), 38), (1, (1.0, -6.6, -1.3), (-0.1, 0, -0.8), 40)], foco=6.9, f_stop=2.2)
C.brilho(a, "FOG_GLOW", limiar=0.8, tamanho=8, forca=1.0)
C.finalizar(a, "t04-ondas-vermelha-azul")
