"""t02 — portico do Panteao na hora dourada; camera baixa subindo (grua) diante das colunas."""
import sys, os, math
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path += [AQUI, os.path.dirname(AQUI)]
import bpy
import comum as C, cr

a = C.iniciar("eevee", amostras=48, exposicao=-0.5)
C.tryset(a.sc.eevee, volumetric_end=3000.0)
EL, AZ = 6, 128
C.ceu(a, EL, AZ, forca=0.28, poeira=2.2, ar=1.3, saturacao=1.2)
C.sol_lampada(a, EL, AZ, forca=5.0, cor=(1.0, 0.62, 0.32))
C.nuvens(a, centro=(0, 5000, 1800), tamanho=(20000, 14000, 700), escala=1300, densidade=0.01, limiar=1.3, deriva=(30, 0, 0))
cr.panteao(a)
cr.praca(a)
C.nevoa(a, centro=(0, 0, 20), tamanho=(400, 400, 40), densidade=0.0015, cor=(1.0, 0.85, 0.65))

C.camera(a, [(0, (-9, -34, 1.6), (0, -8, 14), 22), (1, (-6.5, -31, 7.5), (0, -8, 18), 23)], foco=24.0, f_stop=5.6, tremor=0.02)
C.brilho(a, "FOG_GLOW", limiar=1.3, tamanho=8, forca=0.6)
C.finalizar(a, "t02-panteao-fachada")
