"""Baixa um asset do Poly Haven (CC0) para a Biblioteca e registra no biblioteca.json.

Uso:
  python polyhaven_baixar.py <id> [<id> ...] [--res 2k] [--categoria tijolo] [--tags "rua,inverno"] [--usado-em ceu-azul]
  python polyhaven_baixar.py --buscar brick              # procura ids (nome ou tag)
O tipo (hdri / textura / modelo) vem da propria API. Arquivo ja baixado nao e baixado de novo.

Organizacao (BIBLIOTECA = variavel de ambiente, padrao C:/Projetos IA/Biblioteca):
  hdri/<id>/<id>_<res>.hdr
  texturas/<categoria>/<id>/<id>_{diff,nor_gl,rough,disp}_<res>.jpg
  modelos/<categoria>/<id>/<id>_<res>.blend (+ texturas do modelo)
"""
import argparse, json, os, sys, urllib.request
from datetime import date
from pathlib import Path

LIB = Path(os.environ.get("BIBLIOTECA", "C:/Projetos IA/Biblioteca"))
API = "https://api.polyhaven.com"
UA = {"User-Agent": "biblioteca-videos/1.0"}
MAPAS = {"Diffuse": "diff", "nor_gl": "nor_gl", "Rough": "rough", "Displacement": "disp"}
TIPOS = {0: "hdri", 1: "textura", 2: "modelo"}

# categoria da textura a partir do id / tags (primeira que bater)
CATEGORIAS = [
    ("tijolo", ["brick"]), ("pavimento", ["cobble", "paving", "pavement", "asphalt", "road"]),
    ("madeira", ["wood", "plank", "bark"]), ("pedra", ["rock", "stone", "cliff", "boulder"]),
    ("concreto", ["concrete", "plaster", "cement"]), ("metal", ["metal", "rust", "iron", "steel"]),
    ("terreno", ["ground", "dirt", "soil", "mud", "sand", "gravel", "grass", "forest", "snow"]),
    ("telhado", ["roof", "tile"]), ("tecido", ["fabric", "cloth", "leather"]),
]
TAGS_PT = {
    "snow": "neve", "winter": "inverno", "overcast": "nublado", "sky": "céu", "skies": "céu",
    "pure skies": "céu puro", "outdoor": "externo", "indoor": "interno", "urban": "urbano",
    "nature": "natureza", "field": "campo", "brick": "tijolo", "bricks": "tijolo", "red": "vermelho",
    "wall": "parede", "cobblestone": "paralelepípedo", "floor": "chão", "road": "rua", "street": "rua",
    "stone": "pedra", "rock": "pedra", "wood": "madeira", "metal": "metal", "sunset": "pôr do sol",
    "sunrise": "nascer do sol", "night": "noite", "clear": "limpo", "partly cloudy": "parcialmente nublado",
    "midday": "meio-dia", "morning-afternoon": "manhã/tarde", "low contrast": "baixo contraste",
    "high contrast": "alto contraste", "natural light": "luz natural", "artificial light": "luz artificial",
    "sea": "mar", "ocean": "mar", "beach": "praia", "water": "água", "sand": "areia", "grass": "grama",
    "forest": "floresta", "tree": "árvore", "city": "cidade", "building": "prédio", "old": "antigo",
    "dirty": "sujo", "clean": "limpo", "path": "caminho", "town": "cidade", "europe": "europa",
    "footprint": "pegadas", "terrain": "terreno", "ground": "chão", "pavement": "calçada",
    "man made": "construído", "brick wall": "parede de tijolo",
}


def http(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read()


def jget(url):
    return json.loads(http(url))


def baixar(url, dest: Path):
    if dest.exists() and dest.stat().st_size > 0:
        return "já existe"
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    tmp.write_bytes(http(url))
    tmp.replace(dest)
    return f"{dest.stat().st_size // 1024} KB"


def cat_path():
    return LIB / "biblioteca.json"


def ler_catalogo():
    p = cat_path()
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"versao": 1, "assets": []}


def gravar_catalogo(cat):
    cat["assets"].sort(key=lambda a: (a["tipo"], a.get("categoria", ""), a["id"]))
    cat_path().write_text(json.dumps(cat, ensure_ascii=False, indent=2), encoding="utf-8")


def upsert(cat, entrada):
    for i, a in enumerate(cat["assets"]):
        if a["id"] == entrada["id"] and a["tipo"] == entrada["tipo"]:
            entrada["usado_em"] = sorted(set(a.get("usado_em", [])) | set(entrada.get("usado_em", [])))
            entrada["data"] = a.get("data", entrada["data"])
            cat["assets"][i] = entrada
            return
    cat["assets"].append(entrada)


def tags_pt(info, extra):
    brutas = [t.lower() for t in info.get("tags", []) + info.get("categories", [])]
    out = [TAGS_PT[t] for t in brutas if t in TAGS_PT] + [t.strip() for t in extra if t.strip()]
    return sorted(set(out))


def categoria_de(aid, info, tipo):
    if tipo == "hdri":
        cats = [c.lower() for c in info.get("categories", [])]
        return "céu" if ("skies" in cats or "pure skies" in cats) else ("interno" if "indoor" in cats else "externo")
    alvo = " ".join([aid] + [t.lower() for t in info.get("tags", []) + info.get("categories", [])])
    for cat, chaves in CATEGORIAS:
        if any(k in alvo for k in chaves):
            return cat
    return "outros"


def rel(p: Path):
    return str(p.relative_to(LIB)).replace("\\", "/")


def baixar_asset(aid, res, categoria=None, extra_tags=(), usado_em=None):
    info = jget(f"{API}/info/{aid}")
    files = jget(f"{API}/files/{aid}")
    tipo = TIPOS.get(info.get("type"), "textura")
    categoria = categoria or categoria_de(aid, info, tipo)
    arquivos = {}
    if tipo == "hdri":
        f = files["hdri"][res]["hdr"]
        d = LIB / "hdri" / aid / f"{aid}_{res}.hdr"
        print(aid, "hdr", baixar(f["url"], d)); arquivos["hdr"] = rel(d)
    elif tipo == "textura":
        for mapa, suf in MAPAS.items():
            if mapa in files and res in files[mapa]:
                f = files[mapa][res].get("jpg") or files[mapa][res].get("png")
                d = LIB / "texturas" / categoria / aid / f"{aid}_{suf}_{res}{Path(f['url']).suffix}"
                print(aid, suf, baixar(f["url"], d)); arquivos[suf] = rel(d)
    else:
        blend = files["blend"][res]["blend"]
        base = LIB / "modelos" / categoria / aid
        d = base / f"{aid}_{res}.blend"
        print(aid, "blend", baixar(blend["url"], d)); arquivos["blend"] = rel(d)
        for sub, inc in (blend.get("include") or {}).items():
            baixar(inc["url"], base / sub)   # texturas referenciadas pelo .blend, caminho relativo
    upsert(cat := ler_catalogo(), {
        "id": aid, "tipo": tipo, "categoria": categoria, "titulo": info.get("name", aid),
        "tags": tags_pt(info, extra_tags), "resolucao": res, "arquivos": arquivos,
        "fonte": f"https://polyhaven.com/a/{aid}", "licenca": "CC0",
        "autores": list((info.get("authors") or {}).keys()),
        "data": date.today().isoformat(), "usado_em": [usado_em] if usado_em else [],
    })
    gravar_catalogo(cat)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--res", default="2k")
    ap.add_argument("--categoria")
    ap.add_argument("--tags", default="", help="tags extras em PT, separadas por vírgula")
    ap.add_argument("--usado-em")
    ap.add_argument("--buscar")
    a = ap.parse_args()
    if a.buscar:
        termo = a.buscar.lower()
        for n, v in jget(f"{API}/assets").items():
            if termo in n or termo in " ".join(v.get("tags", [])).lower():
                print(f"{TIPOS.get(v.get('type'), '?'):8} {n}")
        return
    if not a.ids:
        ap.error("informe ao menos um id")
    LIB.mkdir(parents=True, exist_ok=True)
    for aid in a.ids:
        baixar_asset(aid, a.res, a.categoria, a.tags.split(","), a.usado_em)
    print("catálogo:", cat_path())


if __name__ == "__main__":
    sys.exit(main())
