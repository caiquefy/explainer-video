#!/usr/bin/env node
/** Testes rápidos (sem navegador) do fluxo curtos/. */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { CURTOS_ROOT, normTokens, numeroPorExtenso, align, wordsToSrt, contentHash, loadCanal, stageFilm, findCanal } from "./lib.mjs";
import { checkFilm } from "./storyboard.mjs";
import { buildTiming } from "./voz.mjs";

const film = JSON.parse(fs.readFileSync(path.join(CURTOS_ROOT, "exemplo/ceu-azul/film.json"), "utf-8"));

// números por extenso (Whisper escreve "750", o roteiro diz "setecentos e cinquenta")
assert.equal(numeroPorExtenso(750), "setecentos e cinquenta");
assert.equal(numeroPorExtenso(100), "cem");
assert.equal(numeroPorExtenso(1500), "mil e quinhentos");
assert.equal(numeroPorExtenso(2024), "dois mil e vinte e quatro");
assert.deepEqual(normTokens("Pôr-do-sol,"), ["por", "do", "sol"]);
assert.deepEqual(normTokens("40%"), ["quarenta", "por", "cento"]);

// storyboard do exemplo passa; tirar uma fonte de cena com número vira erro
{
  const { erros } = checkFilm(film, null);
  assert.deepEqual(erros, []);
  const semFonte = structuredClone(film);
  delete semFonte.shots[3].fonte;
  assert.ok(checkFilm(semFonte, null).erros.some((e) => /cena 4: tem número/.test(e)));
  const rapido = structuredClone(film);
  rapido.shots[4].legenda = "Uma legenda comprida demais pra essa cena";
  assert.ok(checkFilm(rapido, null).erros.length > 0);
  const aprovado = { ...structuredClone(film), aprovado: true, aprovado_hash: contentHash(film) };
  assert.deepEqual(checkFilm(aprovado, null).erros, []);
  aprovado.shots[0].legenda = "Mudou";
  assert.ok(checkFilm(aprovado, null).erros.some((e) => /mudou depois da aprovação/.test(e)));
}

// alinhamento take x roteiro: dígitos, palavra errada do Whisper e alucinação no fim
{
  let t = 0.2;
  const heard = [];
  for (const s of film.shots) {
    for (const w of s.voz.split(/\s+/)) {
      heard.push({ text: w, start: t, end: t + 0.2 });
      t += 0.25;
    }
    t += 0.3;
  }
  // "setecentos e cinquenta" -> "750"
  const i = heard.findIndex((h) => h.text === "setecentos");
  heard.splice(i, 3, { text: "750", start: heard[i].start, end: heard[i + 2].end });
  heard[2].text = "Soul"; // erro de transcrição
  heard.push({ text: "Obrigado.", start: t + 1, end: t + 1.4 });
  const r = buildTiming(film, heard, t + 2);
  assert.ok(r.rate > 0.95, `casamento ${r.rate}`);
  assert.equal(r.shots.length, film.shots.length);
  for (let k = 1; k < r.shots.length; k++) assert.ok(r.shots[k].ini > r.shots[k - 1].ini);
  assert.ok(r.dur < t + 1, "alucinação no fim não pode esticar o vídeo");
  const srt = wordsToSrt(r.words.map((w) => ({ w: w.w, ini: w.ini, fim: w.fim, shot: w.shot })));
  assert.match(srt, /setecentos e cinquenta/);
}

// canais: regras do canal mudam as checagens; formato estranho cai no padrão
{
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "curtos-canal-"));
  const modelo = JSON.parse(fs.readFileSync(path.join(CURTOS_ROOT, "canais/_modelo/canal.json"), "utf-8"));
  fs.writeFileSync(path.join(tmp, "canal.json"), JSON.stringify({ ...modelo, legenda: { cps_erro: 5 }, duracao: 30, cores: { accent: "#22C55E" } }));
  fs.mkdirSync(path.join(tmp, "filmes", "x"), { recursive: true });
  const hit = findCanal(path.join(tmp, "filmes", "x"));
  assert.equal(hit.dir, tmp, "acha o canal.json subindo a partir do filme");
  const { cfg } = loadCanal(hit);
  assert.equal(cfg.legenda.cps_erro, 5);
  assert.equal(cfg.legenda.max_caracteres, 40, "campos não informados vêm do padrão");
  assert.equal(typeof cfg.duracao, "object", "duracao numérica é ignorada");
  assert.ok(checkFilm(film, null, cfg).erros.some((e) => /rápida demais/.test(e)));
  const st = stageFilm({ ...film, cores: undefined }, cfg);
  assert.equal(st.cores.accent, "#22C55E");
  assert.equal(st.assinatura, modelo.handle);
  fs.rmSync(tmp, { recursive: true, force: true });
}

// align simples
assert.deepEqual(align([{ tok: "a" }, { tok: "b" }], [{ tok: "x" }, { tok: "a" }, { tok: "b" }]), [1, 2]);

console.log("curtos: todos os testes passaram");
