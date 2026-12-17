"""t06 — vista de drone bem alta: ceu azul ocupando quase tudo, mar embaixo, camera girando ~30 graus."""
import sys, os, math; sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import comum as C
from mathutils import Vector

a = C.iniciar("eevee", amostras=48, exposicao=-1.2)
C.tryset(a.sc.eevee, volumetric_end=30000.0, volumetric_tile_size="4")
EL, AZ = 58, 110
C.ceu(a, EL, AZ, forca=0.3, poeira=0.9, saturacao=1.1)
C.sol_lampada(a, EL, AZ, forca=5.0)
C.nuvens(a, centro=(0, 0, 1900), tamanho=(40000, 40000, 900), escala=1500, densidade=0.012, limiar=1.15, deriva=(40, 0, 0))
C.mar(a, centro=(0, 0), tile=80, rep=16, res=11)
H = 140
def p(g, h):
    t = math.radians(g)
    return Vector((0, 0, h)), Vector((math.sin(t) * 3000, math.cos(t) * 3000, h + 380))
c0, t0 = p(-15, H)
c1, t1 = p(18, H + 25)
C.camera(a, [(0, c0, t0, 18), (1, c1, t1, 19)], roll=(-3, 3))
C.finalizar(a, "t06-ceu-inteiro-azul")
