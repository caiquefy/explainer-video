#!/usr/bin/env node
/**
 * curtos/tools/novo.mjs — cria a pasta de um filme novo a partir do exemplo.
 *   node curtos/tools/novo.mjs <pasta> [--id meu-filme]
 */
import fs from "node:fs";
import path from "node:path";
import { parseArgs, die, saveJson, CURTOS_ROOT } from "./lib.mjs";

const { pos, opt } = parseArgs(process.argv.slice(2));
if (!pos[0]) die("uso: node curtos/tools/novo.mjs <pasta> [--id meu-filme]");
const dir = path.resolve(pos[0]);
const filmFile = path.join(dir, "film.json");
if (fs.existsSync(filmFile)) die(`${filmFile} já existe.`);
const base = JSON.parse(fs.readFileSync(path.join(CURTOS_ROOT, "exemplo/ceu-azul/film.json"), "utf-8"));
const id = String(opt.id || path.basename(dir)).toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
const film = {
  id,
  titulo: "",
  aprovado: false,
  musica: base.musica,
  cores: base.cores,
  fontes: [{ id: "fonte1", curto: "Nome curto", titulo: "Título da página", url: "https://..." }],
  shots: [
    { voz: "Pergunta-gancho em até 12 palavras?", legenda: "Gancho <em>curto</em>?", visual: { tipo: "emoji", emoji: "🤔" }, sfx: "whoosh" },
    { voz: "Explicação com um dado concreto.", legenda: "Frase-<em>chave</em>", visual: { tipo: "numero", valor: 42, unidade: "unidade", rotulo: "o que é" }, fonte: "fonte1", sfx: "pop" },
    { voz: "Fecho com chamada para seguir.", legenda: "Segue pra <em>mais</em>!", visual: { tipo: "titulo", texto: "Seu <em>canal</em>", emoji: "👉" } },
  ],
};
fs.mkdirSync(dir, { recursive: true });
saveJson(filmFile, film);
console.log(`criei ${filmFile}. Edite as cenas e rode: node curtos/tools/storyboard.mjs ${pos[0]}`);
