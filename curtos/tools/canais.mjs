#!/usr/bin/env node
/**
 * curtos/tools/canais.mjs — painel dos canais: lista cada canal e a situação de cada filme.
 *   node curtos/tools/canais.mjs <pasta-com-os-canais> [--json]
 *
 * Situação: rascunho → aprovado → com voz → pronto (MP4 final na saída do canal).
 */
import fs from "node:fs";
import path from "node:path";
import { parseArgs, die, loadCanal, contentHash } from "./lib.mjs";

const { pos, opt } = parseArgs(process.argv.slice(2));
const root = path.resolve(pos[0] || ".");
if (!fs.existsSync(root)) die(`pasta não existe: ${root}`);

const canalDirs = [];
if (fs.existsSync(path.join(root, "canal.json"))) canalDirs.push(root);
for (const e of fs.readdirSync(root, { withFileTypes: true })) {
  if (e.isDirectory() && !e.name.startsWith("_") && fs.existsSync(path.join(root, e.name, "canal.json"))) canalDirs.push(path.join(root, e.name));
}
if (!canalDirs.length) die(`nenhum canal.json em ${root} nem nas subpastas. Crie com: node curtos/tools/novo-canal.mjs <pasta> --nome "..."`);

function filmStatus(dir, cfg, canalDir) {
  const film = JSON.parse(fs.readFileSync(path.join(dir, "film.json"), "utf-8"));
  const timing = fs.existsSync(path.join(dir, "timing.json"));
  const outDir = cfg.saida ? path.resolve(canalDir, cfg.saida) : path.join(dir, "out");
  const mp4 = path.join(outDir, `${film.id}.mp4`);
  let status = "rascunho";
  if (film.aprovado === true) status = film.aprovado_hash === contentHash(film) ? "aprovado" : "mudou após aprovar";
  if (status === "aprovado" && timing) status = "com voz";
  if (status === "com voz" && fs.existsSync(mp4)) status = "pronto";
  return { id: film.id, titulo: film.titulo || "", status, cenas: (film.shots || []).length, mp4: fs.existsSync(mp4) ? mp4 : null };
}

const report = canalDirs.map((cd) => {
  const { cfg } = loadCanal({ dir: cd, file: path.join(cd, "canal.json") });
  const filmesDir = path.join(cd, "filmes");
  const filmes = fs.existsSync(filmesDir)
    ? fs.readdirSync(filmesDir, { withFileTypes: true })
        .filter((e) => e.isDirectory() && fs.existsSync(path.join(filmesDir, e.name, "film.json")))
        .map((e) => filmStatus(path.join(filmesDir, e.name), cfg, cd))
    : [];
  return { canal: cfg.id, nome: cfg.nome, handle: cfg.handle, pasta: cd, filmes };
});

if (opt.json) {
  console.log(JSON.stringify(report, null, 2));
} else {
  for (const c of report) {
    console.log(`\n${c.nome || c.canal} ${c.handle || ""}  (${c.pasta})`);
    if (!c.filmes.length) console.log("  (nenhum filme ainda)");
    for (const f of c.filmes) console.log(`  ${f.status.padEnd(18)} ${f.id}${f.titulo ? ` — ${f.titulo}` : ""}`);
  }
}
