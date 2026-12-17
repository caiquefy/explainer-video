"""t10 — sol tocando o horizonte, ceu vermelho, reflexo na agua; camera recuando, plano aberto."""
import sys, os; sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import comum as C

a = C.iniciar("eevee", amostras=48, exposicao=0.9)
C.tryset(a.sc.eevee, volumetric_end=30000.0)
EL, AZ = 0.35, 3
C.ceu(a, EL, AZ, forca=0.25, poeira=4.0, ar=1.6, saturacao=1.3)
C.sol_lampada(a, EL, AZ, forca=2.0, cor=(1.0, 0.45, 0.2))
C.nuvens(a, centro=(0, 6000, 1900), tamanho=(26000, 18000, 900), escala=1500, densidade=0.012, deriva=(40, 0, 0))
C.mar(a, centro=(0, 230))
C.camera(a, [(0, (0, 196, 1.8), (0, 2000, 75), 34), (1, (0, 184, 3.2), (0, 2000, 85), 26)])
C.brilho(a, "FOG_GLOW", limiar=1.3, tamanho=8, forca=0.7)
C.finalizar(a, "t10-por-do-sol-final")
