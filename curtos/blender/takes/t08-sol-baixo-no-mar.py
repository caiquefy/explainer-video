"""t08 — sol baixo, ceu dourado->laranja sobre o mar, camera baixa rente a agua avancando."""
import sys, os; sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import comum as C

a = C.iniciar("eevee", amostras=48, exposicao=0.4)
C.tryset(a.sc.eevee, volumetric_end=30000.0)
EL, AZ = 3.5, 2
C.ceu(a, EL, AZ, forca=0.25, poeira=2.6, ar=1.4, saturacao=1.25)
C.sol_lampada(a, EL, AZ, forca=3.0, cor=(1.0, 0.6, 0.3))
C.nuvens(a, centro=(0, 6000, 1900), tamanho=(26000, 18000, 900), escala=1500, densidade=0.012, deriva=(40, 0, 0))
C.mar(a, centro=(0, 230), chop=1.0)
C.camera(a, [(0, (0, 170, 0.55), (0, 2000, 60), 30), (1, (0.4, 177, 0.75), (8, 2000, 55), 31)], foco=300.0, f_stop=4.0, tremor=0.01)
C.brilho(a, "FOG_GLOW", limiar=1.4, tamanho=8, forca=0.7)
C.finalizar(a, "t08-sol-baixo-no-mar")
