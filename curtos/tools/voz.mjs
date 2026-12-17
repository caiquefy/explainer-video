#!/usr/bin/env node
/**
 * curtos/tools/voz.mjs — adaptador VoiceStudio.
 *
 *   node curtos/tools/voz.mjs <filme> --script
 *       Escreve roteiro.txt (texto inteiro do take, uma cena por linha) e imprime.
 *
 *   node curtos/tools/voz.mjs <filme> --take <take.mp3> --words <words.json> [--forcar]
 *       Copia o take para a pasta do filme, alinha as palavras transcritas (verbose_json do
 *       VoiceStudio/Whisper, timestamp_granularities=word) ao roteiro e grava:
 *         timing.json   tempos reais de cada cena + cada palavra do roteiro
 *         legendas.srt  legendas com o texto do roteiro no ritmo da voz
 *       O campo "text" do words.json é ignorado (pode ter alucinação no fim); usa só "words".
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { execFileSync } from "node:child_process";
import { parseArgs, die, loadFilm, saveJson, normTokens, readWords, align, wordsToSrt, plain, numerosEmAlgarismos } from "./lib.mjs";

const LEAD = 0.12; // a cena entra um pouco antes da primeira palavra dela
const TAIL = 0.8; // respiro depois da última palavra

function probeDuration(file) {
  try {
    return Number(execFileSync("ffprobe", ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", file], { encoding: "utf-8" }).trim());
  } catch {
    return null;
  }
}

export function buildTiming(film, heardWords, takeDur) {
  // roteiro -> palavras originais -> tokens normalizados
  const words = [];
  const stoks = [];
  (film.shots || []).forEach((s, si) => {
    for (const w of plain(s.voz).split(/\s+/).filter(Boolean)) {
      const wi = words.length;
      words.push({ w, shot: si, ini: null, fim: null });
      for (const tok of normTokens(w)) stoks.push({ tok, wi });
    }
  });
  const htoks = [];
  heardWords.forEach((h) => {
    const toks = normTokens(h.text);
    toks.forEach((tok, k) => {
      const span = (h.end - h.start) / toks.length;
      htoks.push({ tok, start: h.start + span * k, end: h.start + span * (k + 1) });
    });
  });
  const map = align(stoks, htoks);
  let matched = 0;
  stoks.forEach((st, i) => {
    const j = map[i];
    if (j < 0) return;
    matched++;
    const w = words[st.wi];
    w.ini = w.ini == null ? htoks[j].start : Math.min(w.ini, htoks[j].start);
    w.fim = w.fim == null ? htoks[j].end : Math.max(w.fim, htoks[j].end);
  });
  const rate = stoks.length ? matched / stoks.length : 0;

  // interpola palavras não casadas entre vizinhas casadas
  const known = words.map((w, i) => (w.ini != null ? i : -1)).filter((i) => i >= 0);
  if (!known.length) return { rate, words, shots: null };
  for (let i = 0; i < words.length; i++) {
    if (words[i].ini != null) continue;
    const prev = [...known].reverse().find((k) => k < i);
    const next = known.find((k) => k > i);
    const a = prev != null ? words[prev].fim : 0;
    const b = next != null ? words[next].ini : (takeDur || a + 0.3 * (i - (prev ?? 0)));
    const lo = prev != null ? prev : -1;
    const hi = next != null ? next : words.length;
    const frac = (i - lo) / (hi - lo);
    const t = a + (b - a) * frac;
    words[i].ini = t;
    words[i].fim = t + Math.min(0.35, Math.max(0.12, (b - a) / (hi - lo)));
  }

  const nShots = film.shots.length;
  const firstOf = Array.from({ length: nShots }, (_, si) => words.find((w) => w.shot === si));
  const lastWord = words[words.length - 1];
  let dur = lastWord.fim + TAIL;
  if (takeDur) dur = Math.min(Math.max(dur, 0), takeDur + TAIL);
  const shots = [];
  for (let si = 0; si < nShots; si++) {
    let ini = si === 0 ? 0 : Math.max(0, (firstOf[si]?.ini ?? 0) - LEAD);
    if (si > 0) ini = Math.max(ini, shots[si - 1].ini + 0.4);
    shots.push({ ini: round(ini), fim: null });
  }
  for (let si = 0; si < nShots; si++) shots[si].fim = si + 1 < nShots ? shots[si + 1].ini : round(dur);
  return { rate, words, shots, dur: round(dur) };
}

const round = (x) => Math.round(x * 1000) / 1000;

const isMain = process.argv[1] && path.resolve(process.argv[1]) === path.resolve(fileURLToPath(import.meta.url));
if (isMain) {
  const { pos, opt } = parseArgs(process.argv.slice(2));
  if (!pos[0] || opt.help) {
    console.log("Uso: node curtos/tools/voz.mjs <filme> --script | --take <take.mp3> --words <words.json> [--forcar]");
    process.exit(pos[0] ? 0 : 1);
  }
  const { p, film, cfg } = loadFilm(pos[0], { canal: opt.canal });

  if (opt.script) {
    const txt = film.shots.map((s) => plain(s.voz)).join("\n");
    fs.writeFileSync(p.roteiro, txt + "\n");
    console.log(txt);
    console.error(`\n(${p.roteiro}) — gere UM take com esse texto inteiro no VoiceStudio.`);
    process.exit(0);
  }

  if (!opt.take || !opt.words) die("passe --take <take.mp3> e --words <words.json> (ou --script).");
  const takeSrc = path.resolve(opt.take);
  if (!fs.existsSync(takeSrc)) die(`take não encontrado: ${takeSrc}`);
  const takeDur = probeDuration(takeSrc);
  if (!takeDur || takeDur < 1) die(`o take ${takeSrc} não tem áudio legível.`);
  const heard = readWords(path.resolve(opt.words));
  const r = buildTiming(film, heard, takeDur);
  if (!r.shots) die("nenhuma palavra do roteiro foi reconhecida no take.");
  const pct = Math.round(r.rate * 100);
  if (r.rate < 0.6 && !opt.forcar) {
    die(`só ${pct}% do roteiro bate com o take. O take é deste roteiro? (use --forcar para gravar assim mesmo)`);
  }

  const ext = path.extname(takeSrc) || ".mp3";
  const takeName = `take${ext}`;
  const takeDst = path.join(p.dir, takeName);
  if (path.resolve(takeDst) !== takeSrc) fs.copyFileSync(takeSrc, takeDst);

  const timing = {
    take: takeName,
    take_duracao: round(takeDur),
    duracao: r.dur,
    casamento: round(r.rate),
    shots: r.shots,
    // números por extenso viram algarismos na tela ("oito milhões e setecentos mil" -> "8,7 milhões de")
    palavras: numerosEmAlgarismos(r.words).map((w) => ({ w: w.w, ini: round(w.ini), fim: round(w.fim), shot: w.shot, ...(w.numero ? { numero: true } : {}) })),
  };
  saveJson(p.timing, timing);
  fs.writeFileSync(p.srt, wordsToSrt(timing.palavras));
  console.log(`${pct}% do roteiro casou com o take · ${r.dur.toFixed(2)} s · ${film.shots.length} cenas`);
  r.shots.forEach((s, i) => console.log(`  cena ${i + 1}: ${s.ini.toFixed(2)}–${s.fim.toFixed(2)} s  ${plain(film.shots[i].legenda)}`));
  console.log(`gravei ${p.timing} e ${p.srt}. Agora: node curtos/tools/storyboard.mjs ${pos[0]}`);
}
