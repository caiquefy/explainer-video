"""t01 — olhando para cima, sol branco forte atravessando cumulos, raios de luz (god rays) e brilho."""
import sys, os; sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import comum as C
from mathutils import Vector

a = C.iniciar("eevee", amostras=48, exposicao=-2.8)
C.tryset(a.sc.eevee, volumetric_end=9000.0, volumetric_tile_size="2", volumetric_samples=128)
EL, AZ = 38, 0
C.ceu(a, EL, AZ, forca=0.3, poeira=0.8)
C.sol_lampada(a, EL, AZ, forca=6.0)
C.nuvens(a, centro=(0, 3200, 1300), tamanho=(9000, 9000, 900), escala=900, densidade=0.02,
         limiar=1.17, cobertura=0.42, deriva=(60, 0, 0))
C.nevoa(a, centro=(0, 1500, 600), tamanho=(6000, 6000, 1200), densidade=0.00003, cor=(0.85, 0.92, 1.0), anisotropia=0.8)
C.mar(a, centro=(0, 230))
sol = C.dir_sol(EL, AZ)
p0, p1 = Vector((0, 180, 1.8)), Vector((3, 186, 2.6))
alvo0 = p0 + (sol + Vector((-0.10, 0, -0.10))) * 400
alvo1 = p1 + (sol + Vector((0.04, 0, -0.04))) * 400
C.camera(a, [(0, p0, alvo0, 24), (1, p1, alvo1, 27)], roll=(-6, 4))
C.brilho(a, "FOG_GLOW", limiar=2.0, tamanho=8, forca=0.6)
C.finalizar(a, "t01-sol-entre-nuvens")
