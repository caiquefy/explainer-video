#!/usr/bin/env node
/**
 * curtos/tools/storyboard.mjs — confere o roteiro/storyboard antes de gastar tempo com voz e render.
 *
 *   node curtos/tools/storyboard.mjs <filme>            checa e escreve storyboard.md
 *   node curtos/tools/storyboard.mjs <filme> --png      + folha de contato (out/storyboard.png)
 *   node curtos/tools/storyboard.mjs <filme> --aprovar  marca aprovado (só com 0 erros)
 *
 * Erros travam o build: legenda rápida demais (>21 caracteres/s), cena com número/dado
 * sem fonte, fonte sem URL, visual desconhecido, film.json mudou depois de aprovado.
 */
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL, fileURLToPath } from "node:url";
import { execFileSync } from "node:child_process";
import {
  parseArgs, die, loadFilm, saveJson, contentHash, plain, wordCount, shotTimes,
  VISUAIS, prepareStage, CURTOS_ROOT, CANAL_PADRAO,
} from "./lib.mjs";

const NUM_PALAVRAS = /\b(\d|dez|vinte|trinta|quarenta|cinquenta|sessenta|setenta|oitenta|noventa|cem|cento|duzent|trezent|quatrocent|quinhent|seiscent|setecent|oitocent|novecent|mil|milh|bilh|trilh|metade|dobro|triplo|por ?cento|porcento|%)/i;

export function checkFilm(film, timing, cfg = CANAL_PADRAO) {
  const L = cfg.legenda, Dur = cfg.duracao, G = cfg.gancho;
  const erros = [];
  const avisos = [];
  const shots = film.shots || [];
  if (!film.id || !/^[a-z0-9-]+$/.test(film.id)) erros.push(`id "${film.id}" inválido (use minúsculas, números e hífen)`);
  if (!shots.length) erros.push("nenhuma cena em shots");
  const fontes = new Map((film.fontes || []).map((f) => [f.id, f]));
  for (const f of film.fontes || []) {
    if (!f.id) erros.push("fonte sem id");
    if (!/^https?:\/\/[^/\s]+\.[^/\s]+/.test(f.url || "") || /\.\.\./.test(f.url)) erros.push(`fonte "${f.id}" sem URL de verdade`);
  }
  const times = shotTimes(film, timing, (cfg.voz?.palavras_por_minuto || 240) / 60);
  const first = shots[0];
  if (first && G.pergunta && !/\?/.test(first.voz || "")) avisos.push("cena 1: o gancho não é uma pergunta");
  if (first && wordCount(first.voz) > G.max_palavras) avisos.push(`cena 1: gancho com ${wordCount(first.voz)} palavras (máx. ${G.max_palavras} neste canal)`);

  shots.forEach((s, i) => {
    const n = `cena ${i + 1}`;
    if (!plain(s.voz)) erros.push(`${n}: sem "voz"`);
    if (!plain(s.legenda)) erros.push(`${n}: sem "legenda"`);
    const leg = plain(s.legenda);
    if (leg.length > L.max_caracteres) erros.push(`${n}: legenda com ${leg.length} caracteres (máx. ${L.max_caracteres})`);
    else if (leg.length > L.aviso_caracteres) avisos.push(`${n}: legenda com ${leg.length} caracteres (ideal até ${L.aviso_caracteres})`);
    const dur = times.shots[i].fim - times.shots[i].ini;
    const cps = leg.length / Math.max(0.1, dur);
    const tag = times.real ? "" : " (estimado, sem take)";
    if ((film.legenda_modo || cfg.legenda_modo) === "palavras" && times.real) {
      // legenda palavra a palavra acompanha a voz; a frase-chave não aparece na tela
    } else if (cps > L.cps_erro) erros.push(`${n}: legenda rápida demais, ${cps.toFixed(1)} caracteres/s em ${dur.toFixed(2)} s${tag}`);
    else if (cps > L.cps_aviso) avisos.push(`${n}: legenda ${cps.toFixed(1)} caracteres/s em ${dur.toFixed(2)} s${tag}`);
    const tipo = s.visual?.tipo || "titulo";
    if (!VISUAIS.has(tipo)) erros.push(`${n}: visual "${tipo}" não existe (${[...VISUAIS].join(", ")})`);
    const temDado = NUM_PALAVRAS.test(plain(s.voz)) || NUM_PALAVRAS.test(leg) || tipo === "numero" || tipo === "comparacao" || tipo === "escala";
    if (s.fonte && !fontes.has(s.fonte)) erros.push(`${n}: fonte "${s.fonte}" não está em "fontes"`);
    if (temDado && !s.fonte) erros.push(`${n}: tem número/dado e não tem "fonte"`);
    // regra: nenhuma tomada fica mais de take_max_s na tela (zoom na mesma tomada não conta como corte)
    const nt = Array.isArray(film.fundo_takes) ? film.fundo_takes.filter((k) => k.cena === i).length : 1;
    const fimCena = i === shots.length - 1 ? times.dur : times.shots[i].fim;
    const slot = (fimCena - times.shots[i].ini) / Math.max(1, nt);
    const tmax = cfg.take_max_s ?? 3;
    if (Array.isArray(film.fundo_takes) && nt === 0) erros.push(`${n}: sem tomada em fundo_takes`);
    else if (slot > tmax + 0.05) (times.real ? erros : avisos).push(`${n}: tomada de ${slot.toFixed(1)} s na tela (máx. ${tmax} s); ponha mais tomadas nesta cena`);
  });

  if (film.fundo_video && !Array.isArray(film.fundo_takes)) erros.push("fundo_video é uma tomada contínua só; use fundo_takes (uma tomada diferente a cada ≤3 s)");
  if (times.dur > Dur.limite) erros.push(`duração ${times.dur.toFixed(1)} s (máx. ${Dur.limite})`);
  else if (times.dur < Dur.ideal_min || times.dur > Dur.ideal_max) avisos.push(`duração ${times.dur.toFixed(1)} s (ideal ${Dur.ideal_min}–${Dur.ideal_max} s)`);
  if (film.aprovado === true && film.aprovado_hash && film.aprovado_hash !== contentHash(film)) {
    erros.push("film.json mudou depois da aprovação: rode de novo com --aprovar");
  }
  return { erros, avisos, times };
}

function writeStoryboardMd(p, film, times) {
  const fontes = new Map((film.fontes || []).map((f) => [f.id, f]));
  const rows = (film.shots || []).map((s, i) => {
    const t = times.shots[i];
    const f = s.fonte ? fontes.get(s.fonte) : null;
    const fonte = f ? `[${f.curto || f.id}](${f.url})` : "";
    const esc = (x) => plain(x).replace(/\|/g, "\\|");
    return `| ${i + 1} | ${t.ini.toFixed(1)}–${t.fim.toFixed(1)} | ${esc(s.voz)} | ${esc(s.legenda)} | ${s.visual?.tipo || "titulo"} | ${fonte} |`;
  });
  const md = `# ${film.titulo || film.id}

Duração ${times.dur.toFixed(1)} s${times.real ? " (tempos do take)" : " (estimada, ainda sem take)"} · ${film.aprovado ? "**aprovado**" : "**rascunho**"}

| # | tempo (s) | voz | legenda | visual | fonte |
|---|---|---|---|---|---|
${rows.join("\n")}

## Fontes
${(film.fontes || []).map((f) => `- ${f.titulo || f.id}: ${f.url}`).join("\n") || "- (nenhuma)"}
`;
  fs.writeFileSync(p.storyboardMd, md);
}

async function contactSheet(p, film, times, cfg) {
  const { launchHeadlessBrowser } = await import(pathToFileURL(path.join(CURTOS_ROOT, "../core/render/browser.mjs")).href);
  const { startStaticServer } = await import(pathToFileURL(path.join(CURTOS_ROOT, "../core/render/server.mjs")).href);
  const stage = prepareStage(p.dir, { cfg, film });
  const browser = await launchHeadlessBrowser();
  const srv = await startStaticServer({ rootDir: stage.dir });
  fs.mkdirSync(p.out, { recursive: true });
  const frames = [];
  try {
    const ctx = await browser.newContext({ viewport: { width: 1080, height: 1920 } });
    const page = await ctx.newPage();
    await page.goto(`${srv.baseUrl}/index.html?aspect=9:16&capture=1`, { waitUntil: "networkidle" });
    await page.waitForFunction(() => window.READY === true);
    for (let i = 0; i < times.shots.length; i++) {
      const s = times.shots[i];
      const d = s.fim - s.ini;
      const t = s.ini + Math.min(d - 0.1, Math.max(1.2, d * 0.85));
      await page.evaluate((x) => window.seekTo(x), t);
      const f = path.join(stage.dir, `q${String(i).padStart(2, "0")}.jpg`);
      fs.writeFileSync(f, await page.screenshot({ type: "jpeg", quality: 85 }));
      frames.push(f);
    }
    await ctx.close();
  } finally {
    await srv.close();
    await browser.close();
  }
  const cols = Math.min(5, frames.length);
  const rows = Math.ceil(frames.length / cols);
  const out = path.join(p.out, "storyboard.png");
  execFileSync("ffmpeg", [
    "-y", "-loglevel", "error", "-framerate", "1", "-i", path.join(stage.dir, "q%02d.jpg"),
    "-vf", `scale=360:640,tile=${cols}x${rows}:padding=12:margin=12:color=0x111111`, "-frames:v", "1", out,
  ]);
  stage.cleanup();
  return out;
}

const isMain = process.argv[1] && path.resolve(process.argv[1]) === path.resolve(fileURLToPath(import.meta.url));
if (isMain) {
  const { pos, opt } = parseArgs(process.argv.slice(2));
  if (!pos[0] || opt.help) {
    console.log("Uso: node curtos/tools/storyboard.mjs <pasta-do-filme> [--png] [--aprovar] [--canal <pasta-do-canal>]");
    process.exit(pos[0] ? 0 : 1);
  }
  const { p, film, timing, cfg, canal } = loadFilm(pos[0], { canal: opt.canal });
  console.log(`canal: ${canal ? `${cfg.nome || cfg.id} (${cfg.handle || "sem @"})` : "nenhum (padrões)"}`);
  const { erros, avisos, times } = checkFilm(film, timing, cfg);
  writeStoryboardMd(p, film, times);
  for (const a of avisos) console.log(`aviso: ${a}`);
  for (const e of erros) console.log(`ERRO: ${e}`);
  console.log(`${film.shots.length} cenas, ${times.dur.toFixed(1)} s${times.real ? " (take)" : " (estimado)"}, ${erros.length} erro(s), ${avisos.length} aviso(s). Tabela: ${p.storyboardMd}`);
  if (opt.png) console.log(`folha de contato: ${await contactSheet(p, film, times, cfg)}`);
  if (opt.aprovar) {
    if (erros.some((e) => !e.startsWith("film.json mudou depois da aprovação"))) die("não aprovei: corrija os erros primeiro.");
    film.aprovado = true;
    film.aprovado_hash = contentHash(film);
    film.aprovado_em = new Date().toISOString().slice(0, 10);
    saveJson(p.film, film);
    console.log("aprovado ✔");
  }
  process.exit(erros.length ? 2 : 0);
}
