#!/usr/bin/env node
/**
 * curtos/tools/novo-canal.mjs — cria a pasta de um canal.
 *   node curtos/tools/novo-canal.mjs <pasta> --nome "Explica Aí" [--handle @explicaaiibr] [--id explica-ai]
 *
 * Estrutura criada:
 *   <pasta>/canal.json   identidade e regras do canal (cores, voz, fecho, limites, saída)
 *   <pasta>/filmes/      um subdiretório por vídeo (novo.mjs --canal <pasta> <nome>)
 *   <pasta>/videos/      MP4 finais (build.mjs grava aqui quando o filme está aprovado)
 */
import fs from "node:fs";
import path from "node:path";
import { parseArgs, die, saveJson, CURTOS_ROOT, slug } from "./lib.mjs";

const { pos, opt } = parseArgs(process.argv.slice(2));
if (!pos[0]) die('uso: node curtos/tools/novo-canal.mjs <pasta> --nome "Nome do canal" [--handle @canal] [--id id]');
const dir = path.resolve(pos[0]);
const file = path.join(dir, "canal.json");
if (fs.existsSync(file)) die(`${file} já existe.`);
const modelo = JSON.parse(fs.readFileSync(path.join(CURTOS_ROOT, "canais/_modelo/canal.json"), "utf-8"));
const nome = typeof opt.nome === "string" ? opt.nome : path.basename(dir);
const canal = {
  ...modelo,
  id: slug(typeof opt.id === "string" ? opt.id : nome),
  nome,
  handle: typeof opt.handle === "string" ? opt.handle : "",
};
fs.mkdirSync(path.join(dir, "filmes"), { recursive: true });
fs.mkdirSync(path.join(dir, "videos"), { recursive: true });
saveJson(file, canal);
console.log(`criei ${file}. Ajuste nicho, cores, voz e fecho. Primeiro vídeo: node curtos/tools/novo.mjs --canal ${pos[0]} <nome-do-filme>`);
