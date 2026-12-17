#!/usr/bin/env node
/**
 * curtos/tools/novo.mjs — cria a pasta de um filme.
 *   node curtos/tools/novo.mjs --canal <pasta-do-canal> <nome>   -> <canal>/filmes/<nome>/film.json (com o fecho do canal)
 *   node curtos/tools/novo.mjs <pasta> [--id meu-filme]           -> filme avulso, sem canal
 */
import fs from "node:fs";
import path from "node:path";
import { parseArgs, die, saveJson, slug, findCanal, loadCanal } from "./lib.mjs";

const { pos, opt } = parseArgs(process.argv.slice(2));
if (!pos[0]) die("uso: node curtos/tools/novo.mjs [--canal <pasta-do-canal>] <nome-ou-pasta> [--id meu-filme]");

let dir;
let c = { canal: null, cfg: null };
if (typeof opt.canal === "string") {
  c = loadCanal(findCanal(".", opt.canal));
  dir = path.isAbsolute(pos[0]) || pos[0].includes(path.sep) || pos[0].includes("/") ? path.resolve(pos[0]) : path.join(c.dir, "filmes", slug(pos[0]));
} else {
  dir = path.resolve(pos[0]);
  c = loadCanal(findCanal(path.dirname(dir)));
}
const filmFile = path.join(dir, "film.json");
if (fs.existsSync(filmFile)) die(`${filmFile} já existe.`);

const fecho = c.cfg?.fecho || {
  voz: "Segue pra mais.",
  legenda: "Segue pra <em>mais</em>!",
  visual: { tipo: "titulo", texto: "Segue <em>aí</em>", emoji: "👉" },
  sfx: "pop",
};
const film = {
  id: slug(typeof opt.id === "string" ? opt.id : path.basename(dir)),
  titulo: "",
  aprovado: false,
  fontes: [{ id: "fonte1", curto: "Nome curto", titulo: "Título da página", url: "https://..." }],
  shots: [
    { voz: "Qual é a pergunta que prende a atenção?", legenda: "Gancho <em>curto</em>?", visual: { tipo: "emoji", emoji: "🤔" }, sfx: "whoosh" },
    { voz: "Explicação com um dado concreto.", legenda: "Frase-<em>chave</em>", visual: { tipo: "numero", valor: 42, unidade: "unidade", rotulo: "o que é" }, fonte: "fonte1", sfx: "pop" },
    fecho,
  ],
};
fs.mkdirSync(dir, { recursive: true });
saveJson(filmFile, film);
console.log(`criei ${filmFile}${c.canal ? ` no canal ${c.cfg.nome || c.cfg.id}` : " (sem canal)"}.`);
const rel = path.relative(process.cwd(), dir);
console.log(`Edite as cenas e rode: node curtos/tools/storyboard.mjs "${rel && !rel.startsWith("..") ? rel : dir}"`);
