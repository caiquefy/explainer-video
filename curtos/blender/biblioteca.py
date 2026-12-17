"""Ajudantes para usar a Biblioteca dentro de scripts do Blender.

    import sys; sys.path.append(r"C:/Projetos IA/Ferramentas/explainer-video/curtos/blender")
    import biblioteca as bib
    bib.ceu_hdri("snow_field_puresky", forca=1.0)
    mat = bib.material_pbr("red_brick_03", escala=0.4)      # textura da biblioteca -> material
    mat = bib.material_salvo("Agua do mar")                  # material pronto de materiais/*.blend
    bib.procurar(tipo="textura", tag="tijolo")

Caminho: variavel de ambiente BIBLIOTECA (padrao C:/Projetos IA/Biblioteca).
"""
import json, os
from pathlib import Path

LIB = Path(os.environ.get("BIBLIOTECA", "C:/Projetos IA/Biblioteca"))


def catalogo():
    return json.loads((LIB / "biblioteca.json").read_text(encoding="utf-8"))["assets"]


def asset(aid, tipo=None):
    for a in catalogo():
        if a["id"] == aid and (tipo is None or a["tipo"] == tipo):
            return a
    raise KeyError(f"asset '{aid}' nao esta no biblioteca.json (baixe com polyhaven_baixar.py)")


def arquivo(aid, chave, tipo=None):
    return str(LIB / asset(aid, tipo)["arquivos"][chave])


def procurar(tipo=None, categoria=None, tag=None):
    return [a["id"] for a in catalogo()
            if (tipo is None or a["tipo"] == tipo)
            and (categoria is None or a.get("categoria") == categoria)
            and (tag is None or tag in a.get("tags", []))]


def ceu_hdri(aid, forca=1.0, rotacao_graus=0.0):
    import bpy, math
    sc = bpy.context.scene
    w = sc.world or bpy.data.worlds.new("Mundo")
    sc.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree
    nt.nodes.clear()
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value[2] = math.radians(rotacao_graus)
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(arquivo(aid, "hdr", "hdri"), check_existing=True)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = forca
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    return w


def material_pbr(aid, escala=0.4, nome=None, projecao="BOX"):
    """Material Principled com diffuse/normal/roughness da biblioteca, mapeado por posicao no mundo
    (nao precisa de UV). escala = repeticoes por metro."""
    import bpy
    a = asset(aid, "textura")
    m = bpy.data.materials.new(nome or aid)
    try:
        m.use_nodes = True
    except Exception:
        pass
    n, L = m.node_tree.nodes, m.node_tree.links
    p = n.get("Principled BSDF")
    geo = n.new("ShaderNodeNewGeometry")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (escala, escala, escala)
    L.new(geo.outputs["Position"], mp.inputs["Vector"])

    def img(chave, cor):
        t = n.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(LIB / a["arquivos"][chave]), check_existing=True)
        if not cor:
            t.image.colorspace_settings.name = "Non-Color"
        t.projection = projecao
        t.projection_blend = 0.2
        L.new(mp.outputs["Vector"], t.inputs["Vector"])
        return t

    if "diff" in a["arquivos"]:
        L.new(img("diff", True).outputs["Color"], p.inputs["Base Color"])
    if "rough" in a["arquivos"]:
        L.new(img("rough", False).outputs["Color"], p.inputs["Roughness"])
    if "nor_gl" in a["arquivos"]:
        nm = n.new("ShaderNodeNormalMap")
        L.new(img("nor_gl", False).outputs["Color"], nm.inputs["Color"])
        L.new(nm.outputs["Normal"], p.inputs["Normal"])
    return m


def material_salvo(nome, arquivo_blend="materiais/materiais-base.blend"):
    """Importa (append) um material pronto de um .blend da pasta materiais/."""
    import bpy
    if nome in bpy.data.materials:
        return bpy.data.materials[nome]
    with bpy.data.libraries.load(str(LIB / arquivo_blend), link=False) as (src, dst):
        dst.materials = [nome]
    return bpy.data.materials[nome]
