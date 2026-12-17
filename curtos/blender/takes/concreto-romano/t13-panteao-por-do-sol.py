"""t13 — o Panteao no por do sol: silhueta da cupula contra ceu laranja-vermelho, vista de 3/4 pelo lado;
camera recuando e subindo para um plano aberto."""
import sys, os, math
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path += [AQUI, os.path.dirname(AQUI)]
import bpy
import comum as C, cr

a = C.iniciar("eevee", amostras=48, exposicao=0.9)
C.tryset(a.sc.eevee, volumetric_end=6000.0)
EL, AZ = 1.2, 60
C.ceu(a, EL, AZ, forca=0.35, poeira=4.5, ar=2.0, saturacao=1.45)
C.sol_lampada(a, EL + 1.5, AZ, forca=4.0, cor=(1.0, 0.42, 0.16))
C.nuvens(a, centro=(0, 6000, 2200), tamanho=(26000, 18000, 700), escala=1400, densidade=0.012, limiar=1.25,
         cor=(1.0, 0.85, 0.8), deriva=(50, 0, 0))
cr.panteao(a)
cr.praca(a)
C.nevoa(a, centro=(0, 0, 30), tamanho=(700, 700, 60), densidade=0.0025, cor=(1.0, 0.7, 0.5), anisotropia=0.8)
# janelas acesas nas casas da praca (pontos quentes)
for i, o in enumerate([o for o in bpy.data.objects if o.name.startswith("Cube") and o.dimensions.z > 10][:10]):
    l = cr.lampada(a, f"Janela {i}", "POINT", (o.location.x * 0.97, o.location.y, o.dimensions.z * 0.4), (0, 0, 0), 900,
                   cor=(1.0, 0.6, 0.3), tam=0.5)

C.camera(a, [(0, (-22, -62, 3.0), (4, 14, 22), 24), (1, (-27, -86, 10.0), (4, 14, 24), 24)], foco=60.0, f_stop=8.0, tremor=0.03)
C.brilho(a, "FOG_GLOW", limiar=1.1, tamanho=9, forca=0.8)
C.finalizar(a, "t13-panteao-por-do-sol")
