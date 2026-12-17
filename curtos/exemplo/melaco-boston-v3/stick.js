// Estilo stickman: papel claro, traço preto "à mão" (tremido que ferve a 8 qps), melaço como única cor forte.
export async function criar({ canvas, W, H }) {
  const g = canvas.getContext("2d");
  const INK = "#151515", PAPER = "#F6F1E6", MOL = "#6B3109", MOL2 = "#A8571B", SNOW = "#FFFFFF";
  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  const ease = (x) => 1 - Math.pow(1 - clamp(x), 3);
  const lerp = (a, b, k) => a + (b - a) * k;
  let BOIL = 0; // muda 8x por segundo: o traço "respira" como desenho à mão
  const hash = (n) => { const s = Math.sin(n * 127.1 + BOIL * 311.7) * 43758.5453; return s - Math.floor(s); };
  const j = (n, a = 2.2) => (hash(n) - 0.5) * 2 * a;

  // papel com fibras fixas (desenhado uma vez)
  const paper = document.createElement("canvas"); paper.width = W; paper.height = H;
  {
    const p = paper.getContext("2d");
    p.fillStyle = PAPER; p.fillRect(0, 0, W, H);
    let s = 7;
    const r = () => ((s = (s * 16807) % 2147483647) / 2147483647);
    for (let i = 0; i < 2600; i++) { p.fillStyle = `rgba(120,100,70,${0.03 + r() * 0.05})`; p.fillRect(r() * W, r() * H, 1 + r() * 3, 1 + r() * 2); }
  }

  // ---------- primitivas com traço à mão ----------
  let seedN = 0;
  function line(x1, y1, x2, y2, w = 9, col = INK) {
    const n = ++seedN;
    g.strokeStyle = col; g.lineWidth = w; g.lineCap = "round"; g.lineJoin = "round";
    const mx = (x1 + x2) / 2 + j(n, 3), my = (y1 + y2) / 2 + j(n + 0.5, 3);
    g.beginPath(); g.moveTo(x1 + j(n + 1), y1 + j(n + 2)); g.quadraticCurveTo(mx, my, x2 + j(n + 3), y2 + j(n + 4)); g.stroke();
  }
  function poly(pts, { fill = null, w = 8, col = INK, close = true } = {}) {
    const n = ++seedN;
    g.beginPath();
    pts.forEach(([x, y], i) => (i ? g.lineTo(x + j(n + i), y + j(n + i + 0.3)) : g.moveTo(x + j(n), y + j(n + 0.3))));
    if (close) g.closePath();
    if (fill) { g.fillStyle = fill; g.fill(); }
    if (w) { g.strokeStyle = col; g.lineWidth = w; g.lineJoin = "round"; g.lineCap = "round"; g.stroke(); }
  }
  function circle(x, y, r, { fill = null, w = 9 } = {}) {
    const n = ++seedN;
    g.beginPath();
    for (let i = 0; i <= 24; i++) { const a = (i / 24) * Math.PI * 2 + 0.3; const rr = r + j(n + i * 0.1, r * 0.05); g.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr); }
    if (fill) { g.fillStyle = fill; g.fill(); }
    if (w) { g.strokeStyle = INK; g.lineWidth = w; g.stroke(); }
  }
  function text(s, x, y, size = 54, col = INK, rot = 0) {
    g.save(); g.translate(x, y); g.rotate(rot + j(++seedN, 0.015));
    g.font = `800 ${size}px "Inter", system-ui, sans-serif`; g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = col; g.fillText(s, 0, 0); g.restore();
  }

  // ---------- stickman ----------
  // pose: ângulos (rad) de braços/pernas a partir do corpo; s = escala (altura ~ 300*s)
  function stick(x, y, s = 1, pose = {}, extra = {}) {
    const { armL = 2.4, armR = 0.7, legL = 1.85, legR = 1.3, lean = 0, elbow = 0.3 } = pose;
    const head = 34 * s, body = 120 * s, limb = 70 * s, w = 10 * s;
    const hip = [x, y - limb * 1.9];
    const nx = hip[0] + Math.sin(lean) * body, ny = hip[1] - Math.cos(lean) * body;
    const sh = [lerp(hip[0], nx, 0.85), lerp(hip[1], ny, 0.85)];
    const limbTo = (o, a, l, bend) => {
      const ex = o[0] + Math.cos(a) * l, ey = o[1] + Math.sin(a) * l;
      const hx = ex + Math.cos(a + bend) * l, hy = ey + Math.sin(a + bend) * l;
      line(o[0], o[1], ex, ey, w); line(ex, ey, hx, hy, w);
      return [hx, hy];
    };
    line(hip[0], hip[1], nx, ny, w);
    limbTo(hip, legL, limb, -0.1); limbTo(hip, legR, limb, 0.1);
    const hL = limbTo(sh, armL, limb * 0.85, elbow), hR = limbTo(sh, armR, limb * 0.85, -elbow);
    const hx = nx + Math.sin(lean) * head, hy = ny - Math.cos(lean) * head;
    circle(hx, hy, head, { fill: extra.headFill || PAPER, w });
    if (extra.hat) { // chapéu-coco de 1919
      poly([[hx - head * 1.3, hy - head * 0.55], [hx + head * 1.3, hy - head * 0.55]], { w: w * 0.9, close: false });
      poly([[hx - head * 0.75, hy - head * 0.55], [hx - head * 0.65, hy - head * 1.35], [hx + head * 0.65, hy - head * 1.35], [hx + head * 0.75, hy - head * 0.55]], { fill: INK, w: 0 });
    }
    if (extra.face === "medo") {
      circle(hx - head * 0.35, hy - head * 0.1, head * 0.16, { fill: INK, w: 0 }); circle(hx + head * 0.35, hy - head * 0.1, head * 0.16, { fill: INK, w: 0 });
      circle(hx, hy + head * 0.45, head * 0.22, { fill: INK, w: 0 });
    } else if (extra.face === "x") {
      for (const sx of [-1, 1]) { line(hx + sx * head * 0.35 - 8 * s, hy - 14 * s, hx + sx * head * 0.35 + 8 * s, hy + 2 * s, 5 * s); line(hx + sx * head * 0.35 + 8 * s, hy - 14 * s, hx + sx * head * 0.35 - 8 * s, hy + 2 * s, 5 * s); }
    }
    return { hL, hR, head: [hx, hy] };
  }

  // ---------- cenário ----------
  function chao(y) { g.fillStyle = "#E4DDCF"; g.fillRect(0, y, W, H - y); line(-20, y, W + 20, y, 8); for (let i = 0; i < 6; i++) line(60 + i * 190, y + 60, 150 + i * 190, y + 60, 6, "#B9AF9C"); }
  function predio(x, y, w, h, janelas = true) {
    poly([[x, y], [x, y - h], [x + w, y - h], [x + w, y]], { fill: PAPER, w: 8 });
    poly([[x - 8, y - h], [x + w + 8, y - h]], { w: 10, close: false });
    if (janelas) for (let r = 0; r < Math.floor(h / 110) - 1; r++) for (let c = 0; c < Math.floor(w / 90); c++) {
      const wx = x + 28 + c * 90, wy = y - h + 40 + r * 110;
      poly([[wx, wy], [wx + 44, wy], [wx + 44, wy + 60], [wx, wy + 60]], { w: 5 });
    }
  }
  function tanque(cx, base, r, h, k = 0) { // k: 0 inteiro, 1 explodido
    if (k <= 0) {
      poly([[cx - r, base], [cx - r, base - h], [cx + r, base - h], [cx + r, base]], { fill: "#B27A4A", w: 9 });
      g.beginPath(); g.ellipse(cx, base - h, r, r * 0.22, 0, 0, Math.PI * 2); g.fillStyle = "#9B6538"; g.fill(); g.strokeStyle = INK; g.lineWidth = 8; g.stroke();
      for (let i = 1; i < 4; i++) line(cx - r, base - (h * i) / 4, cx + r, base - (h * i) / 4, 4);
      for (let i = 0; i < 4; i++) for (let q = 0; q < 7; q++) circle(cx - r + 20 + q * ((2 * r - 40) / 6), base - (h * (i + 0.5)) / 4, 4, { fill: INK, w: 0 });
      return;
    }
    // placas voando
    for (let i = 0; i < 7; i++) {
      const a = -Math.PI / 2 + (i - 3) * 0.42, d = ease(k) * (240 + i * 25);
      const px = cx + Math.cos(a) * d, py = base - h * 0.6 + Math.sin(a) * d + k * k * 160;
      g.save(); g.translate(px, py); g.rotate(k * (i - 3) * 1.4);
      poly([[-55, -35], [55, -35], [55, 35], [-55, 35]], { fill: "#B27A4A", w: 7 }); g.restore();
    }
  }
  function onda(xf, base, hgt, { t = 0, frente = 1, cor = MOL, brilho = true } = {}) {
    // onda que se enrola pra frente (frente = 1: vai pra direita); xf = pé da face da onda
    const f = frente, h = hgt, n = ++seedN, w = Math.sin(t * 5) * h * 0.02;
    const back = f > 0 ? -80 : W + 80;
    const P = (x, y) => [x + j(n + x * 0.01, 2.5), y + j(n + y * 0.01, 2.5)];
    g.beginPath();
    g.moveTo(...P(back, base + 12));
    g.lineTo(...P(back, base - h * 0.32));
    g.bezierCurveTo(...P(lerp(back, xf, 0.45), base - h * 0.38), ...P(xf - f * h * 0.45, base - h * 0.98), ...P(xf - f * h * 0.02, base - h - w)); // costas até a crista
    g.bezierCurveTo(...P(xf + f * h * 0.32, base - h * 1.0), ...P(xf + f * h * 0.46, base - h * 0.78), ...P(xf + f * h * 0.36, base - h * 0.6)); // lábio que cai
    g.bezierCurveTo(...P(xf + f * h * 0.3, base - h * 0.5), ...P(xf + f * h * 0.16, base - h * 0.58), ...P(xf + f * h * 0.12, base - h * 0.68)); // dobra pra dentro
    g.bezierCurveTo(...P(xf + f * h * 0.02, base - h * 0.5), ...P(xf + f * h * 0.1, base - h * 0.2), ...P(xf + f * h * 0.22, base + 12)); // face
    g.closePath();
    g.fillStyle = cor; g.fill(); g.strokeStyle = INK; g.lineWidth = 10; g.lineJoin = "round"; g.stroke();
    if (brilho) {
      g.save(); g.strokeStyle = MOL2; g.lineWidth = 16; g.lineCap = "round"; g.globalAlpha = 0.85;
      g.beginPath(); g.moveTo(xf - f * h * 0.42, base - h * 0.78); g.quadraticCurveTo(xf - f * h * 0.15, base - h * 0.95, xf + f * h * 0.18, base - h * 0.92); g.stroke();
      g.lineWidth = 10; g.beginPath(); g.moveTo(xf - f * h * 0.7, base - h * 0.45); g.quadraticCurveTo(xf - f * h * 0.5, base - h * 0.62, xf - f * h * 0.35, base - h * 0.66); g.stroke();
      g.restore();
    }
    for (let i = 0; i < 5; i++) { const u = (t * 1.6 + i * 0.21) % 1; circle(xf + f * h * (0.3 + 0.03 * i), base - h * 0.55 + u * h * 0.5, 10 - i, { fill: cor, w: 5 }); }
  }

  function caminhao(x, y, s = 1, rot = 0) {
    g.save(); g.translate(x, y); g.rotate(rot); g.scale(s, s);
    poly([[-150, -20], [40, -20], [40, -130], [-150, -130]], { fill: "#C9B79A", w: 8 });
    poly([[40, -20], [140, -20], [140, -80], [110, -110], [40, -110]], { fill: "#D7261E", w: 8 });
    poly([[70, -95], [105, -95], [120, -78], [70, -78]], { fill: PAPER, w: 5 });
    circle(-95, -10, 28, { fill: INK, w: 0 }); circle(90, -10, 28, { fill: INK, w: 0 });
    circle(-95, -10, 10, { fill: PAPER, w: 0 }); circle(90, -10, 10, { fill: PAPER, w: 0 });
    g.restore();
  }
  function sol(x, y, r, t) {
    circle(x, y, r, { fill: "#FFC531", w: 8 });
    for (let i = 0; i < 10; i++) { const a = i * 0.628 + t * 0.6; line(x + Math.cos(a) * (r + 18), y + Math.sin(a) * (r + 18), x + Math.cos(a) * (r + 58), y + Math.sin(a) * (r + 58), 7); }
  }
  function cheiro(x, y, t, n = 3) {
    for (let i = 0; i < n; i++) {
      const pts = []; const ox = x + (i - (n - 1) / 2) * 70;
      for (let q = 0; q <= 8; q++) pts.push([ox + Math.sin(q * 1.1 + t * 4 + i) * 22, y - q * 28]);
      poly(pts, { w: 8, col: MOL2, close: false });
    }
  }
  function termometro(x, y, k) {
    poly([[x - 26, y], [x - 26, y - 360], [x + 26, y - 360], [x + 26, y]], { fill: PAPER, w: 8 });
    circle(x, y + 30, 46, { fill: "#2F7BD8", w: 8 });
    const lvl = lerp(0.75, 0.12, k);
    g.fillStyle = "#2F7BD8"; g.fillRect(x - 14, y - 360 * lvl, 28, 360 * lvl + 10);
    for (let i = 1; i < 6; i++) line(x + 26, y - i * 60, x + 50, y - i * 60, 5);
  }
  function placa(x, y, txt, size = 64, rot = 0) {
    g.save(); g.translate(x, y); g.rotate(rot);
    g.font = `900 ${size}px "Inter", system-ui, sans-serif`; const w = g.measureText(txt).width + 60;
    poly([[-w / 2, -size * 0.8], [w / 2, -size * 0.8], [w / 2, size * 0.8], [-w / 2, size * 0.8]], { fill: PAPER, w: 8 });
    g.restore(); text(txt, x, y + 4, size, INK, rot);
  }
  function neve(t, n = 40) {
    for (let i = 0; i < n; i++) {
      const x = (i * 263.7 + Math.sin(t + i) * 30) % W, y = ((i * 97.3 + t * 90) % 1300) + 150;
      g.fillStyle = "#c9ced6"; g.beginPath(); g.arc(x, y, 6, 0, Math.PI * 2); g.fill();
    }
  }
  function zoom(k, cx, cy, f) { g.save(); g.translate(cx, cy); g.scale(k, k); g.translate(-cx, -cy); f(); g.restore(); }
  function tremor(t, a) { g.translate(Math.sin(t * 61) * a, Math.cos(t * 47) * a); }

  const GROUND = 1130;
  const CENAS = {
    // 0 gancho: onda gigante vem pra cima do stickman, que corre
    0(t, sp, d) {
      const k = clamp(sp / d);
      zoom(1 + k * 0.08, W / 2, 700, () => {
        predio(-40, GROUND, 300, 620); predio(780, GROUND, 340, 700);
        chao(GROUND);
        onda(lerp(380, 560, ease(k)), GROUND, 820, { t, frente: 1 });
        const run = Math.sin(sp * 16);
        stick(800, GROUND, 1.15, { armL: 3.6 + run * 0.6, armR: -0.3 - run * 0.6, legL: 1.3 + run * 0.6, legR: 1.9 - run * 0.6, lean: 0.25 }, { hat: true, face: "medo" });
        text("!!", 930, 640, 110, "#D7261E", 0.2);
      });
    },
    // 1 Boston, 1919: a cidade calma, stickman segura a placa
    1(t, sp, d) {
      const k = clamp(sp / d);
      zoom(1.12 - k * 0.1, W / 2, 900, () => {
        for (let i = 0; i < 6; i++) predio(-40 + i * 190, GROUND, 170, 380 + ((i * 137) % 5) * 70);
        chao(GROUND);
        tanque(880, GROUND, 120, 300);
        const p = stick(330, GROUND, 1.2, { armL: -2.0, armR: -1.1 }, { hat: true });
        placa(380, 520, "BOSTON 1919", 76, -0.05);
      });
    },
    // 2 o tanque gigante, com o stickman minúsculo do lado
    2(t, sp, d) {
      const k = clamp(sp / d);
      zoom(1.25 - ease(k) * 0.25, 540, 1000, () => {
        predio(-60, GROUND, 200, 520); predio(900, GROUND, 220, 560);
        chao(GROUND);
        tanque(540, GROUND, 290, 760);
        stick(160, GROUND, 0.7, { armL: -1.9, armR: -0.4, lean: -0.15 }, { hat: true, face: "medo" });
        // seta de altura
        line(870, GROUND - 10, 870, GROUND - 770, 7); line(850, GROUND - 740, 870, GROUND - 775, 7); line(890, GROUND - 740, 870, GROUND - 775, 7);
        text("15 m", 960, GROUND - 400, 60, INK, -1.5708);
        text("8,7 milhões de litros", 540, 230, 58, MOL);
      });
    },
    // 3 vazava, então pintaram de marrom
    3(t, sp, d) {
      const k = clamp(sp / d);
      chao(GROUND);
      tanque(500, GROUND, 330, 820);
      // tinta marrom subindo pelo casco
      g.save(); g.globalAlpha = 0.9; g.fillStyle = "#6E3B16"; g.fillRect(500 - 330 + 6, GROUND - 820 * ease(k * 1.2), 520 * ease(k), 820 * ease(k * 1.2) - 4); g.restore();
      for (let i = 0; i < 5; i++) { const u = (sp * 0.7 + i * 0.23) % 1; const x = 230 + i * 120; line(x, GROUND - 640, x, GROUND - 640 + u * 300, 12, MOL); circle(x, GROUND - 640 + u * 300 + 10, 13, { fill: MOL, w: 0 }); }
      const rx = lerp(240, 720, ease(k));
      const pnt = stick(rx + 70, GROUND, 1.0, { armL: -0.9, armR: -1.6 + Math.sin(sp * 10) * 0.25 }, { hat: true });
      line(pnt.hR[0], pnt.hR[1], pnt.hR[0] - 30, pnt.hR[1] - 120, 9); poly([[pnt.hR[0] - 70, pnt.hR[1] - 150], [pnt.hR[0] + 10, pnt.hR[1] - 150], [pnt.hR[0] + 10, pnt.hR[1] - 110], [pnt.hR[0] - 70, pnt.hR[1] - 110]], { fill: "#6E3B16", w: 7 });
      stick(950, GROUND, 1.0, { armL: -1.2, armR: -1.95 }, { face: "medo" });
      text("shhh...", 940, 590, 64, INK, 0.1);
    },
    // 5 a onda corre a rua a 56 km/h
    5(t, sp, d) {
      const k = clamp(sp / d);
      g.save();
      const off = (sp * 900) % 380;
      for (let i = -1; i < 5; i++) predio(i * 380 + off - 300, GROUND, 300, 520 + ((i + 3) * 97 % 4) * 60);
      chao(GROUND);
      for (let i = 0; i < 7; i++) line(-40, 380 + i * 90, 260 + ((i * 53) % 4) * 40, 380 + i * 90, 6, "#9D927D"); // linhas de velocidade
      onda(lerp(330, 470, k), GROUND, 760, { t, frente: 1 });
      for (let i = 0; i < 2; i++) { const r = Math.sin(sp * 18 + i * 2); stick(700 + i * 200, GROUND, 1.0, { armL: 3.6 + r * 0.6, armR: -0.3 - r * 0.6, legL: 1.3 + r * 0.6, legR: 1.9 - r * 0.6, lean: 0.3 }, { hat: i === 0, face: "medo" }); }
      placa(780, 330, "56 km/h", 90, 0.06);
      g.restore();
    },
    // 6 arranca prédio e joga caminhão no mar
    6(t, sp, d) {
      const k = clamp(sp / d);
      g.save(); tremor(t, 8);
      chao(GROUND);
      g.fillStyle = "#8EC3E6"; g.fillRect(760, GROUND - 6, W, H); line(760, GROUND, W + 20, GROUND, 8); // porto
      g.save(); g.translate(280, GROUND); g.rotate(ease(k) * 0.55); predio(-150, 0, 300, 620); g.restore();
      onda(lerp(180, 560, ease(k)), GROUND, 520, { t, frente: 1 });
      const tx = lerp(420, 900, ease(k)), ty = GROUND - 80 - Math.sin(k * Math.PI) * 520 + k * 120;
      caminhao(tx, ty, 0.95, k * 5);
      if (k > 0.8) { for (let i = 0; i < 6; i++) { const a = -2.6 + i * 0.4; line(920, GROUND, 920 + Math.cos(a) * 140 * (k - 0.8) * 5, GROUND + Math.sin(a) * 140 * (k - 0.8) * 5, 8, "#2F7BD8"); } }
      text("CRASH!", 300, 360, 110, "#D7261E", -0.15);
      g.restore();
    },
    // 7 o frio: o melaço vira cola
    7(t, sp, d) {
      const k = clamp(sp / d);
      g.save(); g.fillStyle = `rgba(120,170,230,${0.18 * k})`; g.fillRect(0, 0, W, H); g.restore();
      predio(-40, GROUND - 60, 300, 560); predio(780, GROUND - 60, 340, 600);
      const lvl = GROUND - 60;
      const p = stick(470, lvl + 90, 1.25, { armL: -2.3 + Math.sin(sp * 9) * 0.3, armR: -0.8 - Math.sin(sp * 9) * 0.3, lean: -0.25 + Math.sin(sp * 9) * 0.1 }, { hat: true, face: "medo" });
      poly([[-20, lvl], [W + 20, lvl - 10], [W + 20, H * 0.78], [-20, H * 0.78]], { fill: k > 0.5 ? "#4A2408" : MOL, w: 10 });
      termometro(880, 880, k);
      text("?!", 560, 520, 100, "#D7261E", 0.2);
    },
    // 9 décadas depois, no calor, ainda cheirava a melaço
    9(t, sp, d) {
      const k = clamp(sp / d);
      sol(860, 380, 90, t);
      for (let i = 0; i < 5; i++) predio(-40 + i * 230, GROUND, 210, 420 + ((i * 71) % 3) * 80);
      chao(GROUND);
      g.save(); g.globalAlpha = 0.55; for (let i = 0; i < 4; i++) { g.fillStyle = MOL; g.beginPath(); g.ellipse(160 + i * 260, GROUND + 80, 90, 22, 0, 0, Math.PI * 2); g.fill(); } g.restore();
      const ano = Math.round(lerp(1919, 1950, ease(k)));
      placa(300, 420, String(ano), 96, -0.06);
      const s1 = stick(470, GROUND, 1.2, { armL: -2.5, armR: -0.6, lean: -0.1 }, { face: "medo" });
      line(s1.hL[0], s1.hL[1], s1.head[0] - 30, s1.head[1] + 10, 8);
      cheiro(720, GROUND - 120, t, 3);
      text("eca!", 640, 560, 80, INK, -0.1);
    },
    // 10 fecho: stickman acena (o título vem do 2D)
    10(t, sp, d) {
      chao(GROUND);
      const a = Math.sin(sp * 8) * 0.4;
      stick(190, GROUND, 0.95, { armL: 2.5, armR: -1.3 + a, elbow: -0.6 }, { hat: true });
    },
    // 4 explosão do tanque
    4(t, sp, d) {
      const k = clamp(sp / d);
      g.save(); tremor(t, 14 * (1 - k));
      predio(-40, GROUND, 260, 560); predio(820, GROUND, 300, 600);
      chao(GROUND);
      tanque(540, GROUND, 230, 520, 0.15 + k);
      onda(540 + 320 * ease(k), GROUND, 380 + 120 * ease(k), { t, frente: 1 });
      onda(540 - 320 * ease(k), GROUND, 380 + 120 * ease(k), { t, frente: -1 });
      for (let i = 0; i < 9; i++) { // rebites "tiros"
        const a = -2.6 + i * 0.32, dd = 60 + ((sp * 900 + i * 80) % 520);
        const x = 540 + Math.cos(a) * dd, y = GROUND - 380 + Math.sin(a) * dd;
        circle(x, y, 9, { fill: INK, w: 0 }); line(x - Math.cos(a) * 40, y - Math.sin(a) * 40, x, y, 4);
      }
      text("POW!", 300, 420, 120, "#D7261E", -0.2); text("PÁ!", 820, 360, 96, "#D7261E", 0.25);
      g.restore();
    },
    // 8 "21 pessoas morreram": stickmen presos no melaço endurecido, tom triste
    8(t, sp, d) {
      const k = clamp(sp / d);
      g.save(); g.fillStyle = "rgba(40,45,60,0.18)"; g.fillRect(0, 0, W, H); g.restore();
      predio(-40, GROUND - 40, 300, 560); predio(800, GROUND - 40, 340, 600);
      chao(GROUND);
      const lvl = GROUND - 40;
      for (let i = 0; i < 3; i++) {
        const x = 230 + i * 310, sink = 150 + i * 25 + k * 40;
        stick(x, lvl + sink, 1.25, { armL: -2.1 + Math.sin(sp * 5 + i) * 0.25 * (1 - k), armR: -1.0 - Math.sin(sp * 4 + i) * 0.2 * (1 - k), lean: (i - 1) * 0.15 }, { face: i === 1 ? "x" : "medo", hat: i !== 2 });
      }
      poly([[-20, lvl], [W * 0.5, lvl - 25], [W + 20, lvl - 5], [W + 20, H * 0.78], [-20, H * 0.78]], { fill: "#3E1F0A", w: 10 });
      text("21", 540, 330, 220, "#D7261E");
    },
  };

  return {
    render(t, i, shot, sp) {
      BOIL = Math.floor(t * 8);
      seedN = 0;
      const d = Math.max(0.3, shot.fim - shot.ini);
      g.setTransform(1, 0, 0, 1, 0, 0);
      g.drawImage(paper, 0, 0);
      (CENAS[i] || CENAS[0])(t, sp, d);
      if (i < 9 && i !== 3) neve(t, i === 7 ? 50 : 22);
    },
  };
}
