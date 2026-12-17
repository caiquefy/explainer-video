/**
 * Mundo 3D do filme do melaço: North End de Boston, 15/jan/1919.
 * Rua de paralelepípedo, prédios de tijolo com lojas, trilho elevado, o tanque marrom que vazava,
 * a onda de melaço (com reflexo do céu), um caminhão, uma pessoa para dar escala e neve.
 * Determinístico: render(t, i, shot, sp) depende só do tempo e da cena.
 */
export async function criar({ THREE, canvas, W, H }) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1);
  renderer.setSize(W, H, false);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.1;
  renderer.outputColorSpace = THREE.SRGBColorSpace;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(50, W / H, 0.1, 1200);

  let seed = 1919;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;
  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  const ease = (x) => { x = clamp(x); return 1 - Math.pow(1 - x, 3); };
  const smooth = (a, b, x) => { const k = clamp((x - a) / (b - a)); return k * k * (3 - 2 * k); };
  const lerp = (a, b, k) => a + (b - a) * k;
  const C = (c) => new THREE.Color(c);
  const canvasTex = (w, h, draw, rep = [1, 1], srgb = true) => {
    const c = document.createElement("canvas");
    c.width = w; c.height = h;
    draw(c.getContext("2d"), w, h);
    const t = new THREE.CanvasTexture(c);
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.repeat.set(rep[0], rep[1]);
    t.anisotropy = 8;
    return t;
  };

  // ---------------- céu (cúpula com gradiente + sol) e reflexos ----------------
  const skyCanvas = document.createElement("canvas");
  skyCanvas.width = 64; skyCanvas.height = 512;
  const skyCtx = skyCanvas.getContext("2d");
  const skyTex = new THREE.CanvasTexture(skyCanvas);
  skyTex.colorSpace = THREE.SRGBColorSpace;
  function paintSky(top, mid, horizon) {
    const g = skyCtx.createLinearGradient(0, 0, 0, 512);
    g.addColorStop(0, top); g.addColorStop(0.42, mid); g.addColorStop(0.5, horizon); g.addColorStop(1, "#3a3430");
    skyCtx.fillStyle = g; skyCtx.fillRect(0, 0, 64, 512);
    skyTex.needsUpdate = true;
  }
  const dome = new THREE.Mesh(new THREE.SphereGeometry(900, 32, 16), new THREE.MeshBasicMaterial({ map: skyTex, side: THREE.BackSide, fog: false, depthWrite: false }));
  scene.add(dome);
  const sunDisc = new THREE.Mesh(new THREE.CircleGeometry(28, 32), new THREE.MeshBasicMaterial({ color: "#fff6dc", fog: false, transparent: true, opacity: 0.9 }));
  scene.add(sunDisc);

  const PALETTES = {
    dia: ["#4f86c9", "#a9c9ea", "#f3e3c8"],
    frio: ["#40546f", "#8ea0b8", "#c9d3df"],
    luto: ["#0c1018", "#1d2430", "#3a3f4a"],
    verao: ["#2f7fd0", "#8cc6f0", "#ffe2a8"],
    entardecer: ["#3b2a5c", "#d9785a", "#ffb36b"],
  };
  // mapa de reflexo a partir do próprio céu (o melaço e o aço refletem)
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envCache = {};
  function envFor(name) {
    if (envCache[name]) return envCache[name];
    paintSky(...PALETTES[name]);
    const s = new THREE.Scene();
    const d = new THREE.Mesh(new THREE.SphereGeometry(10, 32, 16), new THREE.MeshBasicMaterial({ map: skyTex, side: THREE.BackSide }));
    const sd = new THREE.Mesh(new THREE.SphereGeometry(0.9, 16, 8), new THREE.MeshBasicMaterial({ color: "#ffffff" }));
    sd.position.set(-5, 6, 3);
    s.add(d, sd);
    envCache[name] = pmrem.fromScene(s, 0.02).texture;
    return envCache[name];
  }
  for (const k of Object.keys(PALETTES)) envFor(k);

  scene.fog = new THREE.Fog("#c9d8ea", 80, 420);
  const hemi = new THREE.HemisphereLight("#dbe8ff", "#6b5342", 0.9);
  const sun = new THREE.DirectionalLight("#ffe9c4", 3.2);
  sun.position.set(-60, 80, 40);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -110, right: 110, top: 110, bottom: -110, near: 1, far: 320 });
  sun.shadow.bias = -0.0005;
  sun.shadow.normalBias = 0.02;
  const fill = new THREE.DirectionalLight("#9fc2ff", 0.6);
  fill.position.set(50, 30, -40);
  scene.add(hemi, sun, sun.target, fill);

  // ---------------- rua ----------------
  const STREET_HALF = 9, LEN = 260, Z0 = 40;
  const cobble = canvasTex(512, 512, (g, w, h) => {
    g.fillStyle = "#4b4744"; g.fillRect(0, 0, w, h);
    for (let y = 0; y < h; y += 16) for (let x = (y / 16) % 2 ? -12 : 0; x < w; x += 24) {
      const v = 92 + rnd() * 46;
      g.fillStyle = `rgb(${v},${v - 6},${v - 12})`;
      g.beginPath(); g.roundRect(x + 2, y + 2, 20, 12, 5); g.fill();
      g.fillStyle = "rgba(255,255,255,0.08)"; g.fillRect(x + 4, y + 3, 14, 3);
    }
    // neve nas frestas
    for (let i = 0; i < 900; i++) { g.fillStyle = `rgba(240,245,255,${0.25 + rnd() * 0.4})`; g.fillRect(rnd() * w, rnd() * h, 2 + rnd() * 4, 1 + rnd() * 2); }
  }, [6, 70]);
  const street = new THREE.Mesh(new THREE.PlaneGeometry(STREET_HALF * 2, LEN), new THREE.MeshStandardMaterial({ map: cobble, roughness: 0.85 }));
  street.rotation.x = -Math.PI / 2; street.position.set(0, 0, Z0 - LEN / 2); street.receiveShadow = true;
  scene.add(street);
  const curbMat = new THREE.MeshStandardMaterial({ color: "#a39b92", roughness: 0.9 });
  for (const sx of [-1, 1]) {
    const walk = new THREE.Mesh(new THREE.BoxGeometry(3, 0.3, LEN), curbMat);
    walk.position.set(sx * (STREET_HALF + 1.5), 0.15, Z0 - LEN / 2); walk.receiveShadow = true;
    scene.add(walk);
  }
  // porto ao fundo (água) atrás do tanque
  const harbor = new THREE.Mesh(new THREE.PlaneGeometry(600, 300), new THREE.MeshStandardMaterial({ color: "#2b4a63", roughness: 0.25, metalness: 0.2 }));
  harbor.rotation.x = -Math.PI / 2; harbor.position.set(0, -0.4, -380); scene.add(harbor);

  // ---------------- prédios ----------------
  const awningCols = ["#1f6f5c", "#a23b2c", "#264d8c", "#c4882a", "#5b3b7a"];
  function facadeTex(base, floors, awning) {
    return canvasTex(256, 64 * floors + 64, (g, w, h) => {
      g.fillStyle = base; g.fillRect(0, 0, w, h);
      for (let y = 0; y < h; y += 6) for (let x = (y / 6) % 2 ? -7 : 0; x < w; x += 14) {
        const c = C(base).multiplyScalar(0.78 + rnd() * 0.36);
        g.fillStyle = `#${c.getHexString()}`; g.fillRect(x + 1, y + 1, 12, 4);
      }
      for (let f = 0; f < floors; f++) {
        const y0 = 18 + f * 64;
        for (let i = 0; i < 4; i++) {
          const x0 = 18 + i * 58;
          g.fillStyle = "#efe3cf"; g.fillRect(x0 - 4, y0 - 6, 38, 50); // moldura de pedra
          g.fillStyle = "#e3d5bd"; g.fillRect(x0 - 6, y0 - 9, 42, 6); // lintel
          const lit = rnd() < 0.15;
          const gl = g.createLinearGradient(0, y0, 0, y0 + 40);
          gl.addColorStop(0, lit ? "#ffd98a" : "#3c5574"); gl.addColorStop(1, lit ? "#e8a84a" : "#16233a");
          g.fillStyle = gl; g.fillRect(x0, y0, 30, 40);
          g.fillStyle = "rgba(255,255,255,0.22)"; g.fillRect(x0 + 3, y0 + 3, 9, 14);
          g.fillStyle = "#efe3cf"; g.fillRect(x0, y0 + 19, 30, 2); g.fillRect(x0 + 14, y0, 2, 40);
        }
      }
      // térreo: loja com vitrine e toldo
      const yb = h - 64;
      g.fillStyle = "#2a2522"; g.fillRect(0, yb, w, 64);
      g.fillStyle = "#6c8aa6"; g.fillRect(16, yb + 14, 150, 44);
      g.fillStyle = "rgba(255,255,255,0.25)"; g.fillRect(20, yb + 18, 40, 20);
      g.fillStyle = "#3b2a1c"; g.fillRect(180, yb + 10, 50, 54);
      g.fillStyle = awning;
      for (let x = 0; x < w; x += 24) { g.fillStyle = (x / 24) % 2 ? awning : "#f1e9dc"; g.fillRect(x, yb, 24, 12); }
      g.fillStyle = "#2f241e"; g.fillRect(0, 0, w, 12); // cornija
    });
  }
  const bricks = ["#8e3b2a", "#7a3326", "#9b4a33", "#6e2f24", "#a0573c", "#83402e"];
  const buildings = [];
  const roofMat = new THREE.MeshStandardMaterial({ color: "#3a312c", roughness: 0.9 });
  const trimMat = new THREE.MeshStandardMaterial({ color: "#2b211b", roughness: 0.8 });
  const snowMat = new THREE.MeshStandardMaterial({ color: "#f2f5fb", roughness: 0.95 });
  for (const side of [-1, 1]) {
    let z = Z0;
    while (z > -200) {
      if (z < -136 && z > -196) { z = -196; continue; } // praça aberta em volta do tanque
      const depth = 9 + rnd() * 6, floors = 3 + Math.floor(rnd() * 3), hgt = floors * 3.4 + 3.4;
      const face = new THREE.MeshStandardMaterial({ map: facadeTex(bricks[Math.floor(rnd() * bricks.length)], floors, awningCols[Math.floor(rnd() * awningCols.length)]), roughness: 0.82 });
      const side2 = new THREE.MeshStandardMaterial({ color: "#6b3226", roughness: 0.9 });
      const grp = new THREE.Group();
      const b = new THREE.Mesh(new THREE.BoxGeometry(depth, hgt, 12), [side2, side2, roofMat, roofMat, face, side2]);
      b.position.y = hgt / 2; b.castShadow = b.receiveShadow = true;
      grp.add(b);
      const parapet = new THREE.Mesh(new THREE.BoxGeometry(depth + 0.2, 0.8, 0.6), trimMat);
      parapet.position.set(0, hgt + 0.4, 6); grp.add(parapet);
      const roofSnow = new THREE.Mesh(new THREE.BoxGeometry(depth - 0.2, 0.15, 11.6), snowMat);
      roofSnow.position.y = hgt + 0.08; grp.add(roofSnow);
      if (rnd() < 0.7) {
        const ch = new THREE.Mesh(new THREE.BoxGeometry(1, 2.2, 1), side2);
        ch.position.set((rnd() - 0.5) * depth * 0.7, hgt + 1.1, (rnd() - 0.5) * 6); ch.castShadow = true; grp.add(ch);
      }
      const awn = new THREE.Mesh(new THREE.BoxGeometry(depth * 0.8, 0.12, 1.6), new THREE.MeshStandardMaterial({ color: awningCols[Math.floor(rnd() * awningCols.length)], roughness: 0.7 }));
      awn.position.set(0, 3.2, 6.8); awn.rotation.x = 0.25; awn.castShadow = true; grp.add(awn);
      grp.rotation.y = side === -1 ? Math.PI / 2 : -Math.PI / 2;
      grp.position.set(side * (STREET_HALF + 3 + 6), 0, z - depth / 2);
      scene.add(grp);
      buildings.push({ grp, side, z: z - depth / 2, hgt });
      z -= depth + 0.2;
    }
  }
  // postes de luz
  const lampMat = new THREE.MeshStandardMaterial({ color: "#1d2420", roughness: 0.5, metalness: 0.6 });
  for (let z = Z0 - 6; z > -150; z -= 18) for (const sx of [-1, 1]) {
    const post = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.12, 4.2, 8), lampMat);
    post.position.set(sx * (STREET_HALF + 0.6), 2.1, z); post.castShadow = true; scene.add(post);
    const lamp = new THREE.Mesh(new THREE.BoxGeometry(0.45, 0.6, 0.45), new THREE.MeshStandardMaterial({ color: "#ffe6a8", emissive: "#ffcf73", emissiveIntensity: 0.6 }));
    lamp.position.set(sx * (STREET_HALF + 0.6), 4.4, z); scene.add(lamp);
  }

  // ---------------- trilho elevado ----------------
  const steel = new THREE.MeshStandardMaterial({ color: "#33433a", roughness: 0.45, metalness: 0.7 });
  const railSegs = [];
  for (let z = Z0; z > -134; z -= 10) {
    const seg = new THREE.Group();
    for (const cx of [0, 3.6]) {
      const col = new THREE.Mesh(new THREE.BoxGeometry(0.45, 6.6, 0.45), steel); col.position.set(cx, 3.3, 0); col.castShadow = true; seg.add(col);
    }
    const brace = new THREE.Mesh(new THREE.BoxGeometry(3.6, 0.3, 0.3), steel); brace.position.set(1.8, 5.6, 0); seg.add(brace);
    const beam = new THREE.Mesh(new THREE.BoxGeometry(4.6, 1.0, 10.1), steel); beam.position.set(1.8, 7.0, -5); beam.castShadow = true; seg.add(beam);
    const ties = new THREE.Mesh(new THREE.BoxGeometry(5, 0.25, 10.1), new THREE.MeshStandardMaterial({ color: "#3b2b20", roughness: 0.9 })); ties.position.set(1.8, 7.6, -5); seg.add(ties);
    const snowTop = new THREE.Mesh(new THREE.BoxGeometry(4.8, 0.1, 10), snowMat); snowTop.position.set(1.8, 7.78, -5); seg.add(snowTop);
    seg.position.set(4.6, 0, z);
    scene.add(seg);
    railSegs.push({ seg, z });
  }

  // ---------------- tanque marrom (painéis) ----------------
  const TANK = { x: -2, z: -168, r: 13, h: 15 };
  const tankTex = canvasTex(512, 256, (g, w, h) => {
    g.fillStyle = "#5b3b23"; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 60; i++) { // escorridos de vazamento
      const x = rnd() * w, y = rnd() * h * 0.6, len = 30 + rnd() * 140;
      const gr = g.createLinearGradient(0, y, 0, y + len);
      gr.addColorStop(0, "rgba(28,12,3,0.0)"); gr.addColorStop(0.2, "rgba(28,12,3,0.75)"); gr.addColorStop(1, "rgba(28,12,3,0.0)");
      g.fillStyle = gr; g.fillRect(x, y, 2 + rnd() * 5, len);
    }
    for (let y = 20; y < h; y += 46) for (let x = 0; x < w; x += 10) { g.fillStyle = "rgba(20,10,4,0.6)"; g.beginPath(); g.arc(x + 5, y, 2, 0, 6.3); g.fill(); }
  }, [1, 1]);
  const tankMat = new THREE.MeshStandardMaterial({ map: tankTex, roughness: 0.55, metalness: 0.35, side: THREE.DoubleSide });
  const panels = [];
  const NP = 16;
  for (let i = 0; i < NP; i++) {
    const g = new THREE.CylinderGeometry(TANK.r, TANK.r, TANK.h, 6, 4, true, (i / NP) * Math.PI * 2, (Math.PI * 2) / NP);
    g.translate(0, TANK.h / 2, 0);
    const m = new THREE.Mesh(g, tankMat); m.castShadow = true;
    const pivot = new THREE.Group(); pivot.add(m);
    scene.add(pivot);
    panels.push({ pivot, ang: ((i + 0.5) / NP) * Math.PI * 2, spin: (rnd() - 0.5) * 2 });
  }
  const tankRoof = new THREE.Mesh(new THREE.ConeGeometry(TANK.r * 1.03, 3, 32), tankMat);
  tankRoof.castShadow = true; scene.add(tankRoof);
  const rings = [];
  for (let k = 1; k < 5; k++) {
    const ring = new THREE.Mesh(new THREE.TorusGeometry(TANK.r + 0.06, 0.13, 6, 64), new THREE.MeshStandardMaterial({ color: "#3a2616", roughness: 0.5, metalness: 0.5 }));
    ring.rotation.x = Math.PI / 2; ring.position.set(TANK.x, (k * TANK.h) / 5, TANK.z); scene.add(ring); rings.push(ring);
  }
  // gotas que escorrem (cena do vazamento)
  const drips = [];
  const dripMat = new THREE.MeshPhysicalMaterial({ color: "#2a1003", roughness: 0.1, clearcoat: 1 });
  for (let i = 0; i < 26; i++) {
    const a = Math.PI * 0.25 + (rnd() - 0.5) * 0.9;
    const m = new THREE.Mesh(new THREE.CapsuleGeometry(0.09, 0.5, 4, 8), dripMat);
    drips.push({ m, a, y0: 4 + rnd() * 9, sp: 0.6 + rnd() * 1.2, ph: rnd() * 5 });
    scene.add(m);
  }
  // rebites voando
  const rivets = [];
  const rivetMat = new THREE.MeshStandardMaterial({ color: "#2b1b10", metalness: 0.7, roughness: 0.4 });
  for (let i = 0; i < 70; i++) {
    const m = new THREE.Mesh(new THREE.SphereGeometry(0.16, 6, 4), rivetMat);
    rivets.push({ m, a: rnd() * Math.PI * 2, y: 1 + rnd() * 13, v: 14 + rnd() * 18, delay: rnd() * 0.5 });
    scene.add(m);
  }

  // ---------------- melaço ----------------
  const molMat = new THREE.MeshPhysicalMaterial({ color: "#6a2a05", roughness: 0.16, metalness: 0.0, clearcoat: 0.7, clearcoatRoughness: 0.04, envMapIntensity: 0.3, emissive: "#2e0e00", specularColor: C("#ffc070"), specularIntensity: 1 });
  const NX = 44, NZ = 320, WZ0 = -190, WZ1 = 30;
  const wGeo = new THREE.PlaneGeometry(STREET_HALF * 2 + 6, WZ1 - WZ0, NX, NZ);
  wGeo.rotateX(-Math.PI / 2);
  wGeo.translate(0, 0, (WZ0 + WZ1) / 2);
  const wave = new THREE.Mesh(wGeo, molMat);
  wave.castShadow = true; wave.receiveShadow = true;
  scene.add(wave);
  const base = wGeo.attributes.position.array.slice();
  const eruption = new THREE.Mesh(new THREE.CylinderGeometry(1, 1.15, 1, 48, 6), molMat);
  scene.add(eruption);

  function setWave({ zf, crest, sheet, cold = 0, time = 0 }) {
    const pos = wGeo.attributes.position.array;
    for (let i = 0; i < pos.length; i += 3) {
      const x = base[i], z = base[i + 2];
      const d = zf - z;
      let h;
      if (z > zf + 3 || z < TANK.z - TANK.r) h = -0.8;
      else {
        const face = smooth(-2.2, 3.2, d);
        const curl = Math.exp(-Math.pow((d - 1.6) / 1.6, 2)) * 0.12 * crest; // crista arredondada
        const crestShape = crest * (0.4 + 0.6 * Math.exp(-Math.max(0, d) / 24)) * (0.88 + 0.12 * Math.cos(x * 0.42 + 1.3));
        h = Math.max(sheet, crestShape) * face + curl * face;
        const live = 1 - cold;
        h += live * 0.28 * Math.sin(x * 1.05 + z * 0.5 - time * 5.5) * face;
        h += live * 0.14 * Math.sin(x * 2.4 - z * 1.25 + time * 3.3) * face;
        h += live * 0.06 * Math.sin(x * 5.1 + z * 3.3 - time * 8) * face;
        h += Math.max(0, Math.abs(x) - STREET_HALF + 1) * 0.35 * face;
      }
      pos[i + 1] = h;
    }
    wGeo.attributes.position.needsUpdate = true;
    wGeo.computeVertexNormals();
    molMat.roughness = lerp(0.1, 0.62, cold);
    molMat.clearcoat = lerp(1, 0.15, cold);
    molMat.color.copy(C("#6a2a05").lerp(C("#2e1406"), cold));
    molMat.emissive.copy(C("#2e0e00").lerp(C("#0c0400"), cold));
    wave.visible = crest > 0 || sheet > 0;
  }

  // ---------------- caminhão 1919 ----------------
  const truck = new THREE.Group();
  const truckRed = new THREE.MeshStandardMaterial({ color: "#7d1f17", roughness: 0.6, metalness: 0.2 });
  const black = new THREE.MeshStandardMaterial({ color: "#151515", roughness: 0.7 });
  const cab = new THREE.Mesh(new THREE.BoxGeometry(2, 1.8, 1.8), truckRed); cab.position.set(0, 1.6, 1.6);
  const hood = new THREE.Mesh(new THREE.BoxGeometry(1.6, 1, 1.4), truckRed); hood.position.set(0, 1.2, 3.1);
  const bed = new THREE.Mesh(new THREE.BoxGeometry(2.2, 0.5, 3.6), new THREE.MeshStandardMaterial({ color: "#5a4030", roughness: 0.9 })); bed.position.set(0, 1.0, -1);
  truck.add(cab, hood, bed);
  for (const [x, z] of [[-1.1, 2.8], [1.1, 2.8], [-1.1, -1.8], [1.1, -1.8]]) {
    const w = new THREE.Mesh(new THREE.CylinderGeometry(0.55, 0.55, 0.3, 16), black); w.rotation.z = Math.PI / 2; w.position.set(x, 0.55, z); truck.add(w);
  }
  truck.traverse((o) => { if (o.isMesh) o.castShadow = true; });
  scene.add(truck);

  // ---------------- pessoa ----------------
  const person = new THREE.Group();
  const coat = new THREE.MeshStandardMaterial({ color: "#26354d", roughness: 0.8 });
  const skin = new THREE.MeshStandardMaterial({ color: "#d9a37b", roughness: 0.7 });
  const dark = new THREE.MeshStandardMaterial({ color: "#2b2420", roughness: 0.9 });
  const legL = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.1, 0.85, 8), dark); legL.position.set(-0.13, 0.43, 0);
  const legR = legL.clone(); legR.position.x = 0.13;
  const torso = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.32, 0.8, 12), coat); torso.position.y = 1.24;
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.13, 16, 12), skin); head.position.y = 1.76;
  const hat = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.17, 0.15, 16), dark); hat.position.y = 1.9;
  const brim = new THREE.Mesh(new THREE.CylinderGeometry(0.27, 0.27, 0.02, 18), dark); brim.position.y = 1.83;
  const armL = new THREE.Group(), armR = new THREE.Group();
  const armGeo = new THREE.CylinderGeometry(0.075, 0.065, 0.64, 8); armGeo.translate(0, -0.32, 0);
  armL.add(new THREE.Mesh(armGeo, coat)); armR.add(new THREE.Mesh(armGeo, coat));
  armL.position.set(-0.31, 1.58, 0); armR.position.set(0.31, 1.58, 0);
  person.add(legL, legR, torso, head, hat, brim, armL, armR);
  person.traverse((o) => { if (o.isMesh) o.castShadow = true; });
  scene.add(person);

  // ---------------- neve ----------------
  const NS = 2200;
  const snowGeo = new THREE.BufferGeometry();
  const snowBase = new Float32Array(NS * 3);
  for (let i = 0; i < NS; i++) { snowBase[i * 3] = (rnd() - 0.5) * 70; snowBase[i * 3 + 1] = rnd() * 45; snowBase[i * 3 + 2] = 40 - rnd() * 240; }
  snowGeo.setAttribute("position", new THREE.BufferAttribute(snowBase.slice(), 3));
  const snow = new THREE.Points(snowGeo, new THREE.PointsMaterial({ color: "#ffffff", size: 0.16, transparent: true, opacity: 0.9, depthWrite: false }));
  scene.add(snow);
  function setSnow(t, amount) {
    const a = snowGeo.attributes.position.array;
    for (let i = 0; i < NS; i++) {
      a[i * 3 + 1] = (((snowBase[i * 3 + 1] - t * 1.5) % 45) + 45) % 45;
      a[i * 3] = snowBase[i * 3] + Math.sin(t * 0.7 + i) * 0.6;
    }
    snowGeo.attributes.position.needsUpdate = true;
    snow.material.opacity = 0.9 * amount;
    snow.visible = amount > 0.02;
  }

  // ---------------- estado ----------------
  function reset() {
    for (const p of panels) { p.pivot.rotation.set(0, 0, 0); p.pivot.position.set(TANK.x, 0, TANK.z); }
    tankRoof.position.set(TANK.x, TANK.h + 1.5, TANK.z); tankRoof.rotation.set(0, 0, 0);
    for (const r of rings) r.visible = true;
    eruption.visible = false;
    for (const d of drips) d.m.visible = false;
    for (const r of rivets) r.m.visible = false;
    for (const r of railSegs) { r.seg.rotation.set(0, 0, 0); r.seg.position.y = 0; }
    for (const b of buildings) { b.grp.rotation.x = 0; b.grp.rotation.z = 0; b.grp.position.y = 0; }
    person.visible = false; person.rotation.set(0, 0, 0);
    armL.rotation.set(0, 0, 0); armR.rotation.set(0, 0, 0);
    truck.visible = false; truck.rotation.set(0, 0, 0);
  }
  function leak(t) {
    for (const d of drips) {
      d.m.visible = true;
      const y = d.y0 - (((t * d.sp + d.ph) % 4) / 4) * d.y0;
      d.m.position.set(TANK.x + Math.cos(d.a) * (TANK.r + 0.08), Math.max(0.2, y), TANK.z + Math.sin(d.a) * (TANK.r + 0.08));
      d.m.scale.y = 1 + ((t * d.sp + d.ph) % 4) * 0.4;
    }
  }
  function burst(k, tk = k) {
    if (k <= 0) return;
    for (const p of panels) {
      const dx = Math.cos(p.ang), dz = Math.sin(p.ang);
      const fall = ease(k) * (1.25 + 0.3 * p.spin);
      p.pivot.position.set(TANK.x + dx * k * 7, 0, TANK.z + dz * k * 7);
      p.pivot.rotation.set(dz * fall, p.spin * k * 0.6, -dx * fall);
    }
    for (const r of rings) r.visible = false;
    tankRoof.position.y = TANK.h + 1.5 + ease(k) * 8 - k * k * 16;
    tankRoof.rotation.z = k * 1.3;
    eruption.visible = true;
    const r = TANK.r * (0.92 + ease(k) * 1.8), hh = TANK.h * (1 - 0.8 * ease(k)) + 0.2;
    eruption.scale.set(r, hh, r);
    eruption.position.set(TANK.x, hh / 2, TANK.z);
    for (const rv of rivets) {
      const tt = Math.max(0, tk * 1.4 - rv.delay);
      rv.m.visible = tt > 0 && tt < 1.6;
      const dist = TANK.r + rv.v * tt;
      rv.m.position.set(TANK.x + Math.cos(rv.a) * dist, rv.y + 6 * tt - 9.8 * tt * tt, TANK.z + Math.sin(rv.a) * dist);
    }
  }
  function bendRail(zc, k) {
    for (const r of railSegs) {
      const w = Math.exp(-Math.pow((r.z - zc) / 14, 2));
      r.seg.rotation.z = -0.6 * k * w; r.seg.rotation.x = 0.2 * k * w; r.seg.position.y = -1.8 * k * w;
    }
  }
  function collapse(zc, k) {
    for (const b of buildings) {
      if (b.side !== -1 || Math.abs(b.z - zc) > 9) continue;
      b.grp.rotation.x = 0.3 * ease(k);
      b.grp.position.y = -b.hgt * 0.4 * ease(k);
    }
  }
  function mood(name, { light = 1, cold = 0, fogNear = 80, fogFar = 420, sunPos = [-60, 80, 40], k = 1, from = null } = {}) {
    if (from) {
      const a = PALETTES[from], b = PALETTES[name];
      paintSky(...a.map((c, i) => `#${C(c).lerp(C(b[i]), k).getHexString()}`));
    } else paintSky(...PALETTES[name]);
    scene.environment = envFor(k < 0.5 && from ? from : name);
    paintSky(...(from ? PALETTES[from].map((c, i) => `#${C(c).lerp(C(PALETTES[name][i]), k).getHexString()}`) : PALETTES[name]));
    const hz = C((from ? C(PALETTES[from][2]).lerp(C(PALETTES[name][2]), k) : C(PALETTES[name][2])));
    scene.fog.color.copy(hz);
    scene.fog.near = fogNear; scene.fog.far = fogFar;
    sun.intensity = 3.2 * light; hemi.intensity = 0.9 * light; fill.intensity = 0.6 * light;
    sun.color.copy(C("#ffe9c4").lerp(C("#b8d0ff"), cold));
    sun.position.set(...sunPos);
    sunDisc.position.set(sunPos[0] * 7, sunPos[1] * 5, sunPos[2] * 7 - 300);
    sunDisc.lookAt(camera.position);
    sunDisc.material.opacity = 0.9 * light * (1 - cold);
  }
  let shake = 0;
  const look = (px, py, pz, tx, ty, tz, t = 0) => {
    const sx = shake ? Math.sin(t * 61) * shake : 0, sy = shake ? Math.cos(t * 47) * shake : 0;
    camera.position.set(px + sx, py + sy, pz);
    camera.lookAt(tx, ty, tz);
    dome.position.copy(camera.position);
  };

  const depthMat = new THREE.ShaderMaterial({
    uniforms: { perto: { value: 1.5 }, longe: { value: 140 } },
    vertexShader: "varying float vz; void main(){ vec4 mv = modelViewMatrix * vec4(position,1.0); vz = -mv.z; gl_Position = projectionMatrix * mv; }",
    fragmentShader: "uniform float perto; uniform float longe; varying float vz; void main(){ float k = clamp((log(vz) - log(perto)) / (log(longe) - log(perto)), 0.0, 1.0); gl_FragColor = vec4(vec3(1.0 - k), 1.0); }",
  });
  const SHOTS = [
    // 0 "Imagina ser atropelado por uma onda de melaço": onda gigante chegando na pessoa
    (sp, d) => {
      const k = sp / d;
      const zf = lerp(-9, -3.2, ease(k));
      burst(1, 9);
      setWave({ zf, crest: 10, sheet: 1.8, time: sp + 3 });
      person.visible = true; person.position.set(-0.4, 0.3, 0.6); person.rotation.y = Math.PI;
      armL.rotation.z = 0.5 + k * 1.5; armR.rotation.z = -0.5 - k * 1.5;
      mood("dia");
      setSnow(sp, 0.5);
      look(-1.4, 0.9, 5.2 - k * 0.5, 0.2, 5.4, -8, sp);
    },
    // 1 "Isso aconteceu de verdade. Boston, 1919": plano aéreo, tudo calmo
    (sp, d) => {
      const k = sp / d;
      setWave({ zf: -999, crest: 0, sheet: 0 });
      leak(sp);
      mood("dia");
      setSnow(sp, 0.6);
      const a = -0.5 + k * 0.3;
      look(Math.sin(a) * 12, 46 - k * 6, 40 - k * 10, -2, 0, -150, sp);
    },
    // 2 "No meio da cidade tinha um tanque gigante": rua até o tanque
    (sp, d) => {
      const k = sp / d;
      setWave({ zf: -999, crest: 0, sheet: 0 });
      leak(sp);
      truck.visible = true; truck.position.set(-4, 0.15, -120); truck.rotation.y = 0.1;
      mood("dia");
      setSnow(sp, 0.6);
      look(-3, 2.2, -78 - k * 14, TANK.x, 9, TANK.z, sp);
    },
    // 3 "Vazava tanto que pintaram de marrom": close no casco escorrendo
    (sp, d) => {
      const k = sp / d;
      setWave({ zf: -999, crest: 0, sheet: 0 });
      leak(sp * 1.5);
      mood("dia");
      setSnow(sp, 0.4);
      const a = Math.PI * 0.25;
      const cx = TANK.x + Math.cos(a) * (TANK.r + 7), cz = TANK.z + Math.sin(a) * (TANK.r + 7);
      look(cx + 2, 3 + k * 5, cz, TANK.x + Math.cos(a) * TANK.r, 5 + k * 5, TANK.z + Math.sin(a) * TANK.r, sp);
    },
    // 4 "os rebites estouraram como tiros": tanque estoura, câmera treme
    (sp, d) => {
      const k = clamp(sp / d);
      shake = 0.35 * (1 - k);
      burst(clamp(k * 1.4), k);
      setWave({ zf: TANK.z + TANK.r + k * 26, crest: 9.5, sheet: 2.2, time: sp });
      mood("dia");
      setSnow(sp, 0.4);
      look(-7 + k * 2, 9 + k * 4, -118 + k * 4, TANK.x, 8, TANK.z, sp);
      shake = 0;
    },
    // 5 "Uma onda de quase 8 m desceu a rua a 56 km/h": câmera correndo junto
    (sp, d) => {
      burst(1, 9);
      const zf = -128 + sp * 15.5;
      setWave({ zf, crest: 7.2, sheet: 2.2, time: 6 + sp });
      truck.visible = true; truck.position.set(-4, 0.15, -95); truck.rotation.y = 0.1;
      if (zf > -98) { const q = clamp((zf + 98) / 20); truck.position.set(-4 + q * 3, 0.15 + q * 6, -95 + q * 14); truck.rotation.set(q * 1.4, 0.1, q * 0.8); }
      mood("dia");
      setSnow(6 + sp, 0.4);
      look(-6, 4.5, zf + 16, 1, 3.6, zf - 6, sp);
    },
    // 6 "Arrancou prédios do chão e jogou um caminhão no mar"
    (sp, d) => {
      const k = clamp(sp / d);
      burst(1, 9);
      setWave({ zf: -40 + sp * 8, crest: 5.4, sheet: 2.4, time: 9 + sp });
      bendRail(-70, ease(k * 1.3));
      collapse(-74, k);
      truck.visible = true; truck.position.set(lerp(2, 6, k), 4 + 3 * Math.sin(k * 3), lerp(-60, -48, k)); truck.rotation.set(1.4 + k * 2.4, 0.4, 0.8 + k * 1.2);
      mood("dia");
      setSnow(9 + sp, 0.4);
      look(-5, 25 - k * 2, -30 - k * 4, 1, 3, -68, sp);
    },
    // 7 "Mas o pior veio depois: com o frio, endureceu como cola"
    (sp, d) => {
      const k = clamp(sp / d);
      burst(1, 9); bendRail(-70, 1); collapse(-74, 1);
      setWave({ zf: 10, crest: lerp(3, 1.6, k), sheet: lerp(2.2, 1.3, k), cold: ease(k), time: 12 });
      mood("frio", { from: "dia", k: ease(k), cold: k, light: lerp(1, 0.75, k), fogNear: lerp(80, 30, k), fogFar: lerp(420, 180, k) });
      setSnow(12 + sp, lerp(0.4, 1, k));
      look(0, 16 - k * 3, 6 - k * 3, 0, 0, -38, sp);
    },
    // 8 "Quem caiu não conseguiu sair. 21 pessoas morreram."
    (sp, d) => {
      const k = clamp(sp / d);
      burst(1, 9); bendRail(-70, 1); collapse(-74, 1);
      setWave({ zf: 10, crest: 1.3, sheet: 1.05, cold: 1, time: 12 });
      person.visible = true; person.position.set(0.3, -0.2 - k * 0.35, -1.5); person.rotation.set(0.12, -0.4, 0);
      armL.rotation.z = 2.6 + Math.sin(sp * 7) * 0.25 * (1 - k); armR.rotation.z = -2.4 - Math.sin(sp * 6 + 1) * 0.3 * (1 - k);
      const dk = smooth(0.45, 0.9, k);
      mood("luto", { from: "frio", k: dk, cold: 1, light: lerp(0.75, 0.3, dk), fogNear: 25, fogFar: 160 });
      setSnow(15 + sp, 1);
      look(2.6 + dk * 2, 1.7 + dk * 6, 2.6 + dk * 4, 0.3, 0.9, -1.5, sp);
    },
    // 9 "E por décadas, nos dias quentes, o bairro ainda cheirava a melaço"
    (sp, d) => {
      const k = clamp(sp / d);
      burst(1, 9); bendRail(-70, 1); collapse(-74, 1);
      setWave({ zf: 10, crest: 0.4, sheet: lerp(0.5, 0.18, k), cold: 1, time: 12 });
      const cyc = (Math.sin(sp * 5 - 1.5) + 1) / 2;
      mood("verao", { from: "luto", k: cyc, light: lerp(0.35, 1.1, cyc), sunPos: [-60 + sp * 30, 80, 40] });
      setSnow(20, 0);
      look(-4, 34 + k * 12, 30 + k * 8, -2, 0, -110, sp);
    },
    // 10 fecho: entardecer
    (sp, d) => {
      const k = clamp(sp / d);
      burst(1, 9); bendRail(-70, 1); collapse(-74, 1);
      setWave({ zf: 10, crest: 0.3, sheet: 0.18, cold: 1, time: 12 });
      mood("entardecer", { light: 0.85, sunPos: [70, 25, -120] });
      setSnow(23, 0);
      look(2, 48 + k * 6, 44, -2, 0, -150, sp);
    },
  ];

  return {
    render(t, i, shot, sp, opts = {}) {
      reset();
      const d = Math.max(0.3, shot.fim - shot.ini);
      (SHOTS[i] || SHOTS[SHOTS.length - 1])(sp, d);
      if (opts.passe === "profundidade") {
        // mapa de profundidade para a IA (perto = claro, longe = escuro), sem céu, neve nem névoa
        const bg = scene.background, fog = scene.fog;
        scene.background = C("#000000"); scene.fog = null; dome.visible = false; snow.visible = false;
        scene.overrideMaterial = depthMat;
        renderer.render(scene, camera);
        scene.overrideMaterial = null; scene.background = bg; scene.fog = fog; dome.visible = true; snow.visible = true;
      } else renderer.render(scene, camera);
    },
  };
}
