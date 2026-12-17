#!/usr/bin/env node
/**
 * curtos/tools/build.mjs — renderiza o vídeo 9:16 final (MP4 com voz, trilha e efeitos).
 *
 *   node curtos/tools/build.mjs <filme> [--out <arquivo.mp4>] [--fps 30]
 *   node curtos/tools/build.mjs <filme> --stills 1,5,10        só quadros PNG para olhar
 *   node curtos/tools/build.mjs <filme> --rascunho [--sem-voz]  prévia com marca RASCUNHO
 *
 * Trava (código ≠ 0) em vez de gerar vídeo mudo ou errado:
 *  - sem timing.json/take (rode voz.mjs) — só passa com --rascunho --sem-voz;
 *  - take mudo ou MP4 final sem faixa de áudio;
 *  - storyboard com erro, ou film.json não aprovado / mudado depois da aprovação.
 */
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { execFileSync, spawnSync } from "node:child_process";
import { parseArgs, die, loadFilm, prepareStage, CURTOS_ROOT, contentHash } from "./lib.mjs";
import { checkFilm } from "./storyboard.mjs";

const REPO = path.resolve(CURTOS_ROOT, "..");

function meanVolumeDb(file) {
  const r = spawnSync("ffmpeg", ["-hide_banner", "-i", file, "-af", "volumedetect", "-f", "null", "-"], { encoding: "utf-8" });
  const m = /mean_volume:\s*(-?[\d.]+|-inf) dB/.exec(r.stderr || "");
  if (!m) return null;
  return m[1] === "-inf" ? -Infinity : Number(m[1]);
}

function hasAudioStream(file) {
  const out = spawnSync("ffprobe", ["-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", file], { encoding: "utf-8" });
  return /audio/.test(out.stdout || "");
}

const { pos, opt } = parseArgs(process.argv.slice(2));
if (!pos[0] || opt.help) {
  console.log("Uso: node curtos/tools/build.mjs <filme> [--out x.mp4] [--fps 30] [--stills 1,5,10] [--rascunho [--sem-voz]] [--canal <pasta>]");
  process.exit(pos[0] ? 0 : 1);
}

const { p, film, timing, cfg, canal, canalDir } = loadFilm(pos[0], { canal: opt.canal });
console.log(`canal: ${canal ? `${cfg.nome || cfg.id} (${cfg.handle || "sem @"})` : "nenhum (padrões)"}`);
const rascunho = !!opt.rascunho;
const semVoz = !!opt["sem-voz"];
const stillsOnly = typeof opt.stills === "string";

if (semVoz && !rascunho) die("--sem-voz só vale junto com --rascunho. Vídeo final sem narração não sai.");
if (!stillsOnly && !semVoz) {
  if (!timing) die(`sem narração (falta ${p.timing}). Rode: node curtos/tools/voz.mjs ${pos[0]} --take <take.mp3> --words <words.json>`);
  if (!timing.take || !fs.existsSync(path.join(p.dir, timing.take))) die(`take ${timing.take} não está na pasta do filme. Rode voz.mjs de novo.`);
}

const { erros, avisos, times } = checkFilm(film, semVoz ? null : timing, cfg);
for (const a of avisos) console.log(`aviso: ${a}`);
if (erros.length) {
  for (const e of erros) console.log(`ERRO: ${e}`);
  if (!rascunho && !stillsOnly) die("storyboard com erro; corrija antes do render final.", 2);
}
if (!rascunho && !stillsOnly) {
  if (film.aprovado !== true) die(`film.json não está aprovado. Revise storyboard.md e rode: node curtos/tools/storyboard.mjs ${pos[0]} --aprovar`);
  if (film.aprovado_hash !== contentHash(film)) die("film.json mudou depois da aprovação. Aprove de novo.");
}

const { launchHeadlessBrowser } = await import(pathToFileURL(path.join(REPO, "core/render/browser.mjs")).href);
const { startStaticServer, resolvePythonBin } = await import(pathToFileURL(path.join(REPO, "core/render/server.mjs")).href);
const { renderExplainer } = await import(pathToFileURL(path.join(REPO, "core/render/render-video.mjs")).href);

const stage = prepareStage(p.dir, { semTiming: semVoz, cfg, film, rascunho });
fs.mkdirSync(p.out, { recursive: true });

try {
  if (stillsOnly) {
    const browser = await launchHeadlessBrowser();
    const srv = await startStaticServer({ rootDir: stage.dir });
    try {
      const ctx = await browser.newContext({ viewport: { width: 1080, height: 1920 } });
      const page = await ctx.newPage();
      await page.goto(`${srv.baseUrl}/index.html?aspect=9:16&capture=1`, { waitUntil: "networkidle" });
      await page.waitForFunction(() => window.READY === true);
      for (const s of String(opt.stills).split(",").map(Number).filter(Number.isFinite)) {
        await page.evaluate((x) => window.seekTo(x), s);
        const f = path.join(p.out, `still-${s.toFixed(1)}s.png`);
        fs.writeFileSync(f, await page.screenshot({ type: "png" }));
        console.log(f);
      }
      await ctx.close();
    } finally {
      await srv.close();
      await browser.close();
    }
    stage.cleanup();
    process.exit(0);
  }

  // ---- áudio: take + trilha (abaixada sob a voz) + efeitos nos cortes ----
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "curtos-audio-"));
  const mix = path.join(tmp, "mix.wav");
  const events = (film.shots || [])
    .map((s, i) => (s.sfx ? { t: Math.max(0, times.shots[i].ini - 0.04), sfx: s.sfx, gain: s.sfx_ganho ?? 0.5 } : null))
    .filter(Boolean);
  fs.writeFileSync(path.join(tmp, "events.json"), JSON.stringify(events));
  const mixArgs = [
    path.join(REPO, "core/audio/mix_master.py"),
    "--duration", String(times.dur),
    "--bgm", film.musica || cfg.musica,
    "--bgm-gain", String(film.musica_ganho ?? (semVoz ? 0.28 : cfg.musica_ganho)),
    "--events-json", path.join(tmp, "events.json"),
    "--voice-offset", "0",
    "--out", mix,
  ];
  if (!semVoz) {
    const take = path.join(p.dir, timing.take);
    const vol = meanVolumeDb(take);
    if (vol == null || vol < -45) die(`o take parece mudo (volume médio ${vol} dB). Não vou gerar vídeo sem voz.`);
    mixArgs.push("--voice", take);
  }
  execFileSync(resolvePythonBin(), mixArgs, { stdio: ["ignore", "ignore", "inherit"] });

  // final de um canal com "saida" vai para <canal>/<saida>/<id>.mp4; o resto fica em <filme>/out/
  const destDir = !rascunho && canalDir && cfg.saida ? path.resolve(canalDir, cfg.saida) : p.out;
  // renderiza primeiro em <filme>/out; só vai para a saída do canal se passar na nota mínima
  const outMp4 = path.resolve(opt.out || path.join(p.out, `${film.id}${rascunho ? "-rascunho" : ""}.mp4`));
  const t0 = Date.now();
  console.log(`renderizando ${times.dur.toFixed(1)} s em 9:16…`);
  await renderExplainer({
    target: stage.html,
    aspect: "9:16",
    fps: Number(opt.fps || 30),
    duration: times.dur,
    outMp4,
    audioPath: mix,
  });
  fs.rmSync(tmp, { recursive: true, force: true });

  if (!hasAudioStream(outMp4)) die(`o MP4 saiu sem faixa de áudio: ${outMp4}`);
  const vol = meanVolumeDb(outMp4);
  if (vol == null || vol < -40) die(`o MP4 saiu praticamente mudo (${vol} dB): ${outMp4}`);
  if (!semVoz && fs.existsSync(p.srt)) fs.copyFileSync(p.srt, outMp4.replace(/\.mp4$/i, ".srt"));

  // ---- nota de 0 a 10 (técnica medida no MP4 + conteúdo de film.json > analise, se houver) ----
  const notaJson = path.join(p.dir, "nota.json");
  const notaArgs = [path.join(CURTOS_ROOT, "tools/nota.py"), outMp4, "--json", notaJson];
  if (film.analise && typeof film.analise === "object") {
    const cj = path.join(os.tmpdir(), `curtos-analise-${process.pid}.json`);
    fs.writeFileSync(cj, JSON.stringify(film.analise));
    notaArgs.push("--conteudo", cj);
  }
  const nr = spawnSync(resolvePythonBin({ imaging: true }), notaArgs, { encoding: "utf-8" });
  process.stdout.write(nr.stdout || "");
  let nota = null;
  try { nota = JSON.parse(fs.readFileSync(notaJson, "utf-8")); } catch { console.error(`aviso: nota não calculada. ${String(nr.stderr || "").slice(-300)}`); }
  const minima = Number(opt["nota-minima"] ?? cfg.nota_minima ?? 0);
  const reprovado = !rascunho && nota && minima > 0 && nota.nota < minima;

  let final = outMp4;
  if (!rascunho && !opt.out && destDir !== p.out && !reprovado) {
    fs.mkdirSync(destDir, { recursive: true });
    final = path.join(destDir, path.basename(outMp4));
    fs.copyFileSync(outMp4, final);
    if (fs.existsSync(outMp4.replace(/\.mp4$/i, ".srt"))) fs.copyFileSync(outMp4.replace(/\.mp4$/i, ".srt"), final.replace(/\.mp4$/i, ".srt"));
  }
  console.log(JSON.stringify({ ok: !reprovado, canal: cfg.id, out: final, nota: nota?.nota ?? null, veredito: nota?.veredito ?? null, nota_minima: minima || null, duracao: times.dur, volume_db: vol, rascunho, segundos: Math.round((Date.now() - t0) / 1000) }));
  if (reprovado) {
    console.error(`REPROVADO: nota ${nota.nota} abaixo da mínima ${minima} do canal. O MP4 ficou em ${outMp4} e não foi para ${destDir}.`);
    for (const d of nota.dicas || []) console.error(`  - ${d}`);
    process.exitCode = 4;
  }
} finally {
  stage.cleanup();
}
