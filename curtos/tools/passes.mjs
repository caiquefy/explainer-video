#!/usr/bin/env node
/**
 * Exporta as cenas 3D de um filme (film.json > "mundo3d") como vídeos-guia para uma IA de vídeo
 * (ex.: Wan VACE no ComfyUI), uma cena por arquivo, sem legenda nem elementos 2D:
 *
 *   node curtos/tools/passes.mjs <filme> [--cenas 0,4] [--fps 16] [--largura 480] [--altura 832] [--max-quadros 81]
 *
 * Saída em <filme>/ia/:
 *   cena-00-limpo.mp4          a cena 3D como está (serve de referência de cor/estilo)
 *   cena-00-profundidade.mp4   mapa de profundidade (perto = claro) para guiar a IA
 *   cenas.json                 tempos de cada cena, nº de quadros (4n+1, como o Wan pede) e a fala
 *
 * Usa timing.json se existir (cortes no ritmo da voz); senão, tempos estimados pela leitura.
 */
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { spawnSync } from "node:child_process";
import { parseArgs, die, loadFilm, prepareStage, CURTOS_ROOT } from "./lib.mjs";

const REPO = path.resolve(CURTOS_ROOT, "..");
const { pos, opt } = parseArgs(process.argv.slice(2));
if (!pos[0]) {
  console.log("Uso: node curtos/tools/passes.mjs <filme> [--cenas 0,4] [--fps 16] [--largura 480] [--altura 832] [--max-quadros 81]");
  process.exit(1);
}
const { p, film, timing, cfg } = loadFilm(pos[0], { canal: opt.canal });
if (!film.mundo3d) die("este filme não tem mundo3d; os passes só servem para cenas 3D.");
const FPS = Number(opt.fps || 16);
const LW = Number(opt.largura || 480), LH = Number(opt.altura || 832);
const MAXQ = Number(opt["max-quadros"] || 81);
const escolha = opt.cenas ? String(opt.cenas).split(",").map(Number) : null;

const { launchHeadlessBrowser } = await import(pathToFileURL(path.join(REPO, "core/render/browser.mjs")).href);
const { startStaticServer } = await import(pathToFileURL(path.join(REPO, "core/render/server.mjs")).href);

const stage = prepareStage(p.dir, { semTiming: !timing, cfg, film, rascunho: true });
const outDir = path.join(p.dir, "ia");
fs.mkdirSync(outDir, { recursive: true });
const browser = await launchHeadlessBrowser();
const srv = await startStaticServer({ rootDir: stage.dir });
const cenas = [];
try {
  for (const passe of ["limpo", "profundidade"]) {
    const ctx = await browser.newContext({ viewport: { width: 1080, height: 1920 } });
    const page = await ctx.newPage();
    await page.goto(`${srv.baseUrl}/index.html?aspect=9:16&capture=1&passe=${passe}`, { waitUntil: "networkidle" });
    await page.waitForFunction(() => window.READY === true);
    const shots = await page.evaluate(() => window.SHOTS.map((s) => ({ ini: s.ini, fim: s.fim })));
    for (let i = 0; i < shots.length; i++) {
      if (escolha && !escolha.includes(i)) continue;
      if ((film.shots[i]?.visual?.tipo || "3d") !== "3d") continue;
      const { ini, fim } = shots[i];
      // o Wan pede 4n+1 quadros; arredonda para cima e corta no máximo do modelo
      let n = Math.ceil(((fim - ini) * FPS - 1) / 4) * 4 + 1;
      n = Math.max(5, Math.min(MAXQ, n));
      const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "curtos-passe-"));
      for (let q = 0; q < n; q++) {
        const t = Math.min(ini + q / FPS, fim - 0.001);
        await page.evaluate((x) => window.seekTo(x), t);
        fs.writeFileSync(path.join(tmp, `q${String(q).padStart(4, "0")}.jpg`), await page.screenshot({ type: "jpeg", quality: 92 }));
      }
      const nome = `cena-${String(i).padStart(2, "0")}-${passe}.mp4`;
      const r = spawnSync("ffmpeg", ["-loglevel", "error", "-y", "-framerate", String(FPS), "-i", path.join(tmp, "q%04d.jpg"),
        "-vf", `scale=${LW}:${LH}:flags=lanczos`, "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", path.join(outDir, nome)], { stdio: "inherit" });
      fs.rmSync(tmp, { recursive: true, force: true });
      if (r.status !== 0) die(`ffmpeg falhou em ${nome}`);
      console.log(`${nome}  ${n} quadros (${(n / FPS).toFixed(2)} s; cena tem ${(fim - ini).toFixed(2)} s)`);
      if (passe === "limpo") cenas.push({ cena: i, ini, fim, quadros: n, fps: FPS, largura: LW, altura: LH, voz: film.shots[i]?.voz || "", ia: film.shots[i]?.ia || null });
    }
    await ctx.close();
  }
} finally {
  await srv.close();
  await browser.close();
  stage.cleanup();
}
fs.writeFileSync(path.join(outDir, "cenas.json"), JSON.stringify({ filme: film.id, estilo: film.ia_estilo || null, negativo: film.ia_negativo || null, cenas }, null, 2));
console.log(path.join(outDir, "cenas.json"));
