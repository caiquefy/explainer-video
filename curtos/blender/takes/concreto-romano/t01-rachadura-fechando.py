"""t01 — macro de concreto romano rachado; cristais brancos crescem e fecham a fenda.
Luz rasante dourada, dolly lento para dentro."""
import sys, os, math
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path += [AQUI, os.path.dirname(AQUI)]
import bpy
import comum as C, cr

a = C.iniciar("cycles", amostras=96, exposicao=0.2)
C.mundo_cor(a, (0.02, 0.015, 0.012), 1.0)

pedra = cr.concreto("chipped_concrete", escala=2.2, cor=(1.0, 0.8, 0.58))
parede = cr.parede("Parede", 1.4, 1.8, pedra, res=360, relevo=0.006, escala_ruido=9, local=(0, 0, 0.9))
pts = cr.fenda(parede, (-0.08, 1.75), (0.1, 0.05), larg=0.028, prof=0.12, n=90, desvio=0.02, semente=4, ramo=False)
cr.cristais(pts, cr.calcita(brilho=0.35, cor=(0.98, 0.93, 0.84)), por_ponto=7, prof=0.03, tam=0.8, ini=4, fim=70, onda=0.65, semente=9)

# luz rasante dourada (vem da direita, quase paralela a parede) + preenchimento frio fraco
C.sol_lampada(a, 5, -80, forca=11.0, cor=(1.0, 0.7, 0.4), angulo=1.5)
cr.lampada(a, "Preench", "AREA", (-0.8, -1.2, 1.2), (0, 0, 0.95), 60, cor=(0.55, 0.65, 1.0), tam=1.5)

foco = cr.foco_em(a, (0.0, 0.0, 0.95))
C.camera(a, [(0, (0.22, -0.95, 1.12), (0.0, 0.0, 0.92), 50), (1, (0.12, -0.52, 1.02), (0.0, 0.0, 0.93), 55)],
         foco=foco, f_stop=2.0, tremor=0.002)
C.brilho(a, "FOG_GLOW", limiar=1.2, tamanho=7, forca=0.5)
C.finalizar(a, "t01-rachadura-fechando")
