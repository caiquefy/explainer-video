#!/usr/bin/env python3
"""
curtos/tools/nota.py — nota de 0 a 10 para vídeos curtos (qualquer MP4, de qualquer pipeline).

  python3 curtos/tools/nota.py video.mp4 [outro.mp4 ...]          nota técnica de cada vídeo
  python3 curtos/tools/nota.py video.mp4 --conteudo analise.json  + nota de conteúdo (gancho, curiosidade...)
  python3 curtos/tools/nota.py *.mp4 --md relatorio.md            tabela em Markdown
  python3 curtos/tools/nota.py video.mp4 --json nota.json         resultado em JSON

Técnica (medida no próprio arquivo, sem olhar o roteiro), pensada para retenção em público jovem:
  gancho     movimento nos 2 primeiros segundos e voz começando logo
  ritmo      intervalo médio entre mudanças visuais e o maior trecho parado
  duracao    15–30 s é o ideal para viralizar
  movimento  quanto a imagem se mexe ao longo do vídeo
  cor        cor/contraste (vídeo escuro e apagado perde no feed)
  audio      volume perto de -14 LUFS e sem buracos de silêncio

Conteúdo (opcional, preenchido por quem analisa o roteiro e os quadros, 0–10 cada):
  {"gancho_texto": 8, "curiosidade": 7, "tema_jovem": 6, "payoff": 7, "clareza": 8,
   "arte": 5, "texto_claro": 6, "comentario": "..."}
  arte = qualidade visual (emoji/formas básicas <= 5; ilustração ou 3D bem feito >= 8).
  Com "arte", a nota final nunca passa de arte + 2.

Nota final = 55% técnica + 45% conteúdo (ou só técnica, se não houver conteúdo).
Veredito: >= 8 potencial viral · 6,5–7,9 bom, ajustar · 5–6,4 simples · < 5 amador.
"""
import argparse
import json
import os
import re
import subprocess
import sys

import numpy as np

PESOS = {"gancho": 0.25, "ritmo": 0.25, "duracao": 0.15, "movimento": 0.10, "cor": 0.10, "audio": 0.15}
CONTEUDO = ["gancho_texto", "curiosidade", "tema_jovem", "payoff", "clareza", "arte", "texto_claro"]
FPS = 4


def frames(path, w=36, h=64):
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-vf", f"fps={FPS},scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3).astype(np.float32)


def audio_stats(path, dur):
    r = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn", "-af", "silencedetect=noise=-35dB:d=0.45,ebur128", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    err = r.stderr
    if "Audio:" not in err:
        return {"tem_audio": False}
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
    lufs = float(m[-1]) if m else None
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    gaps = []
    inicio_voz = 0.0
    for i, s in enumerate(starts):
        e = ends[i] if i < len(ends) else dur
        if s <= 0.05:
            inicio_voz = e
            continue
        if e >= dur - 0.3:
            continue  # silêncio do fim não conta
        gaps.append(round(e - s, 2))
    silencio_total = sum((ends[i] if i < len(ends) else dur) - s for i, s in enumerate(starts))
    return {"tem_audio": True, "lufs": lufs, "inicio_voz": round(inicio_voz, 2), "buracos": gaps, "silencio_pct": round(100 * silencio_total / max(dur, 0.1), 1)}


def medir(path):
    a = frames(path)
    g = a.mean(3)
    dur = len(g) / FPS
    d1 = np.abs(g[1:] - g[:-1]).mean((1, 2)) if len(g) > 1 else np.zeros(1)
    d2 = np.abs(g[2:] - g[:-2]).mean((1, 2)) if len(g) > 2 else np.zeros(1)
    eventos, last = [], -9.0
    for i, v in enumerate(d2):
        t = (i + 2) / FPS
        if v > 10 and t - last > 0.6:
            eventos.append(t)
            last = t
    trechos = np.diff([0.0] + eventos + [dur])
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    rg, yb = R - G, 0.5 * (R + G) - B
    cor = np.sqrt(rg.std((1, 2)) ** 2 + yb.std((1, 2)) ** 2) + 0.3 * np.sqrt(rg.mean((1, 2)) ** 2 + yb.mean((1, 2)) ** 2)
    return {
        "duracao": round(dur, 1),
        "mudancas": len(eventos),
        "intervalo_medio": round(dur / max(1, len(eventos)), 2),
        "maior_trecho_parado": round(float(trechos.max()), 1),
        "primeira_mudanca": eventos[0] if eventos else None,
        "movimento": round(float(d1.mean()), 2),
        "movimento_2s": round(float(d1[: 2 * FPS].mean()), 2),
        "brilho": round(float(g.mean()), 1),
        "colorido": round(float(cor.mean()), 1),
        **audio_stats(path, dur),
    }


def faixa(v, regras, padrao):
    for lim, nota in regras:
        if v <= lim:
            return nota
    return padrao


def notas_tecnicas(m):
    n, dicas = {}, []
    # gancho
    gk = 10 if m["movimento_2s"] >= 3 else 7 if m["movimento_2s"] >= 1.5 else 4
    if m.get("tem_audio") and m.get("inicio_voz", 0) > 1.0:
        gk -= 3
    elif m.get("tem_audio") and m.get("inicio_voz", 0) > 0.4:
        gk -= 1
    n["gancho"] = max(0, gk)
    if n["gancho"] < 7:
        dicas.append("Gancho: o 1º segundo está parado. Comece com a imagem de choque já em movimento e a voz no quadro 0.")
    # ritmo
    rt = faixa(m["intervalo_medio"], [(2.5, 10), (3.5, 8), (4.5, 6), (6, 4)], 2)
    if m["maior_trecho_parado"] > 10:
        rt -= 3
    elif m["maior_trecho_parado"] > 6:
        rt -= 2
    n["ritmo"] = max(0, rt)
    if n["ritmo"] < 7:
        dicas.append(f"Ritmo: muda a imagem a cada {m['intervalo_medio']:.1f} s e fica {m['maior_trecho_parado']:.0f} s sem mudar. Para jovem, corte a cada 1,5–2,5 s.")
    # duração
    n["duracao"] = faixa(m["duracao"], [(14, 6), (30, 10), (40, 7), (60, 4)], 2)
    if n["duracao"] < 7:
        dicas.append(f"Duração: {m['duracao']:.0f} s. Vídeos de 15–30 s são vistos até o fim muito mais vezes.")
    # movimento
    n["movimento"] = faixa(-m["movimento"], [(-5, 10), (-3, 7), (-1.5, 5)], 2)
    if n["movimento"] < 6:
        dicas.append("Movimento: a imagem fica quase parada. Use zoom, elementos entrando e legenda animada.")
    # cor
    cr = faixa(-m["colorido"], [(-45, 10), (-30, 7), (-20, 5)], 3)
    if m["brilho"] < 40:
        cr -= 2
    n["cor"] = max(0, cr)
    if n["cor"] < 6:
        dicas.append("Cor: visual escuro e apagado. Use fundo com contraste e 1–2 cores vivas de destaque.")
    # áudio
    if not m.get("tem_audio"):
        n["audio"] = 0
        dicas.append("Áudio: o vídeo não tem som.")
    else:
        au = 10 if m["lufs"] is not None and -16.5 <= m["lufs"] <= -11.5 else 6
        au -= min(4, len([g for g in m["buracos"] if g >= 0.6]))
        n["audio"] = max(0, au)
        if n["audio"] < 7:
            dicas.append(f"Áudio: volume {m['lufs']} LUFS (alvo -14) e {len(m['buracos'])} pausa(s) de silêncio no meio.")
    tec = sum(n[k] * p for k, p in PESOS.items())
    return n, round(tec, 1), dicas


def veredito(x):
    return "potencial viral" if x >= 8 else "bom, ajustar" if x >= 6.5 else "simples" if x >= 5 else "amador"


def avaliar(path, conteudo=None):
    m = medir(path)
    n, tec, dicas = notas_tecnicas(m)
    res = {"arquivo": os.path.basename(path), "medidas": m, "tecnica": n, "nota_tecnica": tec}
    if conteudo:
        vals = [float(conteudo[k]) for k in CONTEUDO if k in conteudo]
        cont = round(sum(vals) / len(vals), 1) if vals else None
        res["conteudo"] = {k: conteudo[k] for k in CONTEUDO if k in conteudo}
        res["nota_conteudo"] = cont
        if conteudo.get("comentario"):
            res["comentario"] = conteudo["comentario"]
        final = round(0.55 * tec + 0.45 * cont, 1) if cont is not None else tec
        # arte amadora trava a nota: ritmo bom não salva visual simples
        if "arte" in conteudo and final > float(conteudo["arte"]) + 2:
            final = round(float(conteudo["arte"]) + 2, 1)
            res["teto_arte"] = True
        if "arte" in conteudo and float(conteudo["arte"]) < 6:
            dicas.insert(0, "Arte: visual simples (emoji/formas básicas). Use ilustração ou cena 3D de verdade nas cenas principais.")
        if "texto_claro" in conteudo and float(conteudo["texto_claro"]) < 6:
            dicas.insert(0, "Texto: confuso na tela. Uma frase curta por vez, números em algarismos, sem textos extras competindo.")
    else:
        final = tec
    res["nota"] = final
    res["veredito"] = veredito(final)
    res["dicas"] = dicas[:3]
    return res


def main():
    ap = argparse.ArgumentParser(description="Nota de 0 a 10 para vídeos curtos")
    ap.add_argument("videos", nargs="+")
    ap.add_argument("--conteudo", help="JSON com a nota de conteúdo (um objeto, ou {arquivo: objeto} para vários vídeos)")
    ap.add_argument("--json", help="grava o resultado em JSON")
    ap.add_argument("--md", help="grava uma tabela em Markdown")
    ap.add_argument("--minima", type=float, default=None, help="sai com código 4 se algum vídeo ficar abaixo")
    args = ap.parse_args()

    cont_all = None
    if args.conteudo:
        with open(args.conteudo, encoding="utf-8") as f:
            cont_all = json.load(f)
    out = []
    for v in args.videos:
        c = None
        if cont_all:
            c = cont_all if any(k in cont_all for k in CONTEUDO) else cont_all.get(os.path.basename(v))
        r = avaliar(v, c)
        out.append(r)
        m = r["medidas"]
        print(f"{r['nota']:4.1f}  {r['veredito']:<15} {r['arquivo']}  ({m['duracao']:.0f} s, muda a cada {m['intervalo_medio']:.1f} s, técnica {r['nota_tecnica']}"
              + (f", conteúdo {r['nota_conteudo']}" if "nota_conteudo" in r else "") + ")")
        for d in r["dicas"]:
            print(f"      - {d}")
    out.sort(key=lambda r: -r["nota"])
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(out if len(out) > 1 else out[0], f, ensure_ascii=False, indent=2)
    if args.md:
        lines = ["| Nota | Veredito | Vídeo | Duração | Muda a cada | Maior trecho parado | Gancho | Ritmo | Cor | Áudio |", "|---|---|---|---|---|---|---|---|---|---|"]
        for r in out:
            m, t = r["medidas"], r["tecnica"]
            lines.append(f"| **{r['nota']}** | {r['veredito']} | {r['arquivo']} | {m['duracao']:.0f} s | {m['intervalo_medio']:.1f} s | {m['maior_trecho_parado']:.0f} s | {t['gancho']} | {t['ritmo']} | {t['cor']} | {t['audio']} |")
        with open(args.md, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    if args.minima is not None and any(r["nota"] < args.minima for r in out):
        sys.exit(4)


if __name__ == "__main__":
    main()
