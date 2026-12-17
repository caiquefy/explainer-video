"""Gera <BIBLIOTECA>/materiais/materiais-base.blend com materiais prontos para reutilizar.

  blender -b --factory-startup -P materiais_criar.py

Cada material fica numa esfera de amostra (com fake user) e entra no biblioteca.json como tipo "material".
Para usar: biblioteca.material_salvo("Agua do mar").
"""
import bpy, json, os, sys
from datetime import date
from pathlib import Path

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import biblioteca as bib

bpy.ops.wm.read_factory_settings(use_empty=True)


def principled(nome, **vals):
    m = bpy.data.materials.new(nome)
    try:
        m.use_nodes = True
    except Exception:
        pass
    p = m.node_tree.nodes.get("Principled BSDF")
    for k, v in vals.items():
        p.inputs[k].default_value = v
    return m


def ripple(m, escala=5.0, forca=0.5):
    n, L = m.node_tree.nodes, m.node_tree.links
    nz = n.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = escala; nz.inputs["Detail"].default_value = 8
    bp = n.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = forca
    L.new(nz.outputs["Fac"], bp.inputs["Height"])
    L.new(bp.outputs["Normal"], n.get("Principled BSDF").inputs["Normal"])
    return m


MATS = [
    (ripple(principled("Agua do mar", **{"Base Color": (0.004, 0.018, 0.028, 1), "Roughness": 0.035, "IOR": 1.333})),
     "água", ["água", "mar", "oceano", "reflexo"], "ceu-azul"),
    (ripple(principled("Melaco", **{"Base Color": (0.035, 0.012, 0.003, 1), "Roughness": 0.08,
                                    "Coat Weight": 1.0, "Coat Roughness": 0.03}), 3.0, 0.15),
     "líquido", ["melaço", "líquido", "brilhante", "viscoso"], ""),
    (principled("Neve", **{"Base Color": (0.9, 0.92, 0.95, 1), "Roughness": 0.55, "Subsurface Weight": 0.2}),
     "terreno", ["neve", "inverno", "branco"], ""),
    (bib.material_pbr("red_brick_03", 0.4, "Tijolo vermelho"), "tijolo", ["tijolo", "parede", "prédio"], ""),
    (bib.material_pbr("cobblestone_floor_01", 0.5, "Paralelepipedo"), "pavimento", ["rua", "paralelepípedo", "chão"], ""),
]

for i, (m, *_rest) in enumerate(MATS):
    m.use_fake_user = True
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.45, location=(i * 1.1, 0, 0))
    o = bpy.context.object
    o.name = f"amostra_{m.name}"
    o.data.materials.append(m)
    bpy.ops.object.shade_smooth()

dest = bib.LIB / "materiais" / "materiais-base.blend"
dest.parent.mkdir(parents=True, exist_ok=True)
# imagens ficam referenciadas (caminho relativo a materiais/), nao embutidas
bpy.ops.wm.save_as_mainfile(filepath=str(dest), relative_remap=True)

cat_p = bib.LIB / "biblioteca.json"
cat = json.loads(cat_p.read_text(encoding="utf-8"))
cat["assets"] = [a for a in cat["assets"] if a["tipo"] != "material"]
for m, categoria, tags, usado in MATS:
    cat["assets"].append({
        "id": m.name, "tipo": "material", "categoria": categoria, "titulo": m.name, "tags": tags,
        "resolucao": "-", "arquivos": {"blend": "materiais/materiais-base.blend"},
        "fonte": "criado em código (curtos/blender/materiais_criar.py)", "licenca": "próprio",
        "data": date.today().isoformat(), "usado_em": [usado] if usado else [],
    })
cat["assets"].sort(key=lambda a: (a["tipo"], a.get("categoria", ""), a["id"]))
cat_p.write_text(json.dumps(cat, ensure_ascii=False, indent=2), encoding="utf-8")
print("[ok]", dest)
