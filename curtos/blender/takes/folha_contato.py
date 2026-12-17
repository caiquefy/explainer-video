"""Folha de contato: renderiza o quadro do meio de cada tomada e junta tudo num PNG com o nome embaixo.

    python folha_contato.py <pasta das tomadas> <saida.png> [--escala 50] [--amostras 24] [--colunas 5] [t01 t02 ...]

Cada tomada e renderizada numa sessao propria do Blender (em GPU: OptiX no Cycles, Eevee).
"""
import argparse, os, subprocess, sys, time
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BLENDER = os.environ.get("BLENDER", r"C:\Projetos IA\Ferramentas\Blender 5.3\blender.exe")

ap = argparse.ArgumentParser()
ap.add_argument("pasta")
ap.add_argument("saida")
ap.add_argument("--escala", type=int, default=50)
ap.add_argument("--amostras", type=int, default=24)
ap.add_argument("--colunas", type=int, default=5)
ap.add_argument("--quadro", type=int, default=0)
ap.add_argument("nomes", nargs="*")
a = ap.parse_args()

pasta = Path(a.pasta)
scripts = sorted(p for p in pasta.glob("t*.py") if not a.nomes or any(p.stem.startswith(n) for n in a.nomes))
tmp = Path(os.environ.get("TEMP", "/tmp")) / "folha-contato"
tmp.mkdir(parents=True, exist_ok=True)
ims = []
for s in scripts:
    png = tmp / f"{s.stem}.png"
    t0 = time.time()
    cmd = [BLENDER, "-b", "--factory-startup", "-P", str(s), "--", "--previa", str(png),
           "--escala", str(a.escala), "--amostras", str(a.amostras)]
    if a.quadro:
        cmd += ["--quadro", str(a.quadro)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    ok = png.exists() and "[ok]" in r.stdout
    print(f"{s.stem}: {'ok' if ok else 'ERRO'} {time.time() - t0:.0f} s", flush=True)
    if not ok:
        print("\n".join(l for l in (r.stdout + r.stderr).splitlines() if "Error" in l or "Traceback" in l or 'File "' in l)[-1500:])
        continue
    ims.append((s.stem, Image.open(png).convert("RGB")))

if not ims:
    sys.exit("nenhuma tomada renderizada")
w, h = ims[0][1].size
leg = 34
cols = min(a.colunas, len(ims))
linhas = (len(ims) + cols - 1) // cols
folha = Image.new("RGB", (cols * w, linhas * (h + leg)), (18, 16, 14))
d = ImageDraw.Draw(folha)
try:
    fonte = ImageFont.truetype("arial.ttf", 20)
except Exception:
    fonte = ImageFont.load_default()
for i, (nome, im) in enumerate(ims):
    x, y = (i % cols) * w, (i // cols) * (h + leg)
    folha.paste(im.resize((w, h)), (x, y))
    d.text((x + 8, y + h + 6), nome, fill=(232, 178, 95), font=fonte)
Path(a.saida).parent.mkdir(parents=True, exist_ok=True)
folha.save(a.saida, optimize=True)
print("folha:", a.saida, folha.size)
