"""Renderiza varias tomadas numa unica sessao do Blender (sem reabrir o programa a cada tomada).

    blender -b --factory-startup -P lote.py -- --lista lista.json

lista.json: [{"script": "C:/.../t01-....py", "args": ["--anim", "C:/.../entrada/f_", "--rapido", ...],
              "marca": "C:/.../pronto.json"}, ...]
Cada tomada roda como se fosse chamada sozinha (sys.argv trocado). Ao terminar, grava "marca" com
{"ok": true|false, "segundos": ..., "erro": "..."} para o renderizar.ps1 ir processando em paralelo.
"""
import sys, os, json, time, runpy, traceback

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
lista = json.load(open(argv[argv.index("--lista") + 1], encoding="utf-8-sig"))
base_argv = sys.argv[: sys.argv.index("--")] if "--" in sys.argv else sys.argv[:]

for item in lista:
    t0 = time.time()
    sys.argv = base_argv + ["--"] + item["args"]
    res = {"ok": True}
    try:
        runpy.run_path(item["script"], run_name="__main__")
    except SystemExit:
        pass
    except Exception:
        res = {"ok": False, "erro": traceback.format_exc()[-2000:]}
        print(res["erro"])
    res["segundos"] = round(time.time() - t0, 1)
    tmp = item["marca"] + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(res, f)
    os.replace(tmp, item["marca"])
    print(f"[lote] {os.path.basename(item['script'])} {'ok' if res['ok'] else 'ERRO'} {res['segundos']} s", flush=True)
