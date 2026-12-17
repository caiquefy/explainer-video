"""t03 — feixes de luz volumetricos nitidos: sol atras de um banco de nuvens, a luz passa pelos buracos
e desenha 'shafts' numa nevoa leve sobre o mar; poeira brilhando perto da lente; dolly para frente.
Truque de cinema: uma 'gobo' (malha com buracos, invisivel para a camera) faz as sombras dos feixes."""
import sys, os, math, random; sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__))))
import bpy, bmesh
import comum as C
from mathutils import Vector, noise

a = C.iniciar("eevee", amostras=64, exposicao=-2.3)
C.tryset(a.sc.eevee, volumetric_start=1.0, volumetric_end=2500.0, volumetric_tile_size="2", volumetric_samples=128,
         use_volumetric_shadows=True, volumetric_shadow_samples=64, volumetric_light_clamp=0.0)
EL, AZ = 9, 6
C.ceu(a, EL, AZ, forca=0.22, poeira=0.6, ar=1.0, saturacao=1.15)
sol = C.sol_lampada(a, EL, AZ, forca=9.0, cor=(1.0, 0.86, 0.66), angulo=0.4)
# banco de nuvens visivel (volume), cobrindo o sol
C.nuvens(a, centro=(0, 1500, 330), tamanho=(3200, 1400, 160), escala=110, densidade=0.09,
         limiar=1.08, cobertura=0.45, cor=(0.95, 0.97, 1.0), deriva=(20, 0, 0))
# gobo: grade com buracos por ruido, so projeta sombra
bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=180, y_segments=120, size=1.0)
for v in bm.verts:
    v.co.x *= 1800; v.co.y = v.co.y * 700 + 900
fora = [f for f in bm.faces if noise.noise(f.calc_center_median() * (1 / 60.0)) + 0.5 * noise.noise(f.calc_center_median() * (1 / 22.0)) > 0.28]
bmesh.ops.delete(bm, geom=fora, context="FACES")
me = bpy.data.meshes.new("Gobo"); bm.to_mesh(me); bm.free()
gobo = bpy.data.objects.new("Gobo", me); a.sc.collection.objects.link(gobo)
gobo.location.z = 240
gobo.visible_camera = False; gobo.visible_glossy = False; gobo.visible_diffuse = False
gobo.data.materials.append(C.mat_principled("Gobo", **{"Base Color": (0, 0, 0, 1)}))
for f, x in ((0, 0.0), (C.QUADROS + 1, 25.0)):
    gobo.location.x = x; gobo.keyframe_insert("location", index=0, frame=f)
# nevoa leve e baixa (so onde os feixes aparecem)
C.nevoa(a, centro=(0, 600, 110), tamanho=(2400, 1300, 220), densidade=0.0012, cor=(0.78, 0.88, 1.0), anisotropia=0.82)
C.mar(a, centro=(0, 230))
poeira = C.mat_emissao("Poeira", (1.0, 0.92, 0.8), 5.0)
C.pontos(a, 220, (-4, 186, 0.4), (4, 200, 4.5), 0.006, poeira, semente=3, nome="Poeira")
C.camera(a, [(0, (0, 175, 2.0), (60, 900, 170), 24), (1, (0.6, 183, 2.4), (75, 900, 175), 25)], foco=40.0, f_stop=2.0)
C.brilho(a, "FOG_GLOW", limiar=1.5, tamanho=8, forca=0.5)
C.finalizar(a, "t03-raios-de-luz-no-ar")
