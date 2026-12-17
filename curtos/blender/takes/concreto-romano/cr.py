"""Pecas comuns das tomadas do "concreto romano" (fenda, cristais de calcita, concreto, Panteao).

Uso dentro de uma tomada desta pasta:
    import sys, os
    AQUI = os.path.dirname(os.path.abspath(__file__))
    sys.path += [AQUI, os.path.dirname(AQUI)]
    import comum as C, cr
"""
import bpy, bmesh, math, random
from mathutils import Vector, noise
import comum as C

F = C.QUADROS


# ---------------- nos ----------------
def sock(node, ident, saida=False):
    """Soquete pelo identificador (o ShaderNodeMix tem varios 'A'/'B' com o mesmo nome)."""
    col = node.outputs if saida else node.inputs
    for s in col:
        if s.identifier == ident:
            return s
    return col[ident.split("_")[0]]


def mix_cor(nt, a, b, fator, modo="MIX"):
    """Mistura de cores; a/b/fator podem ser soquetes ou valores."""
    n, L = nt.nodes, nt.links
    m = n.new("ShaderNodeMix")
    m.data_type = "RGBA"
    m.blend_type = modo
    for ident, v in (("Factor_Float", fator), ("A_Color", a), ("B_Color", b)):
        s = sock(m, ident)
        if isinstance(v, bpy.types.NodeSocket):
            L.new(v, s)
        elif isinstance(v, (int, float)):
            s.default_value = v
        else:
            s.default_value = (*v[:3], 1)
    return sock(m, "Result_Color", True)


def entrada_de(nt, alvo):
    lk = [l for l in nt.links if l.to_socket == alvo]
    if not lk:
        return None
    s = lk[0].from_socket
    nt.links.remove(lk[0])
    return s


def tingir(m, cor, fator=1.0, modo="MULTIPLY"):
    nt = m.node_tree
    p = nt.nodes.get("Principled BSDF")
    src = entrada_de(nt, p.inputs["Base Color"]) or tuple(p.inputs["Base Color"].default_value)
    nt.links.new(mix_cor(nt, src, cor, fator, modo), p.inputs["Base Color"])
    return m


def rugosidade(m, mult=1.0, soma=0.0):
    nt = m.node_tree
    p = nt.nodes.get("Principled BSDF")
    src = entrada_de(nt, p.inputs["Roughness"])
    if src is None:
        p.inputs["Roughness"].default_value = min(1, p.inputs["Roughness"].default_value * mult + soma)
        return m
    mt = nt.nodes.new("ShaderNodeMath"); mt.operation = "MULTIPLY_ADD"; mt.use_clamp = True
    nt.links.new(src, mt.inputs[0]); mt.inputs[1].default_value = mult; mt.inputs[2].default_value = soma
    nt.links.new(mt.outputs[0], p.inputs["Roughness"])
    return m


def concreto(aid="chipped_concrete", escala=1.0, cor=(1.0, 0.86, 0.66), nome=None, fator=0.9):
    """Textura PBR da biblioteca tingida de pedra quente (concreto romano / tufo)."""
    m = C.bib.material_pbr(aid, escala=escala, nome=nome or f"Concreto {aid}")
    return tingir(m, cor, fator)


def calcita(nome="Calcita", brilho=0.0, cor=(0.97, 0.95, 0.9)):
    m = C.mat_principled(nome, **{"Base Color": (*cor, 1), "Roughness": 0.18, "IOR": 1.6,
                                  "Subsurface Weight": 0.6, "Subsurface Radius": (0.4, 0.4, 0.4),
                                  "Coat Weight": 0.3})
    if brilho:
        p = m.node_tree.nodes.get("Principled BSDF")
        p.inputs["Emission Color"].default_value = (1, 0.95, 0.85, 1)
        p.inputs["Emission Strength"].default_value = brilho
    return m


def objeto(nome, bm, mat=None, liga=True):
    me = bpy.data.meshes.new(nome)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(nome, me)
    if liga:
        bpy.context.scene.collection.objects.link(o)
    if mat:
        o.data.materials.append(mat)
    return o


def liso(o, ang=40):
    for p in o.data.polygons:
        p.use_smooth = True
    try:
        o.data.set_sharp_from_angle(angle=math.radians(ang))
    except Exception:
        pass


# ---------------- parede de pedra com relevo ----------------
def parede(nome, largura, altura, mat, res=200, relevo=0.012, escala_ruido=6.0, espessura=0.3,
           local=(0, 0, 0), rot=(math.pi / 2, 0, 0), semente=3):
    """Grade com relevo (ruido fBm) e espessura. Padrao: de pe no plano XZ, frente para -Y em y=local.y."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=res, y_segments=int(res * altura / largura), size=0.5)
    off = Vector((semente * 13.1, semente * 7.7, 0))
    for v in bm.verts:
        v.co.x *= largura
        v.co.y *= altura
        q = Vector((v.co.x, v.co.y, 0)) * escala_ruido + off
        h = noise.fractal(q, 0.55, 2.1, 6) * relevo + noise.noise(q * 4.0) * relevo * 0.35
        v.co.z = h
    # rotacao e posicao aplicadas na malha: a textura (projecao BOX em coordenadas do mundo) nao estica
    from mathutils import Euler, Matrix
    M = Matrix.Translation(Vector(local)) @ Euler(rot).to_matrix().to_4x4()
    for v in bm.verts:
        v.co = M @ v.co
    o = objeto(nome, bm, mat)
    for p in o.data.polygons:
        p.use_smooth = True
    s = o.modifiers.new("Espessura", "SOLIDIFY")
    s.thickness = espessura
    s.offset = -1
    return o


# ---------------- fenda ----------------
def fenda(alvo, p0, p1, larg=0.04, prof=0.25, n=60, desvio=0.05, semente=1, y0=0.0, ramo=False):
    """Recorta uma fenda irregular na face de 'alvo' que olha para -Y em y=y0 (plano XZ).
    p0, p1: (x, z) das pontas. Devolve a lista de (posicao, largura) da linha central."""
    rnd = random.Random(semente)
    P0, P1 = Vector((p0[0], p0[1])), Vector((p1[0], p1[1]))
    d = (P1 - P0)
    perp = Vector((-d.y, d.x)).normalized()
    pts, desl, vel = [], 0.0, 0.0
    for i in range(n + 1):
        u = i / n
        vel = vel * 0.6 + rnd.uniform(-1, 1) * desvio * 0.5
        desl += vel
        desl *= 0.92
        c = P0 + d * u + perp * desl
        w = larg * (math.sin(math.pi * u) ** 0.6) * rnd.uniform(0.6, 1.25) + larg * 0.05
        pts.append((c, w))
    bm = bmesh.new()
    fr = y0 - 0.08
    tras = y0 + prof
    L, R, Lb, Rb = [], [], [], []
    for c, w in pts:
        L.append(bm.verts.new((c.x - perp.x * w / 2, fr, c.y - perp.y * w / 2)))
        R.append(bm.verts.new((c.x + perp.x * w / 2, fr, c.y + perp.y * w / 2)))
        Lb.append(bm.verts.new((c.x - perp.x * w * 0.08, tras, c.y - perp.y * w * 0.08)))
        Rb.append(bm.verts.new((c.x + perp.x * w * 0.08, tras, c.y + perp.y * w * 0.08)))
    for i in range(n):
        bm.faces.new((L[i], L[i + 1], R[i + 1], R[i]))
        bm.faces.new((Lb[i], Rb[i], Rb[i + 1], Lb[i + 1]))
        bm.faces.new((L[i], Lb[i], Lb[i + 1], L[i + 1]))
        bm.faces.new((R[i], R[i + 1], Rb[i + 1], Rb[i]))
    bm.faces.new((L[0], R[0], Rb[0], Lb[0]))
    bm.faces.new((L[n], Lb[n], Rb[n], R[n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    cut = objeto(f"Cortador fenda {semente}", bm)
    cut.hide_render = True
    cut.display_type = "WIRE"
    b = alvo.modifiers.new(f"Fenda {semente}", "BOOLEAN")
    b.operation = "DIFFERENCE"
    b.object = cut
    C.tryset(b, solver="EXACT")
    if ramo:
        k = rnd.randint(n // 4, n // 2)
        c, w = pts[k]
        dirr = (d.normalized() * 0.6 + perp * rnd.choice((-1, 1)) * 0.8).normalized()
        q1 = c + dirr * d.length * 0.35
        pts += fenda(alvo, (c.x, c.y), (q1.x, q1.y), larg * 0.45, prof * 0.6, n // 2, desvio * 0.7, semente + 100, y0)
    return pts


def cristais(pts, mat, y0=0.0, por_ponto=3, prof=0.06, tam=1.0, ini=0, fim=F, onda=0.7, semente=5,
             nome="Cristais", forma="calcita", fecha=True):
    """Cristais dentro da fenda, nascendo em onda ao longo da linha (de pts[0] a pts[-1]).
    Um objeto por cristal (escala animada de 0 ao tamanho final)."""
    rnd = random.Random(semente)
    base = _malha_cristal(forma)
    objs = []
    N = len(pts)
    for i, (c, w) in enumerate(pts):
        for k in range(por_ponto):
            o = bpy.data.objects.new(f"{nome}.{i:03d}.{k}", base)
            bpy.context.scene.collection.objects.link(o)
            lado = rnd.uniform(-0.5, 0.5) * w
            o.location = (c.x + lado * 0.3, y0 + rnd.uniform(-0.005, prof), c.y + rnd.uniform(-0.5, 0.5) * w * 0.6)
            o.rotation_euler = [rnd.uniform(0, math.tau) for _ in range(3)]
            s = w * rnd.uniform(0.35, 0.75) * tam * (1.0 if fecha else 0.6)
            alvo = (s, s * rnd.uniform(0.7, 1.4), s * rnd.uniform(0.7, 1.6))
            t = ini + (fim - ini) * onda * (i / max(1, N - 1)) + rnd.uniform(0, (fim - ini) * 0.12)
            dur = (fim - ini) * (1 - onda) * rnd.uniform(0.6, 1.0)
            o.scale = (0, 0, 0)
            o.keyframe_insert("scale", frame=max(0, int(t)))
            o.scale = alvo
            o.keyframe_insert("scale", frame=int(t + max(4, dur)))
            C.keys_suaves(o, "scale", None)
            objs.append(o)
    return objs


def _malha_cristal(forma):
    nome = f"Cristal {forma}"
    if nome in bpy.data.meshes:
        return bpy.data.meshes[nome]
    bm = bmesh.new()
    if forma == "agulha":
        bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.12, radius2=0.12, depth=1.0)
        topo = [v for v in bm.verts if v.co.z > 0.4]
        ponta = bm.verts.new((0, 0, 0.72))
        for e in list(bm.edges):
            pass
        bmesh.ops.translate(bm, verts=bm.verts[:], vec=(0, 0, 0.5))
        ponta.co.z = 1.22
        f_topo = [f for f in bm.faces if all(v.co.z > 0.99 for v in f.verts) and len(f.verts) == 6]
        for f in f_topo:
            r = bmesh.ops.poke(bm, faces=[f])
            for v in r["verts"]:
                v.co.z = 1.25
        bm.verts.remove(ponta)
    else:
        # romboedro de calcita: cubo inclinado
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co.x += v.co.z * 0.35
            v.co.y += v.co.z * 0.2
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.04, segments=2, affect="EDGES")
    me = bpy.data.meshes.new(nome)
    bm.to_mesh(me)
    bm.free()
    return me


# ---------------- Panteao ----------------
def panteao(a, sol_quente=True):
    """Panteao simplificado: podio, portico com 16 colunas, frontao com inscricao, bloco de transicao,
    rotunda e cupula com degraus e oculo. Frente para -Y; centro da rotunda em (0, 32, 0). ~1 unidade = 1 m."""
    pedra = concreto("concrete_wall_008", escala=0.25, cor=(1.0, 0.82, 0.62), nome="Pedra Panteao")
    rugosidade(pedra, 1.0, 0.1)
    granito = C.mat_principled("Granito", **{"Base Color": (0.42, 0.36, 0.33, 1), "Roughness": 0.45})
    _ruido_cor(granito, (0.30, 0.26, 0.24), (0.55, 0.48, 0.44), escala=60)
    marmore = C.mat_principled("Marmore", **{"Base Color": (0.86, 0.80, 0.70, 1), "Roughness": 0.35})
    _ruido_cor(marmore, (0.78, 0.72, 0.62), (0.92, 0.88, 0.80), escala=8)
    chumbo = C.mat_principled("Chumbo", **{"Base Color": (0.32, 0.33, 0.34, 1), "Roughness": 0.55, "Metallic": 0.3})
    escuro = C.mat_principled("Oculo", **{"Base Color": (0.01, 0.01, 0.01, 1), "Roughness": 1.0})

    def caixa(nome, c, s, m):
        bpy.ops.mesh.primitive_cube_add(size=1, location=c)
        o = bpy.context.object; o.name = nome; o.scale = s
        o.data.materials.append(m)
        return o

    def cil(nome, c, r, h, m, v=48, r2=None):
        bpy.ops.mesh.primitive_cone_add(vertices=v, radius1=r, radius2=r if r2 is None else r2, depth=h, location=c)
        o = bpy.context.object; o.name = nome
        o.data.materials.append(m)
        liso(o)
        return o

    caixa("Podio", (0, 6, 0.7), (40, 56, 1.4), pedra)
    for i in range(4):                                     # degraus
        caixa(f"Degrau {i}", (0, -16.2 + i * 0.45, 0.17 + i * 0.0), (36 - i * 0.6, 1.4, 0.35 + i * 0.35), marmore)
    # colunas: 8 na frente + 2 fileiras de 4 atras (como no original)
    xs = [-15.4 + i * 4.4 for i in range(8)]
    pos = [(x, -12.5) for x in xs] + [(x, -7.5) for x in (xs[0], xs[2], xs[5], xs[7])] + [(x, -2.5) for x in (xs[0], xs[2], xs[5], xs[7])]
    for k, (x, y) in enumerate(pos):
        caixa(f"Base {k}", (x, y, 1.65), (1.9, 1.9, 0.5), marmore)
        cil(f"Coluna {k}", (x, y, 1.9 + 5.9), 0.76, 11.8, granito, r2=0.66)
        cil(f"Capitel {k}", (x, y, 14.1), 0.68, 0.8, marmore, r2=1.05)
        caixa(f"Abaco {k}", (x, y, 14.65), (2.1, 2.1, 0.3), marmore)
    caixa("Arquitrave", (0, -7.0, 15.6), (34.6, 13.0, 1.6), marmore)
    caixa("Friso", (0, -7.0, 17.0), (34.6, 13.0, 1.2), marmore)
    caixa("Cornija", (0, -7.1, 17.8), (35.6, 13.4, 0.45), marmore)
    _frontao("Frontao", (0, -13.8, 18.0), 35.6, 6.6, 13.8, marmore, chumbo)
    # inscricao no friso
    try:
        cu = bpy.data.curves.new("Inscricao", "FONT")
        cu.body = "M·AGRIPPA·L·F·COS·TERTIVM·FECIT"
        cu.align_x = "CENTER"; cu.align_y = "CENTER"; cu.size = 0.95; cu.extrude = 0.04
        t = bpy.data.objects.new("Inscricao", cu); a.sc.collection.objects.link(t)
        t.location = (0, -13.56, 17.0); t.rotation_euler = (math.pi / 2, 0, 0)
        t.data.materials.append(C.mat_principled("Letras", **{"Base Color": (0.12, 0.09, 0.07, 1), "Roughness": 0.6}))
    except Exception as e:
        print("[aviso] inscricao", e)
    # bloco de transicao e rotunda
    caixa("Transicao", (0, 3.0, 12.0), (34, 9, 22.6), pedra)
    _frontao("Frontao 2", (0, -1.4, 23.3), 34, 5.6, 9.0, pedra, chumbo)
    cil("Tambor", (0, 32, 1.4 + 14.5), 29.0, 29.0, pedra, v=128)
    for i, (r, h) in enumerate(((29.3, 0.6), (29.4, 0.5))):
        cil(f"Cornija tambor {i}", (0, 32, 1.4 + 12 + i * 16.8), r, h, marmore, v=128)
    z0 = 1.4 + 29.0
    for i in range(5):                                     # degraus da cupula
        cil(f"Anel {i}", (0, 32, z0 + 0.9 * i + 0.45), 28.6 - i * 1.6, 0.9, pedra, v=128)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=48, radius=1, location=(0, 32, z0 + 3.4))
    cup = bpy.context.object; cup.name = "Cupula"; cup.scale = (22.3, 22.3, 13.5)
    bm = bmesh.new(); bm.from_mesh(cup.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.02], context="VERTS")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z > 0.985], context="VERTS")
    bm.to_mesh(cup.data); bm.free()
    cup.data.materials.append(chumbo)
    liso(cup, 60)
    cil("Oculo", (0, 32, z0 + 3.4 + 13.33), 3.6, 0.3, escuro)
    return {"pedra": pedra, "marmore": marmore, "granito": granito}


def _frontao(nome, c, larg, alt, prof, mat, mat_topo):
    bm = bmesh.new()
    h = larg / 2
    fr = [bm.verts.new((-h, 0, 0)), bm.verts.new((h, 0, 0)), bm.verts.new((0, 0, alt))]
    tr = [bm.verts.new((-h, prof, 0)), bm.verts.new((h, prof, 0)), bm.verts.new((0, prof, alt))]
    bm.faces.new(fr[::-1]); bm.faces.new(tr)
    for i in range(3):
        j = (i + 1) % 3
        bm.faces.new((fr[i], fr[j], tr[j], tr[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = objeto(nome, bm, mat)
    o.location = c
    # tímpano recuado + moldura: um segundo triangulo um pouco menor e mais escuro na frente
    bm = bmesh.new()
    k = 0.82
    t = [bm.verts.new((-h * k, -0.05, alt * 0.1)), bm.verts.new((h * k, -0.05, alt * 0.1)), bm.verts.new((0, -0.05, alt * 0.86))]
    bm.faces.new(t[::-1])
    tim = objeto(nome + " timpano", bm, C.mat_principled("Timpano", **{"Base Color": (0.55, 0.47, 0.38, 1), "Roughness": 0.8}))
    tim.location = (c[0], c[1] + 0.3, c[2])
    o.data.materials.append(mat_topo)
    return o


def _ruido_cor(m, c1, c2, escala=10.0):
    nt = m.node_tree
    p = nt.nodes.get("Principled BSDF")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = escala; nz.inputs["Detail"].default_value = 10
    nt.links.new(geo.outputs["Position"], nz.inputs["Vector"])
    nt.links.new(mix_cor(nt, c1, c2, nz.outputs["Fac"]), p.inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.08
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])


def praca(a, mat=None, tam=600):
    """Chao da praca (paralelepipedo da biblioteca) e casas simples em volta."""
    m = mat or tingir(C.bib.material_pbr("cobblestone_floor_01", escala=0.5, nome="Praca"), (0.95, 0.85, 0.72))
    bpy.ops.mesh.primitive_plane_add(size=tam, location=(0, 0, 0))
    bpy.context.object.data.materials.append(m)
    rnd = random.Random(11)
    cores = [(0.85, 0.55, 0.32), (0.9, 0.72, 0.45), (0.78, 0.42, 0.28), (0.92, 0.8, 0.6)]
    for i in range(26):
        lado = rnd.choice((-1, 1))
        x = lado * rnd.uniform(36, 80)
        y = rnd.uniform(-90, 90)
        if abs(x) < 45 and y > -40:
            x = lado * rnd.uniform(48, 80)
        w, d, h = rnd.uniform(10, 22), rnd.uniform(10, 20), rnd.uniform(12, 24)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, h / 2))
        o = bpy.context.object; o.scale = (w, d, h)
        mc = C.mat_principled(f"Casa {i}", **{"Base Color": (*rnd.choice(cores), 1), "Roughness": 0.85})
        o.data.materials.append(mc)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, h + 0.4))
        t = bpy.context.object; t.scale = (w + 0.8, d + 0.8, 0.8)
        t.data.materials.append(C.mat_principled(f"Telha {i}", **{"Base Color": (0.45, 0.16, 0.08, 1), "Roughness": 0.7}))
    # fonte com obelisco
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=5, depth=1.2, location=(0, -40, 0.6))
    bpy.context.object.data.materials.append(C.mat_principled("Fonte", **{"Base Color": (0.8, 0.74, 0.64, 1), "Roughness": 0.5}))
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.9, radius2=0.6, depth=14, location=(0, -40, 8.2))
    ob = bpy.context.object; ob.rotation_euler.z = math.pi / 4
    ob.data.materials.append(C.mat_principled("Obelisco", **{"Base Color": (0.55, 0.4, 0.33, 1), "Roughness": 0.5}))
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.62, radius2=0.0, depth=1.2, location=(0, -40, 15.8))
    bpy.context.object.rotation_euler.z = math.pi / 4


def foco_em(a, pos):
    e = bpy.data.objects.new("Foco", None)
    a.sc.collection.objects.link(e)
    e.location = pos
    return e


def lampada(a, nome, tipo, pos, alvo, energia, cor=(1, 1, 1), tam=1.0, spot=None):
    ld = bpy.data.lights.new(nome, tipo)
    ld.energy = energia
    ld.color = cor
    if tipo == "AREA":
        ld.size = tam
    elif tipo in ("POINT", "SPOT"):
        ld.shadow_soft_size = tam
    if tipo == "SPOT" and spot:
        ld.spot_size = math.radians(spot[0]); ld.spot_blend = spot[1]
    o = bpy.data.objects.new(nome, ld)
    a.sc.collection.objects.link(o)
    o.location = pos
    d = (Vector(alvo) - Vector(pos)).normalized()
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return o
