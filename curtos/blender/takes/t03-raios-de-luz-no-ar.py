"""t03 — feixes de luz entrando numa nevoa azulada sobre o mar, poeira brilhando perto da lente; dolly para frente."""
import sys, os; sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import comum as C
from mathutils import Vector

a = C.iniciar("eevee", amostras=48, exposicao=-3.4)
C.tryset(a.sc.eevee, volumetric_end=3000.0, volumetric_tile_size="2", volumetric_samples=128)
EL, AZ = 11, 8
C.ceu(a, EL, AZ, forca=0.3, poeira=0.9)
C.sol_lampada(a, EL, AZ, forca=7.0, cor=(1.0, 0.97, 0.9))
# nuvens baixas e perto, para recortar o sol em feixes
C.nuvens(a, centro=(0, 1300, 260), tamanho=(3000, 1200, 200), escala=120, densidade=0.08,
         limiar=1.12, cobertura=0.45, deriva=(25, 0, 0))
C.nevoa(a, centro=(0, 900, 150), tamanho=(3000, 2200, 300), densidade=0.0004, cor=(0.7, 0.85, 1.0), anisotropia=0.75)
C.mar(a, centro=(0, 230))
C.tryset(a.sc.eevee, use_volumetric_shadows=True, volumetric_shadow_samples=64)
poeira = C.mat_emissao("Poeira", (1.0, 0.95, 0.85), 6.0)
C.pontos(a, 260, (-4, 186, 0.4), (4, 200, 4.5), 0.006, poeira, semente=3, nome="Poeira")
C.camera(a, [(0, (0, 180, 1.6), (40, 900, 150), 26), (1, (0.6, 186, 1.9), (60, 900, 160), 27)], foco=40.0, f_stop=2.0)
C.brilho(a, "FOG_GLOW", limiar=1.5, tamanho=8, forca=0.6)
C.finalizar(a, "t03-raios-de-luz-no-ar")
