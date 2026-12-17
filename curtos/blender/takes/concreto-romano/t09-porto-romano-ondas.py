"""t09 — pier de concreto romano (pilae com arcos) entrando no mar, ondas batendo; ceu nublado-claro.
Camera rente a agua deslizando ao lado do pier."""
import sys, os, math, random
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path += [AQUI, os.path.dirname(AQUI)]
import bpy, bmesh
import comum as C, cr
from mathutils import Vector, noise

a = C.iniciar("eevee", amostras=48, exposicao=0.2)
C.tryset(a.sc.eevee, volumetric_end=20000.0)
EL, AZ = 24, 230
C.ceu(a, EL, AZ, forca=0.3, poeira=1.2, ar=1.0, saturacao=1.0)
C.sol_lampada(a, EL, AZ, forca=3.2, cor=(1.0, 0.9, 0.8))
C.nuvens(a, centro=(0, 5000, 1700), tamanho=(24000, 16000, 900), escala=1300, densidade=0.016, limiar=1.12, deriva=(40, 0, 0))
mar = C.mar(a, centro=(0, 120), chop=1.4, escala=1.1, vento=12.0)
pm = mar.data.materials[0].node_tree.nodes.get("Principled BSDF")
pm.inputs["Base Color"].default_value = (0.01, 0.035, 0.04, 1); pm.inputs["Roughness"].default_value = 0.1

# pier: blocos (pilae) ligados por arcos, saindo para o mar em +Y, a 14 m a direita da camera
pedra = cr.concreto("rock_wall_08", escala=0.5, cor=(0.95, 0.84, 0.7), nome="Pier")
limo = C.mat_principled("Limo", **{"Base Color": (0.06, 0.08, 0.04, 1), "Roughness": 0.4})
X0 = 14.0
for k in range(9):
    y = 10 + k * 13
    bpy.ops.mesh.primitive_cube_add(size=1, location=(X0, y, 1.0))
    pi = bpy.context.object; pi.scale = (9, 8, 8); pi.data.materials.append(pedra)
    bev = pi.modifiers.new("b", "BEVEL"); bev.width = 0.25; bev.segments = 2
    d = pi.modifiers.new("d", "DISPLACE"); tx = bpy.data.textures.new(f"pedra{k}", "CLOUDS"); tx.noise_scale = 1.2
    d.texture = tx; d.strength = 0.35
    sb = pi.modifiers.new("s", "SUBSURF"); sb.levels = 0; sb.render_levels = 0
    pi.modifiers.move(2, 0)
    sb.subdivision_type = "SIMPLE"; sb.levels = sb.render_levels = 4
    bpy.ops.mesh.primitive_cube_add(size=1, location=(X0, y, -2.6))
    lb = bpy.context.object; lb.scale = (9.3, 8.3, 1.6); lb.data.materials.append(limo)
# tabuleiro com arcos (caixa com recortes cilindricos)
bpy.ops.mesh.primitive_cube_add(size=1, location=(X0, 10 + 4 * 13, 6.0))
tab = bpy.context.object; tab.scale = (9, 13 * 8 + 8, 2.6); tab.data.materials.append(pedra)

# costa distante
bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=200, y_segments=20, size=0.5)
for v in bm.verts:
    v.co.x *= 9000; v.co.y = v.co.y * 600 + 3200
    v.co.z = max(0, 260 * noise.fractal(Vector((v.co.x / 1500, 0.3, 0)), 0.5, 2.0, 5) + 160) * (0.5 - abs(v.co.y - 3200) / 600)
morro = cr.objeto("Costa", bm, C.mat_principled("Costa", **{"Base Color": (0.25, 0.26, 0.22, 1), "Roughness": 0.9}))

C.camera(a, [(0, (-6.0, -10.0, 2.0), (13, 45, 2.5), 26), (1, (-4.5, -5.0, 2.3), (13, 52, 2.5), 26)], foco=30.0, f_stop=5.6, tremor=0.04)
C.brilho(a, "FOG_GLOW", limiar=1.4, tamanho=8, forca=0.6)
C.finalizar(a, "t09-porto-romano-ondas")
