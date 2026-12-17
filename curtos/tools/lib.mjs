/**
 * curtos/tools/lib.mjs — utilidades do fluxo de vídeos curtos PT-BR.
 */
import fs from "node:fs";
import { spawnSync } from "node:child_process";
import os from "node:os";
import path from "node:path";
import crypto from "node:crypto";
import { fileURLToPath } from "node:url";
import { hwaccelArgs } from "../../core/render/gpu.mjs";

export const CURTOS_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
export const TEMPLATE_HTML = path.join(CURTOS_ROOT, "template", "index.html");

export const WPS = 4.0; // ~240 palavras/min (Narrador do VoiceStudio)
export const CPS_AVISO = 17;
export const CPS_ERRO = 21;
export const VISUAIS = new Set(["titulo", "numero", "comparacao", "lista", "emoji", "seta", "escala", "3d"]);

export function parseArgs(argv) {
  const pos = [];
  const opt = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a.startsWith("--")) {
      const k = a.slice(2);
      const nxt = argv[i + 1];
      if (nxt !== undefined && !nxt.startsWith("--")) {
        opt[k] = nxt;
        i++;
      } else opt[k] = true;
    } else pos.push(a);
  }
  return { pos, opt };
}

export function die(msg, code = 1) {
  console.error(`ERRO: ${msg}`);
  process.exit(code);
}

export function filmPaths(dir) {
  const abs = path.resolve(dir);
  return {
    dir: abs,
    film: path.join(abs, "film.json"),
    timing: path.join(abs, "timing.json"),
    srt: path.join(abs, "legendas.srt"),
    roteiro: path.join(abs, "roteiro.txt"),
    storyboardMd: path.join(abs, "storyboard.md"),
    out: path.join(abs, "out"),
  };
}

/* ------------- canais ------------- */
export const CANAL_PADRAO = {
  id: "sem-canal",
  nome: "",
  handle: "",
  idioma: "pt-BR",
  musica: "editorial_pulse",
  musica_ganho: 0.16,
  cores: { fundo: "#0B1020", fundo2: "#1B2450", texto: "#F8FAFC", accent: "#FACC15", accent2: "#38BDF8" },
  duracao: { ideal_min: 25, ideal_max: 40, limite: 60 },
  legenda: { cps_aviso: 17, cps_erro: 21, max_caracteres: 40, aviso_caracteres: 30 },
  gancho: { pergunta: true, max_palavras: 14 },
  voz: { motor: "voicestudio", palavras_por_minuto: 240 },
  fecho: null,
  assinatura: true,
  saida: null,
  legenda_modo: "frase", // "palavras" = legenda palavra a palavra no ritmo da voz (precisa do take)
  energia: "normal", // "alta" = soco de zoom e flash em cada corte
  nota_minima: 0, // 0 = só calcula; ex.: 7 = vídeo abaixo de 7 não vai para a pasta de saída
  take_max_s: 3, // nenhuma tomada fica mais que isso na tela
};

// Campos com tipo diferente do padrão (ex.: um canal.json de outro sistema com "duracao": 30)
// são ignorados com aviso, para não quebrar as checagens.
function deepMerge(a, b, where = "canal") {
  if (b == null) return a;
  const isObj = (x) => typeof x === "object" && x !== null && !Array.isArray(x);
  if (a !== null && a !== undefined && isObj(a) !== isObj(b)) {
    console.error(`aviso: ${where} tem formato diferente do esperado; usando o padrão.`);
    return a;
  }
  if (!isObj(a) || !isObj(b)) return b;
  const out = { ...a };
  for (const [k, v] of Object.entries(b)) out[k] = k in a ? deepMerge(a[k], v, `${where}.${k}`) : v;
  return out;
}

/**
 * Aceita o canal.json do sistema de canais do Motion Educator (visual.accent, formato.duracao_s,
 * formato.fecho, voz.perfil_id, legenda.cta...) e converte para os campos deste fluxo.
 * Campos já no formato deste fluxo têm prioridade.
 */
export function fromMotionEducator(c) {
  const out = { ...c };
  const vis = c.visual && typeof c.visual === "object" ? c.visual : null;
  if (vis && (vis.accent || vis.accent2) && !c.cores) {
    out.cores = { ...(vis.accent ? { accent: vis.accent } : {}), ...(vis.accent2 ? { accent2: vis.accent2 } : {}) };
  }
  const fmt = c.formato && typeof c.formato === "object" ? c.formato : null;
  if (fmt && Array.isArray(fmt.duracao_s) && !c.duracao) {
    const [a, b] = fmt.duracao_s;
    out.duracao = { ideal_min: a, ideal_max: b, limite: Math.max(60, b + 20) };
  }
  if (fmt && typeof fmt.fecho === "string" && !c.fecho) {
    const txt = fmt.fecho.trim();
    const words = txt.replace(/[!.?]+$/, "").split(/\s+/);
    const leg = words.length > 3 ? `${words.slice(0, 3).join(" ")} <em>${words.slice(3).join(" ")}</em>` : `<em>${txt}</em>`;
    out.fecho = {
      voz: txt,
      legenda: leg.length > 60 ? `Segue pra <em>mais</em>!` : leg,
      visual: { tipo: "titulo", texto: c.nome ? `<em>${c.nome}</em>` : "Segue <em>aí</em>", emoji: "👉" },
      sfx: "pop",
    };
  }
  if (c.legenda && typeof c.legenda === "object" && !("cps_erro" in c.legenda)) {
    out.legenda_post = c.legenda; // cta/hashtags do post: guardados, não são regra de legenda na tela
    delete out.legenda;
  }
  if (c.voz && typeof c.voz === "object") out.voz = { ...c.voz, voice_id: c.voz.voice_id || c.voz.perfil_id };
  return out;
}

/** Procura canal.json: --canal explícito, campo "canal" do film.json, ou subindo pastas a partir do filme. */
export function findCanal(filmDir, explicit = null, film = null) {
  const tryDir = (d) => {
    const f = path.join(d, "canal.json");
    return fs.existsSync(f) ? { dir: d, file: f } : null;
  };
  if (explicit) {
    const abs = path.resolve(explicit);
    const hit = abs.endsWith(".json") ? (fs.existsSync(abs) ? { dir: path.dirname(abs), file: abs } : null) : tryDir(abs);
    if (!hit) die(`canal.json não encontrado em ${abs}`);
    return hit;
  }
  if (film && film.canal) {
    const hit = tryDir(path.resolve(filmDir, film.canal));
    if (hit) return hit;
  }
  let d = path.resolve(filmDir);
  for (let i = 0; i < 4; i++) {
    const hit = tryDir(d);
    if (hit) return hit;
    const up = path.dirname(d);
    if (up === d) break;
    d = up;
  }
  return null;
}

export function loadCanal(hit) {
  if (!hit) return { dir: null, file: null, canal: null, cfg: structuredClone(CANAL_PADRAO) };
  const canal = JSON.parse(fs.readFileSync(hit.file, "utf-8"));
  return { ...hit, canal, cfg: deepMerge(structuredClone(CANAL_PADRAO), fromMotionEducator(canal)) };
}

/** O que o template recebe: film.json + o que vem do canal (cores, música, assinatura, ritmo). */
export function stageFilm(film, cfg) {
  return {
    ...film,
    cores: { ...cfg.cores, ...(film.cores || {}) },
    musica: film.musica || cfg.musica,
    assinatura: cfg.assinatura === false ? "" : typeof cfg.assinatura === "string" ? cfg.assinatura : cfg.handle || "",
    wps: (cfg.voz?.palavras_por_minuto || 240) / 60,
    legenda_modo: film.legenda_modo || cfg.legenda_modo || "frase",
    energia: film.energia || cfg.energia || "normal",
  };
}

export function loadFilm(dir, { canal: explicit = null } = {}) {
  const p = filmPaths(dir);
  if (!fs.existsSync(p.film)) die(`não achei ${p.film}. Crie com: node curtos/tools/novo.mjs ${dir}`);
  const film = JSON.parse(fs.readFileSync(p.film, "utf-8"));
  const timing = fs.existsSync(p.timing) ? JSON.parse(fs.readFileSync(p.timing, "utf-8")) : null;
  const c = loadCanal(findCanal(p.dir, explicit, film));
  return { p, film, timing, canal: c.canal, canalDir: c.dir, cfg: c.cfg };
}

export function saveJson(file, data) {
  fs.writeFileSync(file, JSON.stringify(data, null, 2) + "\n");
}

/** Conteúdo que, se mudar depois da aprovação, exige aprovar de novo. */
export function contentHash(film) {
  const core = { shots: film.shots, fontes: film.fontes, cores: film.cores, musica: film.musica };
  return crypto.createHash("sha1").update(JSON.stringify(core)).digest("hex").slice(0, 12);
}

export function slug(s) {
  return String(s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
}

export function plain(s) {
  return String(s || "").replace(/<[^>]+>/g, "").replace(/\s+/g, " ").trim();
}

export function wordCount(s) {
  return plain(s).split(/\s+/).filter(Boolean).length;
}

/** Tempos das cenas: do timing.json (take real) ou estimados pelo ritmo do Narrador. */
export function shotTimes(film, timing, wps = WPS) {
  const shots = film.shots || [];
  if (timing && Array.isArray(timing.shots) && timing.shots.length === shots.length) {
    return { real: true, dur: timing.duracao, shots: timing.shots.map((s) => ({ ini: s.ini, fim: s.fim })) };
  }
  let t = 0;
  const out = shots.map((s) => {
    const d = Math.max(1.6, wordCount(s.voz) / wps + 0.25);
    const r = { ini: t, fim: t + d };
    t += d;
    return r;
  });
  return { real: false, dur: t + 0.6, shots: out };
}

/* ------------- texto PT-BR: normalização e números por extenso ------------- */
const UNI = ["zero", "um", "dois", "tres", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez", "onze", "doze", "treze", "quatorze", "quinze", "dezesseis", "dezessete", "dezoito", "dezenove"];
const DEZ = ["", "", "vinte", "trinta", "quarenta", "cinquenta", "sessenta", "setenta", "oitenta", "noventa"];
const CEM = ["", "cento", "duzentos", "trezentos", "quatrocentos", "quinhentos", "seiscentos", "setecentos", "oitocentos", "novecentos"];

function ate999(n) {
  if (n === 100) return "cem";
  const parts = [];
  const c = Math.floor(n / 100), r = n % 100;
  if (c) parts.push(CEM[c]);
  if (r) {
    if (r < 20) parts.push(UNI[r]);
    else {
      const d = Math.floor(r / 10), u = r % 10;
      parts.push(u ? `${DEZ[d]} e ${UNI[u]}` : DEZ[d]);
    }
  }
  return parts.join(" e ") || "zero";
}

export function numeroPorExtenso(n) {
  n = Math.floor(Math.abs(n));
  if (n < 1000) return ate999(n);
  if (n < 1_000_000) {
    const m = Math.floor(n / 1000), r = n % 1000;
    const head = m === 1 ? "mil" : `${ate999(m)} mil`;
    if (!r) return head;
    return `${head}${r < 100 || r % 100 === 0 ? " e " : " "}${ate999(r)}`;
  }
  return String(n);
}

export function normTokens(word) {
  let s = String(word || "").toLowerCase();
  s = s.normalize("NFD").replace(/[̀-ͯ]/g, "");
  // 1.500 / 1,5 -> dígitos por extenso
  s = s.replace(/(\d)[.](\d{3})\b/g, "$1$2");
  s = s.replace(/\d+(?:,\d+)?/g, (m) => {
    const [a, b] = m.split(",");
    return ` ${numeroPorExtenso(Number(a))}${b ? ` virgula ${numeroPorExtenso(Number(b))}` : ""} `;
  });
  s = s.replace(/%/g, " por cento ");
  return s.split(/[^a-z0-9]+/).filter(Boolean);
}

/* ------------- leitura do words.json do VoiceStudio (verbose_json) ------------- */
export function readWords(file) {
  const raw = JSON.parse(fs.readFileSync(file, "utf-8"));
  let words = [];
  if (Array.isArray(raw)) words = raw;
  else if (Array.isArray(raw.words) && raw.words.length) words = raw.words;
  else if (Array.isArray(raw.segments)) words = raw.segments.flatMap((s) => s.words || []);
  const out = [];
  for (const w of words) {
    const text = w.word ?? w.text ?? w.w ?? "";
    const start = Number(w.start ?? w.ini);
    const end = Number(w.end ?? w.fim ?? start);
    if (!Number.isFinite(start)) continue;
    out.push({ text: String(text).trim(), start, end: Number.isFinite(end) ? end : start });
  }
  if (!out.length) die(`${file} não tem palavras com tempo (esperado verbose_json com timestamp_granularities=word).`);
  return out;
}

function lev(a, b) {
  if (a === b) return 0;
  const m = a.length, n = b.length;
  if (!m || !n) return Math.max(m, n);
  let prev = Array.from({ length: n + 1 }, (_, j) => j);
  for (let i = 1; i <= m; i++) {
    const cur = [i];
    for (let j = 1; j <= n; j++) {
      cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    }
    prev = cur;
  }
  return prev[n];
}

function tokenCost(a, b) {
  if (a === b) return 0;
  const d = lev(a, b);
  const ratio = d / Math.max(a.length, b.length);
  return ratio <= 0.34 ? 0.4 : 1.2;
}

/**
 * Alinha o roteiro (tokens com índice de palavra) aos tokens transcritos (com tempo).
 * Needleman–Wunsch; devolve para cada token do roteiro o índice do token transcrito (ou -1).
 */
export function align(scriptToks, heardToks) {
  const m = scriptToks.length, n = heardToks.length;
  const GAP = 1;
  const D = Array.from({ length: m + 1 }, () => new Float64Array(n + 1));
  const B = Array.from({ length: m + 1 }, () => new Uint8Array(n + 1));
  for (let i = 1; i <= m; i++) { D[i][0] = i * GAP; B[i][0] = 1; }
  for (let j = 1; j <= n; j++) { D[0][j] = j * GAP * 0.5; B[0][j] = 2; } // ruído antes da fala custa menos
  for (let i = 1; i <= m; i++) {
    for (let j = 1; j <= n; j++) {
      const diag = D[i - 1][j - 1] + tokenCost(scriptToks[i - 1].tok, heardToks[j - 1].tok);
      const up = D[i - 1][j] + GAP;
      const left = D[i][j - 1] + (i === m ? GAP * 0.3 : GAP); // sobra no fim (alucinação do Whisper) custa pouco
      if (diag <= up && diag <= left) { D[i][j] = diag; B[i][j] = 0; }
      else if (up <= left) { D[i][j] = up; B[i][j] = 1; }
      else { D[i][j] = left; B[i][j] = 2; }
    }
  }
  const map = new Array(m).fill(-1);
  let i = m, j = n;
  while (i > 0 || j > 0) {
    const b = i > 0 && j > 0 ? B[i][j] : i > 0 ? 1 : 2;
    if (b === 0) {
      if (tokenCost(scriptToks[i - 1].tok, heardToks[j - 1].tok) < 1) map[i - 1] = j - 1;
      i--; j--;
    } else if (b === 1) i--;
    else j--;
  }
  return map;
}

/* ------------- legendas SRT ------------- */
function srtTime(sec) {
  const ms = Math.max(0, Math.round(sec * 1000));
  const h = Math.floor(ms / 3600000), m = Math.floor((ms % 3600000) / 60000), s = Math.floor((ms % 60000) / 1000);
  return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")},${String(ms % 1000).padStart(3, "0")}`;
}

export function wordsToSrt(words, { maxWords = 6, maxChars = 32 } = {}) {
  const cues = [];
  let buf = [];
  const flush = () => {
    if (!buf.length) return;
    cues.push({ ini: buf[0].ini, fim: Math.max(buf[buf.length - 1].fim, buf[0].ini + 0.5), text: buf.map((w) => w.w).join(" ") });
    buf = [];
  };
  for (const w of words) {
    const len = buf.map((x) => x.w).join(" ").length + w.w.length + 1;
    if (buf.length && (buf.length >= maxWords || len > maxChars || w.shot !== buf[0].shot)) flush();
    buf.push(w);
    if (/[.!?…]$/.test(w.w)) flush();
  }
  flush();
  return cues.map((c, i) => `${i + 1}\n${srtTime(c.ini)} --> ${srtTime(c.fim)}\n${c.text}\n`).join("\n");
}

/* ------------- palco temporário: template + film.json + timing.json ------------- */
export function prepareStage(filmDir, { semTiming = false, cfg = CANAL_PADRAO, film = null, rascunho = false } = {}) {
  const p = filmPaths(filmDir);
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "curtos-palco-"));
  fs.copyFileSync(TEMPLATE_HTML, path.join(tmp, "index.html"));
  const raw = film || JSON.parse(fs.readFileSync(p.film, "utf-8"));
  const staged = stageFilm(raw, cfg);
  if (rascunho) staged.aprovado = false; // prévia sempre leva a marca d'água
  fs.writeFileSync(path.join(tmp, "film.json"), JSON.stringify(staged));
  if (!semTiming && fs.existsSync(p.timing)) fs.copyFileSync(p.timing, path.join(tmp, "timing.json"));
  if (Array.isArray(raw.fundo_takes) && raw.fundo_takes.length) {
    // várias tomadas (clipes) de fundo: cada cena divide o tempo igualmente entre as suas tomadas,
    // e cada clipe é esticado/encolhido para caber no seu trecho. Vira quadros JPG a 30 qps.
    const timing = !semTiming && fs.existsSync(p.timing) ? JSON.parse(fs.readFileSync(p.timing, "utf-8")) : null;
    const alvo = shotTimes(raw, timing, staged.wps || WPS);
    const slots = [];
    alvo.shots.forEach((sh, i) => {
      const ks = raw.fundo_takes.filter((k) => k.cena === i);
      const fim = i === alvo.shots.length - 1 ? alvo.dur : sh.fim;
      const d = (fim - sh.ini) / Math.max(1, ks.length);
      ks.forEach((k) => slots.push({ arq: path.resolve(p.dir, k.arquivo), d }));
    });
    const fdir = path.join(tmp, "fundo");
    fs.mkdirSync(fdir);
    const args = ["-loglevel", "error"];
    const fc = [];
    slots.forEach((sl, j) => {
      if (!fs.existsSync(sl.arq)) die(`tomada não encontrada: ${sl.arq}`);
      const r = spawnSync("ffprobe", ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", sl.arq], { encoding: "utf-8" });
      const dsrc = parseFloat(r.stdout) || sl.d;
      args.push(...hwaccelArgs(), "-i", sl.arq);
      fc.push(`[${j}:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,setpts=(PTS-STARTPTS)*${(sl.d / dsrc).toFixed(4)},fps=30,trim=duration=${sl.d.toFixed(3)}[t${j}]`);
    });
    fc.push(`${slots.map((_, j) => `[t${j}]`).join("")}concat=n=${slots.length}:v=1:a=0[v]`);
    args.push("-filter_complex", fc.join(";"), "-map", "[v]", "-q:v", "3", path.join(fdir, "f%05d.jpg"));
    const r = spawnSync("ffmpeg", args, { stdio: "inherit" });
    if (r.status !== 0) die("ffmpeg falhou ao montar as tomadas de fundo");
    staged.fundo_frames = { padrao: "fundo/f%05d.jpg", fps: 30, n: fs.readdirSync(fdir).length };
    fs.writeFileSync(path.join(tmp, "film.json"), JSON.stringify(staged));
  } else if (raw.fundo_video) {
    // vídeo de fundo (ex.: Blender): vira quadros JPG a 30 qps que o template desenha por baixo de tudo
    const src = path.resolve(p.dir, raw.fundo_video);
    if (!fs.existsSync(src)) die(`fundo_video não encontrado: ${src}`);
    const fdir = path.join(tmp, "fundo");
    fs.mkdirSync(fdir);
    // fundo_plano (plano.json com "cenas": limites de cada cena no vídeo de fundo): cada trecho é
    // esticado/encolhido para a duração real da cena (voz) ou estimada (rascunho sem voz).
    let vf = "fps=30,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920";
    if (raw.fundo_plano) {
      const plano = JSON.parse(fs.readFileSync(path.resolve(p.dir, raw.fundo_plano), "utf-8"));
      const lim = plano.cenas || [];
      const timing = !semTiming && fs.existsSync(p.timing) ? JSON.parse(fs.readFileSync(p.timing, "utf-8")) : null;
      const alvo = shotTimes(raw, timing, staged.wps || WPS);
      if (lim.length === alvo.shots.length + 1) {
        const partes = alvo.shots.map((sh, i) => {
          const a0 = lim[i], a1 = lim[i + 1];
          const fim = i === alvo.shots.length - 1 ? alvo.dur : sh.fim;
          const k = (fim - sh.ini) / Math.max(0.1, a1 - a0);
          return `[0:v]trim=start=${a0}:end=${a1},setpts=(PTS-STARTPTS)*${k.toFixed(4)}[s${i}]`;
        });
        vf = `${partes.join(";")};${alvo.shots.map((_, i) => `[s${i}]`).join("")}concat=n=${alvo.shots.length}:v=1:a=0,${vf}`;
      } else console.warn(`aviso: fundo_plano tem ${lim.length} limites, esperado ${alvo.shots.length + 1}; fundo sem ajuste`);
    }
    const r = spawnSync("ffmpeg", ["-loglevel", "error", "-i", src, raw.fundo_plano ? "-filter_complex" : "-vf", vf, "-q:v", "3", path.join(fdir, "f%05d.jpg")], { stdio: "inherit" });
    if (r.status !== 0) die("ffmpeg falhou ao extrair o fundo_video");
    staged.fundo_frames = { padrao: "fundo/f%05d.jpg", fps: 30, n: fs.readdirSync(fdir).length };
    fs.writeFileSync(path.join(tmp, "film.json"), JSON.stringify(staged));
  }
  if (raw.mundo3d) {
    // cena 3D do filme: o módulo do filme + three.js ao lado do index.html
    const mundo = path.join(p.dir, raw.mundo3d);
    if (!fs.existsSync(mundo)) die(`mundo3d não encontrado: ${mundo}`);
    fs.copyFileSync(mundo, path.join(tmp, path.basename(raw.mundo3d)));
    staged.mundo3d = path.basename(raw.mundo3d);
    fs.writeFileSync(path.join(tmp, "film.json"), JSON.stringify(staged));
    fs.copyFileSync(path.join(CURTOS_ROOT, "..", "node_modules", "three", "build", "three.module.js"), path.join(tmp, "three.module.js"));
  }
  return { dir: tmp, html: path.join(tmp, "index.html"), cleanup: () => fs.rmSync(tmp, { recursive: true, force: true }) };
}

/* ------------- números por extenso -> algarismos (para a legenda na tela) ------------- */
const NUM_VAL = {
  zero: 0, um: 1, uma: 1, dois: 2, duas: 2, tres: 3, quatro: 4, cinco: 5, seis: 6, sete: 7, oito: 8, nove: 9,
  dez: 10, onze: 11, doze: 12, treze: 13, quatorze: 14, catorze: 14, quinze: 15, dezesseis: 16, dezessete: 17,
  dezoito: 18, dezenove: 19, vinte: 20, trinta: 30, quarenta: 40, cinquenta: 50, sessenta: 60, setenta: 70,
  oitenta: 80, noventa: 90, cem: 100, cento: 100, duzentos: 200, duzentas: 200, trezentos: 300, trezentas: 300,
  quatrocentos: 400, quatrocentas: 400, quinhentos: 500, quinhentas: 500, seiscentos: 600, seiscentas: 600,
  setecentos: 700, setecentas: 700, oitocentos: 800, oitocentas: 800, novecentos: 900, novecentas: 900,
};
const MULT = { mil: 1e3, milhao: 1e6, milhoes: 1e6, bilhao: 1e9, bilhoes: 1e9 };
const norm1 = (w) => String(w).toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^a-z]/g, "");

function formatNumero(v, comMult) {
  if (v >= 1e9 && comMult) return `${(v / 1e9).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} bilhões`;
  if (v >= 1e6 && comMult) {
    const x = v / 1e6;
    return `${x.toLocaleString("pt-BR", { maximumFractionDigits: 1 })} ${x < 2 ? "milhão" : "milhões"}`;
  }
  if (v >= 1000 && v < 2100 && !comMult) return String(v); // anos: 1919
  return v.toLocaleString("pt-BR");
}

/**
 * Junta palavras de número por extenso em um só item com algarismos, mantendo o tempo:
 * "oito milhões e setecentos mil" -> "8,7 milhões"; "mil novecentos e dezenove" -> "1919".
 * Cada palavra tem {w, ini, fim, shot}; o resultado também.
 */
export function numerosEmAlgarismos(words) {
  const out = [];
  let i = 0;
  while (i < words.length) {
    const n0 = norm1(words[i].w);
    if (!(n0 in NUM_VAL) && !(n0 === "mil")) { out.push(words[i]); i++; continue; }
    let total = 0, grupo = 0, j = i, last = i, usouMilhao = false;
    while (j < words.length && words[j].shot === words[i].shot) {
      const n = norm1(words[j].w);
      if (n in NUM_VAL) { grupo += NUM_VAL[n]; last = j; }
      else if (n === "mil") { total += (grupo || 1) * 1000; grupo = 0; last = j; }
      else if (n in MULT) { total += (grupo || 1) * MULT[n]; grupo = 0; last = j; usouMilhao = true; }
      else if (n === "e" && j + 1 < words.length && (norm1(words[j + 1].w) in NUM_VAL || norm1(words[j + 1].w) === "mil")) { /* conector */ }
      else break;
      if (/[.,!?;:…]$/.test(words[j].w)) { j++; break; }
      j++;
    }
    const valor = total + grupo;
    const span = words.slice(i, last + 1);
    // "um"/"uma" sozinhos são artigo, não número
    if (span.length === 1 && ["um", "uma"].includes(n0)) { out.push(words[i]); i++; continue; }
    const pont = (words[last].w.match(/[.,!?;:…]+$/) || [""])[0];
    const precisaDe = usouMilhao && !pont && last + 1 < words.length && norm1(words[last + 1].w) !== "de";
    out.push({ ...words[i], w: formatNumero(valor, usouMilhao) + (precisaDe ? " de" : "") + pont, fim: words[last].fim, numero: true });
    i = last + 1;
  }
  return out;
}
