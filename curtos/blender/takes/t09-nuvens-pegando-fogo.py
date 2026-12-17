"""t09 — close de nuvens iluminadas por baixo em laranja/vermelho intenso (sol logo abaixo do horizonte), camera subindo."""
import sys, os; sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import comum as C
from mathutils import Vector

a = C.iniciar("eevee", amostras=48, exposicao=0.3)
C.tryset(a.sc.eevee, volumetric_end=12000.0, volumetric_tile_size="2", volumetric_samples=128)
C.ceu(a, -1.5, 0, forca=0.35, poeira=3.0, ar=1.5, saturacao=1.3, disco=False)
# luz do sol abaixo do horizonte, batendo de baixo na base das nuvens
C.sol_lampada(a, -2.5, 0, forca=22.0, cor=(1.0, 0.32, 0.07), angulo=1.0)
C.nuvens(a, centro=(0, 4200, 1500), tamanho=(14000, 9000, 700), escala=650, densidade=0.016,
         limiar=1.08, cobertura=0.42, anisotropia=0.55, deriva=(30, 0, 5))
C.mar(a, centro=(0, 230))
C.camera(a, [(0, (0, 200, 1.5), Vector((-400, 3000, 1400)), 34), (1, (0, 200, 6.0), Vector((-150, 3000, 1650)), 32)])
C.brilho(a, "FOG_GLOW", limiar=1.2, tamanho=8, forca=0.6)
C.finalizar(a, "t09-nuvens-pegando-fogo")
