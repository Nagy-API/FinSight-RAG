import { NAMES, TEXT } from './copy.js';
import { drawFin, tuneFin, wakeFin } from './fin.js';

const $ = id => document.getElementById(id), root = document.body.classList;
const { atlas, examples } = await (await fetch('site.json')).json();
const calm = matchMedia('(prefers-reduced-motion: reduce)'), esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), mix = (a, b, t) => a + (b - a) * t, ease = t => t < .5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2, out = t => 1 - (1 - t) ** 4;
let seed = 7; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647;
const saved = examples.map(({ q, events: [found, answer] }) => ({ q, ...found, ...answer }));

// idle, waking (no reply yet), hunting (pages known), found, lost
let state = 'idle', lang = (localStorage.getItem('lang') || navigator.language).startsWith('ar') ? 'ar' : 'en';
let now = null, group = [], cited = [], active = -1, sorting = '';   // the current answer, its pages, its cited sources, the number in the lamp
const t = () => TEXT[lang], rtl = () => lang === 'ar', dir = () => rtl() ? 1 : -1;   // Fin looks toward the text
const name = k => NAMES[k][rtl() ? 1 : 0], label = s => t().pageOf(name(s.ticker), s.page);
const companies = () => now.tickers.length > 3 ? t().all : now.tickers.map(name).join(t().and);
const use = answer => { now = answer; group = answer.order.merged; cited = answer.cited.map(i => answer.sources[i]); };

/* ================= The sea ================= */
const cv = $('sea'), c = cv.getContext('2d'), dark = document.createElement('canvas'), dc = dark.getContext('2d');
let W = 0, H = 0, D = 1, time = 0, clock = 0, lastY = 0, placed = false, queue = [], bubbles = [], dawn = 0, stirred = 0;
const sheet = new Image(); sheet.src = 'atlas.webp'; const PW = 170, PH = 220;
const pages = atlas.keys.map((key, i) => ({ key, i, x: 0, y: 0, vx: 0, vy: 0, s: .4, r: 0, a: 1, z: .55 + rnd() * .55, ph: rnd() * 6.28, home: [0, 0], glow: 0, lit: false }));
const stage = { on: false, img: null, key: '', x: 0, y: 0, k: .2, r: 0, a: 0 };            // the open page
const strip = { on: false, key: '', row: null, pull: 0, mark: 0, pan: 0 };                  // the line pulled out of it
const fin = { x: 0, y: 0, vx: 0, vy: 0, face: -1, tilt: 0, s: 1, lamp: 0, lampTo: 1, lid: 1, lidTo: 0, gape: 0, gapeTo: .06, gv: 0, sad: 0, spin: 0, bulb: [70, -80], bv: [0, 0], blink: 2, goal: null, held: false, wag: 0, beat: 0 };
const pointer = { x: 0, y: 0, at: -99 }, seen = () => time - pointer.at < 5;
const motes = Array.from({ length: 80 }, () => ({ x: rnd(), y: rnd(), r: .6 + rnd() * 1.9, v: .006 + rnd() * .016, p: rnd() * 6 }));
const stacked = matchMedia('(max-width: 599px), (max-aspect-ratio: 1/1)'), narrow = () => stacked.matches, slid = () => narrow() ? scrollY : 0;   // beside the text, the sea stays put while the text scrolls
const asleep = () => state === 'idle' && time - stirred > 24;

function resize() {   // the canvas is 100lvh tall, so a phone's address bar does not change it
  W = cv.clientWidth; H = cv.clientHeight; if (!W || !H) return; D = Math.min(devicePixelRatio || 1, 2); cv.width = W * D; cv.height = H * D; dark.width = Math.ceil(W / 3); dark.height = Math.ceil(H / 3); lastY = slid(); scatter();
  if (!placed) { placed = true; pages.forEach(p => { [p.x, p.y] = p.home; }); fin.s = finSize(); const g = finGoal(); fin.x = g.x + dir() * -60; fin.y = g.y + 40; fin.face = dir(); }
}
function region() {   // the part of the window that belongs to Fin
  if (!narrow()) return { x: rtl() ? 0 : W * .5, y: 0, w: W * .5, h: H };
  if (state !== 'idle') return { x: 0, y: 56, w: W, h: $('head').getBoundingClientRect().top + scrollY - 66 };
  const top = $('form').getBoundingClientRect().bottom + scrollY; return { x: 0, y: top, w: W, h: $('examples').getBoundingClientRect().top + scrollY - top };
}
function finSize() {
  if (narrow()) { const h = region().h, k = W / 390; return ({ hunting: Math.min(k, h / 260), found: Math.min(1.05 * k, h / 240) })[state] || Math.min(1.75 * k, h / 168); }
  return clamp(Math.min(W / 1440, H / 860), .4, 1.9) * { idle: 3.2, waking: 2.8, hunting: 1.75, found: 2.15, lost: 3 }[state];
}
function scatter() {   // pages drift everywhere except behind the text
  const box = $('main').getBoundingClientRect(), g = region(), spots = []; if (!W || !H) return; seed = 11;
  const bad = (x, y) => narrow() ? y > g.y + g.h - 10 && y < H + 60 || y < g.y + 30 : x > box.left - 40 && x < box.right + 30;
  for (const p of pages) {
    let best = null, far = -1;
    for (let k = 0; k < 24; k++) { const x = rnd() * (W + 80) - 40, y = 40 + rnd() * (narrow() ? H : H - 20); if (bad(x, y)) continue; const d = Math.min(...spots.map(s => Math.hypot(s[0] - x, s[1] - y)), 999); if (d > far) { far = d; best = [x, y]; } }
    p.home = best || [rtl() ? -60 : W + 60, rnd() * H]; spots.push(p.home);
  }
}
const spring = (o, k, v, goal, stiff, damp, dt) => { o[v] += ((goal - o[k]) * stiff - o[v] * damp) * dt; o[k] += o[v] * dt; };

function aimPages(dt) {
  const g = region(), order = sorting ? now.order[sorting] : group, n = order.length, cols = (narrow() ? 5 : 4) + (n > 13 ? 2 : 0) + (n > 24 ? 1 : 0), rows = Math.ceil(n / cols);
  const cw = g.w / (cols + .3), size = Math.min(cw * .8 / PW, (g.h - (narrow() ? 20 : 130)) / rows / PH * .88), rush = 1 - Math.exp(-dt * 6);
  for (const p of pages) {
    let x = p.home[0] + Math.sin(time * .22 + p.ph) * 16, y = p.home[1] + Math.sin(time * .5 + p.ph) * 10 - slid(), s = .62 * p.z * (narrow() ? .6 : 1.05), r = Math.sin(time * .35 + p.ph) * .16, a = 1, k = 9;
    const place = now ? order.indexOf(p.key) : -1;
    if (state === 'hunting') {
      if (place < 0) { a = .16; s *= .8; }
      else { const row = Math.floor(place / cols), inRow = Math.min(cols, n - row * cols); x = g.x + g.w / 2 + (place % cols - (inRow - 1) / 2) * cw * (rtl() ? -1 : 1); y = g.y + (narrow() ? 14 : 96) + (row + .5) * PH * size * 1.13 + Math.sin(time * 1.1 + place) * 3 - slid(); s = size; r *= .22; k = 34; }
    } else if (state === 'found') { a = p.key === stage.key ? 0 : .3; } else if (state === 'lost') a = .5;
    const free = state === 'idle' || state === 'waking' || state === 'lost', dx = p.x - fin.x, dy = p.y - fin.y, d = Math.hypot(dx, dy) || 1, push = free ? Math.max(0, 1 - d / (95 * fin.s)) * 1500 : 0;
    p.vx += ((x - p.x) * k - p.vx * 1.64 * Math.sqrt(k) + dx / d * push) * dt; p.vy += ((y - p.y) * k - p.vy * 1.64 * Math.sqrt(k) + dy / d * push) * dt; p.x += p.vx * dt; p.y += p.vy * dt;
    p.s = mix(p.s, s, rush); p.r = mix(p.r, r + clamp(p.vx / 1600, -.3, .3), rush); p.a = mix(p.a, a, rush); p.glow = mix(p.glow, p.lit ? 1 : 0, rush);
  }
}

/* ---------- The open page and its line ---------- */
const spot = () => now?.figures[active]?.at;
function pageAim() {
  const g = region(), k = narrow() ? W / 560 : clamp(g.w * .92 / 612, .4, 1.8), w = 612 * k, fy = spot()?.row[1] ?? 60, top = g.y + (narrow() ? 6 : Math.min(78, H * .1));
  return { x: g.x + (g.w - w) / 2, y: (top + fy * k > g.y + g.h * .6 ? g.y + g.h * .45 - fy * k : top) - slid(), k };
}
const onPage = (px, py) => { const w = 306 * stage.k, h = 396 * stage.k, x = px * stage.k - w, y = py * stage.k - h, a = Math.cos(stage.r), b = Math.sin(stage.r); return [stage.x + w + x * a - y * b, stage.y + h + x * b + y * a]; };
function stripBox() {   // which part of the page the strip shows, and where it hangs
  const [x0, y0, x1, y1] = strip.row, [a, , b] = spot()?.rect || strip.row, g = region(), wide = x1 - x0 + 24, w = W < 600 ? Math.min(wide, 270) : wide;
  const left = clamp((a + b) / 2 - w * .56, x0 - 12, x1 + 12 - w), from = mix(x0 - 12, left, ease(strip.pan)), k = Math.min((g.w - (narrow() ? 20 : 44)) / w, 2);
  return { x: from, y: y0 - 7, w, h: y1 - y0 + 14, k, cx: g.x + g.w / 2, cy: g.y + g.h * (narrow() ? .3 : .33) - slid() };
}
function onStrip(px, py) {
  const b = stripBox(), u = out(strip.pull), k = mix(stage.k, b.k, u), mx = b.x + b.w / 2, my = b.y + b.h / 2, [sx, sy] = onPage(mx, my), dx = (px - mx) * k;
  const wave = Math.sin(dx * .009 + time * 2.1) * (3.5 + Math.sin(Math.min(1, strip.pull) * Math.PI) * 30) * u;
  return [mix(sx, b.cx, u) + dx, mix(sy, b.cy, u) + (py - my) * k + wave + dx * .02 * u * dir()];
}
function moveStage(dt) {
  if (!stage.on) { stage.a = mix(stage.a, 0, 1 - Math.exp(-dt * 9)); return; }
  const q = pageAim(), m = 1 - Math.exp(-dt * 5.5); stage.x = mix(stage.x, q.x, m); stage.y = mix(stage.y, q.y, m); stage.k = mix(stage.k, q.k, m); stage.r = mix(stage.r, .012 * -dir(), m); stage.a = mix(stage.a, 1, 1 - Math.exp(-dt * 8));
  if (strip.on && stage.img.naturalWidth) {   // he waits for the page to arrive
    if (!strip.pull) { snap(); fin.vy += 260; } strip.pull = Math.min(1, strip.pull + dt / .85); strip.mark = Math.min(1, strip.mark + dt / .3); if (strip.pull > .6) strip.pan = Math.min(1, strip.pan + dt / .7); }
}

/* ---------- Fin ---------- */
function finGoal() {   // where his body goes, and which way he looks
  const g = region(), cx = g.x + g.w / 2, s = fin.s, d = dir(), rest = [78, -78];
  if (state === 'found') {
    let lamp = null;
    if (strip.on && spot()) { const [a, , b, e] = spot().rect; lamp = onStrip((a + b) / 2, e + 7); lamp[1] += 13 * s; } else if (strip.on) { const b = stripBox(); lamp = onStrip(b.x + b.w * .5, b.y + b.h); lamp[1] += 13 * s; } else lamp = onPage(306, 150);
    lamp[0] = clamp(lamp[0], g.x + 40, g.x + g.w - 40);
    const side = lamp[0] - g.x < g.w * .5 ? 1 : -1;   // stay inside his half of the window
    return { x: lamp[0] + 70 * s * side, y: lamp[1] + 74 * s, face: -side, k: 26, lamp };
  }
  if (state === 'hunting' && fin.goal) { const p = fin.goal, side = p.x < cx ? 1 : -1; return { x: p.x + rest[0] * s * side, y: p.y + 60 * s, face: -side, k: 34, lamp: [p.x, p.y] }; }
  if (state === 'hunting') return { x: cx + Math.sin(time * 1.4) * g.w * .2, y: g.y + g.h * .74 - slid(), face: Math.cos(time * 1.4) > 0 ? 1 : -1, k: 12 };
  if (state === 'waking') return { x: cx + Math.sin(time * 1.3) * g.w * .16, y: g.y + g.h * (.56 + Math.sin(time * 2.1) * .06) - slid(), face: Math.cos(time * 1.3) > 0 ? 1 : -1, k: 12 };
  const y = (narrow() ? g.y + g.h / 2 + 20 * s : g.h * .57) + Math.sin(time * .8) * 7 - slid(), x = cx + g.w * (narrow() ? .05 : .02) * -d + Math.sin(time * .35) * g.w * .015;
  const reach = state === 'idle' && (seen() || fin.held) && !asleep() ? [pointer.x, pointer.y] : null;
  return { x, y, face: reach && (reach[0] - x) * d < -60 * s ? -d : d, k: 10, lamp: reach };
}
function moveFin(dt) {
  const g = finGoal(), soft = 1 - Math.exp(-dt * 7), sleepy = asleep();
  fin.s = mix(fin.s, finSize(), 1 - Math.exp(-dt * 4.5)); spring(fin, 'x', 'vx', g.x, g.k, 2 * Math.sqrt(g.k), dt); spring(fin, 'y', 'vy', g.y, g.k, 2 * Math.sqrt(g.k), dt);
  fin.face = mix(fin.face, g.face, 1 - Math.exp(-dt * 5.5)); const speed = clamp(Math.hypot(fin.vx, fin.vy) / 700);
  fin.beat += dt * (sleepy ? 1.2 : 2.6 + speed * 13); fin.wag = Math.sin(fin.beat) * (.32 + speed * .5);
  fin.tilt = mix(fin.tilt, clamp(fin.vy / 1100, -.32, .32) * Math.sign(fin.face || 1) + Math.sin(time * .9) * .025, soft); if (fin.spin > 0) fin.spin = Math.max(0, fin.spin - dt * 1.5);
  dawn = Math.min(1, dawn + dt / 1.5); const flicker = dawn < 1 ? [0, .8, .1, .1, 1, .3, 1, 1][Math.floor(dawn * 8)] : 1;
  fin.lamp = mix(fin.lamp, (sleepy ? .3 + Math.sin(time * 1.4) * .08 : fin.lampTo) * flicker, 1 - Math.exp(-dt * (dawn < 1 ? 30 : 5)));
  fin.lid = mix(fin.lid, dawn < .7 ? 1 : sleepy ? .95 : fin.lidTo, 1 - Math.exp(-dt * (sleepy ? 1.5 : 8))); fin.sad = state === 'lost' ? 1 : 0;
  spring(fin, 'gape', 'gv', fin.gapeTo + (sleepy ? .1 + Math.sin(time * 1.4) * .06 : 0), 260, 17, dt);
  fin.blink -= dt; if (fin.blink < -.12) fin.blink = 2 + Math.random() * 3;
  // The lamp hangs in front of him and lags behind. It reaches for the pointer, or follows the hand that holds it.
  let to = [78 * fin.face - fin.vx * .03 / fin.s * 2, -80 + Math.sin(time * 1.6) * 3];
  if (g.lamp) { const far = fin.held ? 175 : 132, a = -fin.tilt, dx = (g.lamp[0] - fin.x) / fin.s, dy = (g.lamp[1] - fin.y) / fin.s, v = [dx * Math.cos(a) - dy * Math.sin(a), dx * Math.sin(a) + dy * Math.cos(a)], m = Math.max(1, Math.hypot(...v) / far); to = [v[0] / m, v[1] / m]; if (!fin.held && to[1] > -52) { to[1] = -52; } }
  if (state === 'lost') to = [70 * fin.face, -34];
  for (const i of [0, 1]) { fin.bv[i] += ((to[i] - fin.bulb[i]) * (fin.held ? 420 : 95) - fin.bv[i] * (fin.held ? 34 : 9)) * dt; fin.bulb[i] += fin.bv[i] * dt; }
}
const lampAt = () => { const a = fin.tilt, [x, y] = fin.bulb; return [fin.x + (x * Math.cos(a) - y * Math.sin(a)) * fin.s, fin.y + (x * Math.sin(a) + y * Math.cos(a)) * fin.s]; };
const mouthAt = () => [fin.x + 44 * fin.face * fin.s, fin.y + 10 * fin.s];
function puff(x, y, n) { for (let i = 0; i < n; i++) bubbles.push({ air: true, x: x + (Math.random() - .5) * 34, y, r: 2 + Math.random() * 7, v: 60 + Math.random() * 90, p: Math.random() * 6, life: 1.8 }); }
function snap() { fin.gape = .75; fin.gv = 0; puff(...mouthAt(), 9); }

function update(dt) {
  time += dt; clock += dt; const ds = slid() - lastY; lastY = slid();
  if (ds) { for (const p of pages) p.y -= ds; stage.y -= ds; fin.y -= ds; }
  while (queue.length && queue[0].at <= clock) queue.shift().fn();
  aimPages(dt); moveStage(dt); moveFin(dt);
  bubbles = bubbles.filter(b => { if (b.air) { b.y -= b.v * dt; b.x += Math.sin(time * 5 + b.p) * .5; b.life -= dt; return b.life > 0; } b.t += dt / b.time; if (b.t < 1) return true; b.done(); return false; });
}

/* ---------- Drawing ---------- */
function weed(x, h, n, color, sway) {
  c.strokeStyle = color; c.lineCap = 'round'; const base = H + 20 - slid() * .5;
  for (let i = 0; i < n; i++) { const o = x + i * 24 - n * 12, l = h * (.6 + (i * .37 % .4)), s = Math.sin(time * .7 + i + x) * sway; c.lineWidth = 15 - i % 3 * 3; c.beginPath(); c.moveTo(o, base); c.bezierCurveTo(o + 14, base - l * .35, o - 20 + s * .5, base - l * .7, o + s, base - l); c.stroke(); }
}
function drawStrip() {
  const b = stripBox(), img = stage.img; if (!img?.naturalWidth) return;
  const u = out(strip.pull), k = mix(stage.k, b.k, u), zoom = img.naturalWidth / 612, edge = [], n = 44, torn = (i, j) => (Math.sin(i * 12.9 + j * 78.2 + b.y) * 43758.5 % 1) * 2.6 * u;
  for (let i = 0; i <= n; i++) edge.push(onStrip(b.x + b.w * i / n, b.y - .5 + torn(i, 1) / k)); for (let i = n; i >= 0; i--) edge.push(onStrip(b.x + b.w * i / n, b.y + b.h + .5 + torn(i, 2) / k));
  const shape = () => { c.beginPath(); edge.forEach((p, i) => c[i ? 'lineTo' : 'moveTo'](...p)); c.closePath(); };
  c.save(); c.translate(0, 14 * u); c.fillStyle = `rgba(20,2,38,${.5 * u})`; shape(); c.fill(); c.restore();
  c.save(); shape(); c.fillStyle = '#fffdf4'; c.fill(); c.clip();
  for (let i = 0; i < n; i++) { const px = b.x + b.w * i / n, w = b.w / n, [x, y] = onStrip(px, b.y); c.drawImage(img, px * zoom, (b.y + 6) * zoom, w * zoom + 1, (b.h - 12) * zoom, x, y + 6 * k, w * k + 1, (b.h - 12) * k); }
  c.globalCompositeOperation = 'multiply'; const f = spot();
  if (f) { const [x0, y0, x1, y1] = f.rect, m = ease(strip.mark), q = [onStrip(x0 - 5, y0 - 3), onStrip(mix(x0 - 5, x1 + 5, m), y0 - 3), onStrip(mix(x0 - 5, x1 + 5, m), y1 + 3), onStrip(x0 - 5, y1 + 3)]; c.fillStyle = '#eaff3d'; c.beginPath(); q.forEach((p, i) => c[i ? 'lineTo' : 'moveTo'](...p)); c.fill(); }
  c.restore();
}
function render() {
  if (!W || !H) return;
  c.setTransform(D, 0, 0, D, 0, 0); const g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, '#5a1f86'); g.addColorStop(.6, '#3a1163'); g.addColorStop(1, '#260a47'); c.fillStyle = g; c.fillRect(0, 0, W, H);
  weed(W * .03, H * .3, 5, '#31104f', 30); weed(W * .96, H * .4, 6, '#31104f', 34); weed(W * .5, H * .14, 4, '#2c0d49', 16);
  for (const p of [...pages].sort((a, b) => a.z - b.z)) {
    if (p.a < .02 || p.y < -260 || p.y > H + 260) continue;
    const w = PW * p.s, h = PH * p.s, flat = state === 'hunting' && p.a > .5; c.save(); c.globalAlpha = p.a; c.translate(p.x, p.y); c.rotate(p.r); if (!flat) c.transform(Math.cos(time * .5 + p.ph) * .13 + .87, Math.sin(time * .5 + p.ph) * .05, 0, 1, 0, 0);
    if (p.glow > .04) { const b = 6 * p.glow; c.fillStyle = '#f3ff6b'; c.beginPath(); c.roundRect(-w / 2 - b, -h / 2 - b, w + b * 2, h + b * 2, 5); c.fill(); }
    if (!sheet.naturalWidth) { c.fillStyle = '#fff'; c.fillRect(-w / 2, -h / 2, w, h); } else c.drawImage(sheet, p.i % atlas.columns * PW, Math.floor(p.i / atlas.columns) * PH, PW, PH, -w / 2, -h / 2, w, h); c.restore();
  }
  if (stage.a > .02 && stage.img) {
    const w = 612 * stage.k, h = 792 * stage.k; c.save(); if (narrow()) { c.beginPath(); { const g = region(); c.rect(0, 0, W, g.y + g.h - scrollY); } c.clip(); }
    c.globalAlpha = stage.a; c.translate(stage.x + w / 2, stage.y + h / 2); c.rotate(stage.r); c.fillStyle = '#fff'; c.fillRect(-w / 2, -h / 2, w, h);
    if (stage.img.naturalWidth) c.drawImage(stage.img, -w / 2, -h / 2, w, h); else { const i = atlas.keys.indexOf(stage.key); c.drawImage(sheet, i % atlas.columns * PW, Math.floor(i / atlas.columns) * PH, PW, PH, -w / 2, -h / 2, w, h); }
    if (strip.on && strip.pull > .02) { const [x0, y0, x1, y1] = strip.row, k = stage.k; c.fillStyle = '#2c0d49'; c.fillRect(-w / 2 + (x0 - 12) * k, -h / 2 + (y0 - 3) * k, (x1 - x0 + 24) * k, (y1 - y0 + 6) * k); } c.restore();
  }
  // Darkness everywhere except around the lamp
  const [lx, ly] = lampAt(), found = state === 'found', R = (found ? .4 : narrow() ? .5 : .42) * Math.max(W * .75, H), pow = clamp(fin.lamp) * (1 + Math.sin(time * 9) * .012);
  dc.setTransform(1 / 3, 0, 0, 1 / 3, 0, 0); dc.globalCompositeOperation = 'source-over'; dc.clearRect(0, 0, W, H); dc.fillStyle = `rgba(22,4,42,${found ? .66 : .8})`; dc.fillRect(0, 0, W, H);
  dc.globalCompositeOperation = 'destination-out'; const hole = dc.createRadialGradient(lx, ly, 0, lx, ly, R); hole.addColorStop(0, `rgba(0,0,0,${pow})`); hole.addColorStop(.3, `rgba(0,0,0,${pow * .85})`); hole.addColorStop(1, 'rgba(0,0,0,0)'); dc.fillStyle = hole; dc.fillRect(0, 0, W, H);
  c.drawImage(dark, 0, 0, W, H);
  c.globalCompositeOperation = 'soft-light'; const warm = c.createRadialGradient(lx, ly, 0, lx, ly, R * .8); warm.addColorStop(0, `rgba(240,255,110,${.75 * pow})`); warm.addColorStop(1, 'rgba(240,255,110,0)'); c.fillStyle = warm; c.fillRect(0, 0, W, H); c.globalCompositeOperation = 'source-over';
  c.fillStyle = 'rgba(255,214,236,.5)'; for (const m of motes) { const y = ((m.y - time * m.v) % 1 + 1) % 1; c.beginPath(); c.arc(m.x * W + Math.sin(time * .6 + m.p) * 14, y * H, m.r, 0, 7); c.fill(); }
  if (scrollY < 110) { const top = c.createLinearGradient(0, 0, 0, 90); top.addColorStop(0, 'rgba(28,8,51,.92)'); top.addColorStop(.6, 'rgba(28,8,51,.7)'); top.addColorStop(1, 'rgba(28,8,51,0)'); c.fillStyle = top; c.fillRect(0, -scrollY, W, 90); }
  if (strip.on && strip.pull && stage.a > .3) drawStrip();
  const eyeTo = state === 'idle' && seen() ? [pointer.x, pointer.y] : state === 'idle' && document.activeElement === $('q') ? [$('form').getBoundingClientRect().left + 200, $('form').getBoundingClientRect().top] : [lx, ly];
  drawFin(c, { ...fin, time, pulse: state === 'hunting' || state === 'waking' ? 2.4 : 1, gape: clamp(fin.gape), lid: Math.max(fin.lid, fin.blink < 0 ? 1 : 0), tilt: fin.tilt + (fin.spin > 0 ? ease(1 - fin.spin) * 6.283 * Math.sign(fin.face) : 0), look: [eyeTo[0] - fin.x, eyeTo[1] - fin.y] });
  const size = 44 * fin.s, glow = c.createRadialGradient(lx, ly, 0, lx, ly, size); glow.addColorStop(0, `rgba(250,255,190,${.8 * pow})`); glow.addColorStop(.35, `rgba(243,255,107,${.28 * pow})`); glow.addColorStop(1, 'rgba(243,255,107,0)'); c.fillStyle = glow; c.beginPath(); c.arc(lx, ly, size, 0, 7); c.fill();
  for (const b of bubbles) {
    if (b.air) { c.strokeStyle = `rgba(255,226,240,${Math.min(.8, b.life)})`; c.lineWidth = 1.6; c.beginPath(); c.arc(b.x, b.y, b.r, 0, 7); c.stroke(); continue; }
    const r = b.el.getBoundingClientRect(), u = ease(b.t), [a, d] = b.from(), x = mix(a, r.left + r.width / 2, u), y = mix(d, r.top + r.height / 2, u) - Math.sin(u * Math.PI) * 80, z = 1 + Math.sin(b.t * 20) * .03;
    c.font = '650 17px Alexandria, sans-serif'; c.textAlign = 'center'; c.textBaseline = 'middle'; const w = (c.measureText(b.text).width + 30) * z, h = 38 * z; c.fillStyle = '#f3ff6b'; c.beginPath(); c.roundRect(x - w / 2, y - h / 2, w, h, 10); c.fill(); c.fillStyle = '#25093f'; c.fillText(b.text, x, y + 1); c.textBaseline = 'alphabetic';
  }
}

/* ================= Talking ================= */
const photos = {}, photo = key => photos[key] ??= Object.assign(new Image(), { src: `pages/${key}.webp`, onload: () => { if (calm.matches) settle(); } });
const after = (s, fn) => { queue.push({ at: clock + s, fn }); queue.sort((a, b) => a.at - b.at); };
let head = () => t().title, line = () => t().lead, request = null, pokes = 0;   // functions, so that they follow the language
function say(top, below) { if (top) head = top; if (below) line = below; const h = $('head'), text = head(); if (h.textContent !== text) { h.textContent = text; h.classList.remove('pop'); void h.offsetWidth; h.classList.add('pop'); } $('status').textContent = line(); }
function enter(next) { state = next; root.toggle('asked', next !== 'idle'); root.toggle('busy', next === 'waking' || next === 'hunting'); root.toggle('found', next === 'found'); root.toggle('lost', next === 'lost'); }
function drawText() {
  document.documentElement.lang = lang; document.documentElement.dir = rtl() ? 'rtl' : 'ltr'; document.querySelectorAll('[data-t]').forEach(e => { e.textContent = t()[e.dataset.t]; });
  $('lang').textContent = t().other; $('lang').lang = rtl() ? 'en' : 'ar'; $('q').placeholder = t().placeholder; say(); drawExamples();
  if (state === 'found' || state === 'lost') { queue = []; bubbles = []; drawAnswer(); figures().forEach(fill); if (figures().length) { if (active < 0) active = figures()[0]; pullLine(); } press(); }
}
function drawExamples() {   // questions in the visitor's language come first
  const language = q => /[\u0600-\u06ff]/.test(q) ? 'ar' : 'en', list = saved.map((a, i) => ({ q: a.q, i, of: language(a.q) })).filter(a => state === 'idle' || a.q !== $('q').value.trim());
  $('examples').innerHTML = [...list.filter(a => a.of === lang), ...list.filter(a => a.of !== lang)].map(a => `<button type="button" data-i="${a.i}" lang="${a.of}" dir="auto">${esc(a.q)}</button>`).join(''); $('examples').scrollLeft = 0;
}
const figures = () => now.figures.map((f, i) => f.at ? i : -1).filter(i => i >= 0);
function drawAnswer() {
  const figs = figures(), loose = now.figures.length - figs.length, note = text => `<p class="proof">${text}</p>`;
  const part = p => typeof p === 'string' ? esc(p) : now.figures[p].at ? `<button type="button" class="fig" dir="auto" data-f="${p}">${esc(now.figures[p].raw)}</button>` : `<span class="fig loose" dir="auto">${esc(now.figures[p].raw)}</span>`;
  const originals = [...new Map(cited.map(s => [s.ticker, s])).values()].filter(s => /^https:\/\//.test(s.url)).map(s => `<a href="${esc(s.url)}#page=${s.page}" target="_blank" rel="noopener">${t().original}${cited.some(o => o.ticker !== s.ticker) ? ` (${esc(name(s.ticker))})` : ''}</a>`).join(' ');
  $('answer').innerHTML = `<div lang="${now.lang}" dir="${now.lang === 'ar' ? 'rtl' : 'ltr'}">${now.blocks.map(b => `<p>${b.map(part).join('')}</p>`).join('')}</div>`
    + (state === 'lost' ? '' : (cited.length > 1 ? `<div class="pages">${cited.map((s, i) => `<button type="button" data-page="${i}">${esc(label(s))}</button>`).join('')}</div>` : '') + (figs.length ? note(t().proof(figs.length)) : '') + (loose ? note(t().loose(loose)) : '') + note(originals));
}
const figure = i => $('answer').querySelector(`[data-f="${i}"]`), fill = i => figure(i)?.classList.add('full');
const press = () => $('answer').querySelectorAll('button.fig').forEach(b => b.setAttribute('aria-pressed', +b.dataset.f === active));

function openPage(source) {   // the small page grows into the big one
  if (stage.on && stage.key === source.key) return;
  const p = pages.find(x => x.key === source.key); Object.assign(stage, { on: true, key: source.key, img: photo(source.key), k: PW * p.s / 612, r: p.r, a: .4 }); stage.x = p.x - PW * p.s / 2; stage.y = p.y - PH * p.s / 2; strip.on = false;
}
function pullLine() {   // he bites the line and pulls it off the page; a number on the same line only moves the mark
  const f = spot(); if (!f) { strip.on = false; return; }
  if (!strip.on || strip.key !== stage.key || Math.abs(strip.row[1] - f.row[1]) > 2) { Object.assign(strip, { on: true, key: stage.key, row: f.row, pull: 0, pan: 0 }); } strip.mark = 0;
}
function light(i) {
  active = i; const s = now.sources[now.figures[i].at.source], fresh = stage.key !== s.key; openPage(s); press();
  say(() => now.figures[i].raw, () => t().found(label(s))); if (fresh) { strip.on = false; after(.55, () => { if (active === i) pullLine(); }); } else pullLine();
}
function send(i) { const [a, b, d, e] = now.figures[i].at.rect, el = figure(i); if (el) bubbles.push({ t: 0, time: .8, from: () => strip.on ? onStrip((a + d) / 2, (b + e) / 2) : onPage((a + d) / 2, (b + e) / 2), el, text: now.figures[i].raw, done: () => fill(i) }); }
function finish(answer) {
  use(answer); sorting = ''; pages.forEach(p => { p.lit = false; }); fin.goal = null; enter(cited.length ? 'found' : 'lost'); drawAnswer(); drawExamples();
  if (state === 'lost') { say(() => t().lost, () => t().lostWhy); fin.lampTo = 0; fin.lidTo = .5; for (let k = 0; k < 4; k++) after(.35 + k * .22, () => { fin.vx += (k % 2 ? 1 : -1) * 520; }); return; }
  const figs = figures(); if (!figs.length) { say(() => t().here, () => cited.map(label).join(t().and)); openPage(cited[0]); return; }
  if (calm.matches) { figs.forEach(fill); light(figs[0]); return; }
  // The answer must not depend on the animation: a slow or hidden page gets its numbers anyway.
  setTimeout(() => { if (now === answer) figs.forEach(fill); }, 6000 + figs.length * 1800);
  let wait = .15, last = null; for (const i of figs) { const f = now.figures[i].at, move = !last || f.source !== last.source || Math.abs(f.row[1] - last.row[1]) > 2; if (last) wait += move ? 1.5 : .5; last = f; after(wait, () => light(i)); after(wait + (move ? 1.45 : .3), () => send(i)); }
  after(wait + 4, () => { figs.forEach(fill); if (figs.length > 1 && active === figs.at(-1)) light(figs[0]); });
}
function fail(reason) { queue = []; enter('idle'); fin.lampTo = 1; fin.goal = null; sorting = ''; now = null; pages.forEach(p => { p.lit = false; }); say(() => t().title, () => t()[reason] || t().down); drawExamples(); fin.spin = 1; if (calm.matches) settle(); }

/* The hunt: sort by words, sort by meaning, then read the chosen pages, best one last, until the answer is ready. */
function tour(job, k = 0) {
  const route = [...now.sources].reverse(), n = route.length; if (job.answer && (k >= n)) { finish(job.answer); return; }
  if (n) { const s = route[k % n], p = pages.find(x => x.key === s.key); if (k && k % n === 0) pages.forEach(x => { x.lit = false; }); fin.goal = p; p.lit = true; say(null, k < n ? () => t().read(label(s)) : () => t().write); after(.3, () => { fin.gape = .3; puff(...mouthAt(), 2); }); }
  after(k < n ? .46 : .9, () => tour(job, k + 1));
}
function receive(event, q, job) {
  if (event.type === 'error') throw Object.assign(new Error(), { reason: event.reason });
  if (event.type === 'answer') { job.answer = { ...job.found, ...event }; job.answer.cited.forEach(i => photo(job.answer.sources[i].key)); if (calm.matches) { finish(job.answer); settle(); } else setTimeout(() => { if (now === job.found && state === 'hunting') { queue = []; finish(job.answer); } }, 9000); return; }
  job.found = { q, figures: [], blocks: [], cited: [], ...event }; use(job.found); enter('hunting'); fin.goal = null; if (calm.matches) { settle(); return; }
  sorting = 'words'; say(null, () => t().words(companies())); after(1.15, () => { sorting = 'meaning'; say(null, () => t().meaning); }); after(2.2, () => { sorting = 'merged'; tour(job); });
}
async function ask(q) {
  request?.abort(); const mine = request = new AbortController(), job = {}; stirred = time;
  queue = []; bubbles = []; enter('waking'); active = -1; stage.on = strip.on = false; stage.key = ''; Object.assign(fin, { lampTo: 1, lidTo: 0, goal: null }); pages.forEach(p => { p.lit = false; });
  $('q').value = q; $('answer').innerHTML = ''; say(() => t().looking, () => t().wake); drawExamples(); if (scrollY > 40) scrollTo({ top: 0, behavior: calm.matches ? 'instant' : 'smooth' });
  const known = saved.find(a => a.q === q); if (known) { const { blocks, figures, cited, lang, ...found } = known; receive({ ...found, type: 'pages' }, q, job); receive({ blocks, figures, cited, lang, type: 'answer' }, q, job); return; }
  try {
    const reply = await fetch('/api/ask', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question: q }), signal: mine.signal });
    if (!reply.ok) throw Object.assign(new Error(), { reason: (await reply.json().catch(() => ({}))).reason });
    const reader = reply.body.getReader(), decode = new TextDecoder(); let rest = '';
    for (let part; !(part = await reader.read()).done;) { rest += decode.decode(part.value, { stream: true }); const lines = rest.split('\n'); rest = lines.pop(); for (const one of lines) if (request === mine) receive(JSON.parse(one), q, job); }
    if (!job.answer) throw new Error();
  } catch (error) { if (request === mine && error.name !== 'AbortError') fail(error.reason); }
}
function settle() { dawn = 1; for (let k = 0; k < 160; k++) update(1 / 40); render(); }

/* ================= Hands ================= */
$('examples').onclick = e => { const b = e.target.closest('button'); if (b) { ask(saved[+b.dataset.i].q); $('answer').focus({ preventScroll: true }); } };
$('answer').onclick = e => {
  const b = e.target.closest('[data-f],[data-page]'); if (!b || state !== 'found') return;
  if (b.dataset.f) light(+b.dataset.f); else { const s = cited[+b.dataset.page], i = now.figures.findIndex(f => f.at && now.sources[f.at.source] === s); if (i >= 0) light(i); else { active = -1; press(); openPage(s); say(() => t().here, () => label(s)); } }
  if (narrow() && scrollY > 60) scrollTo({ top: 0, behavior: calm.matches ? 'instant' : 'smooth' }); if (calm.matches) settle();
};
$('form').onsubmit = e => { e.preventDefault(); const q = $('q').value.trim(); if (q.length > 300) say(null, () => t().long); else if (q) ask(q); else $('q').focus(); };
$('form').addEventListener('focusin', () => { fetch('/api/ready').catch(() => {}); }, { once: true });   // the server sleeps between visits
$('q').addEventListener('input', () => { stirred = time; pointer.at = -99; fin.gape += .12; });
$('lang').onclick = () => { lang = rtl() ? 'en' : 'ar'; localStorage.setItem('lang', lang); drawText(); scatter(); if (calm.matches) settle(); };
const nearLamp = e => { const [x, y] = lampAt(); return state === 'idle' && Math.hypot(e.clientX - x, e.clientY - y) < 26 + 11 * fin.s; }, control = e => e.target.closest('button,a,input,form');
const nearBody = e => Math.hypot((e.clientX - fin.x) / 1.3, e.clientY - fin.y) < 50 * fin.s;
addEventListener('pointermove', e => { if (e.pointerType === 'touch' && !fin.held) return; Object.assign(pointer, { x: e.clientX, y: e.clientY, at: time }); stirred = time; root.toggle('grab', !control(e) && (nearLamp(e) || nearBody(e))); });
addEventListener('pointerdown', e => {
  stirred = time; if (control(e) || e.button) return; Object.assign(pointer, { x: e.clientX, y: e.clientY, at: time });
  if (nearLamp(e)) { fin.held = true; root.add('held'); if (!pokes) say(null, () => t().hold); } else if (nearBody(e)) { snap(); if (pokes % 3 === 2) fin.spin = 1; if (state === 'idle') { const n = pokes % 3, was = () => t().lead; say(() => t().poke[n], null); after(2.2, () => { if (state === 'idle') say(() => t().title, was); }); } pokes++; if (calm.matches) settle(); }
});
const letGo = () => { if (!fin.held) return; fin.held = false; root.remove('held'); if (state === 'idle') after(1.5, () => { if (state === 'idle') say(() => t().title, () => t().lead); }); };
addEventListener('pointerup', letGo); addEventListener('pointercancel', letGo); addEventListener('blur', letGo);
document.addEventListener('touchmove', e => { if (fin.held) e.preventDefault(); }, { passive: false });
const sized = new ResizeObserver(() => {
  if (cv.clientWidth !== W || cv.clientHeight !== H) { resize(); if (calm.matches) settle(); else render(); }   // drawn at once: resizing a canvas clears it
  else if (state === 'idle') { scatter(); if (calm.matches) settle(); }
}); for (const e of [cv, $('main')]) sized.observe(e);
addEventListener('scroll', () => { if (calm.matches) settle(); }, { passive: true });

wakeFin(); drawText(); resize();
let prev = 0; function frame(at) { const spent = (at - prev) / 1000 || .016, dt = Math.min(.05, spent); prev = at; requestAnimationFrame(frame); if (spent < .2) tuneFin(spent); for (let k = dt; k > 0; k -= 1 / 90) update(Math.min(k, 1 / 90)); render(); }
(document.fonts?.ready ?? Promise.resolve()).then(() => { scatter(); if (calm.matches) sheet.decode?.().finally(settle); else requestAnimationFrame(frame); });
