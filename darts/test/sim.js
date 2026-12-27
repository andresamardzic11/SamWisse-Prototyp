/* Künstliche Kamerabilder einer Dartscheibe, nur zum Testen. Ersetzt keinen Test an einer echten Scheibe. */
'use strict';
const V = require('../vision.js');

function rng(seed) { let s = seed >>> 0 || 1; const u = () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; }; u.gauss = () => Math.sqrt(-2 * Math.log(u() + 1e-12)) * Math.cos(6.283185 * u()); return u; }
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], norm = a => { const l = Math.hypot(...a); return a.map(v => v / l); };
const add = (a, b, k) => [a[0] + k * b[0], a[1] + k * b[1], a[2] + k * b[2]];

/* Welt: x rechts, y unten, z aus der Scheibe heraus (mm). side/up: Winkel der Kamera zur Seite / nach oben */
function camera({ side = 40, up = 0, dist = 800, f = 0.8, w = 1280, h = 720, roll = 0, aim = [0, 0] }) {
  const a = side * Math.PI / 180, b = up * Math.PI / 180;
  const C = [dist * Math.sin(a) * Math.cos(b), -dist * Math.sin(b), dist * Math.cos(a) * Math.cos(b)];
  const fw = norm(sub([aim[0], aim[1], 0], C)); let r = norm(cross(fw, [0, 1, 0])), d = cross(r, fw); // z zeigt zum Betrachter, daher diese Reihenfolge
  const c = Math.cos(roll * Math.PI / 180), s = Math.sin(roll * Math.PI / 180), r2 = [0, 1, 2].map(i => c * r[i] + s * d[i]), d2 = [0, 1, 2].map(i => -s * r[i] + c * d[i]);
  r = r2; d = d2; const F = f * Math.max(w, h);
  return { C, r, d, fw, F, w, h, project(p) { const q = sub(p, C), z = dot(q, fw); return [F * dot(q, r) / z + w / 2, F * dot(q, d) / z + h / 2, z]; }, ray(u, v) { return norm([0, 1, 2].map(i => fw[i] * F + r[i] * (u - w / 2) + d[i] * (v - h / 2))); } };
}
const STYLES = [
  { barrel: [95, 95, 100], shaft: [30, 30, 32], flight: [20, 20, 24] }, { barrel: [150, 140, 120], shaft: [210, 60, 40], flight: [220, 200, 40] },
  { barrel: [60, 60, 64], shaft: [225, 225, 225], flight: [40, 90, 200] }, { barrel: [110, 105, 100], shaft: [60, 60, 60], flight: [230, 230, 235] },
  { barrel: [80, 78, 76], shaft: [30, 110, 50], flight: [30, 120, 55] }, { barrel: [120, 118, 118], shaft: [200, 30, 40], flight: [205, 30, 45] }];
/* tilt: wie schief der Pfeil steckt (Grad) */
function dart(x, y, u, style) {
  const ax = norm([Math.tan((u.gauss() * 6) * Math.PI / 180), Math.tan((-7 + u.gauss() * 6) * Math.PI / 180), 1]); // Flights stehen meist etwas höher
  const T = add([x, y, 0], ax, -6), roll = u() * Math.PI, e1 = norm(cross(ax, [1, 0.1, 0])), e2 = cross(ax, e1);
  const q1 = [0, 1, 2].map(i => Math.cos(roll) * e1[i] + Math.sin(roll) * e2[i]), q2 = [0, 1, 2].map(i => -Math.sin(roll) * e1[i] + Math.cos(roll) * e2[i]);
  const st = STYLES[style % STYLES.length], sh = [36, 28, 22, 44, 34, 40][style % 6], z = (a, b, r, c) => ({ a: add(T, ax, a), b: add(T, ax, b), r, c });
  return { x, y, ax, T, caps: [z(0, 36, 1.15, [135, 135, 140]), z(36, 86, 3.4, st.barrel), z(86, 86 + sh, 2.2, st.shaft)], fl: [q1, q2].map(q => ({ o: add(T, ax, 82 + sh), ax, q, n: cross(ax, q), c: st.flight })) };
}
/* Strahl gegen Pfeil: Entfernung und Farbe */
function hitDart(D, O, d, maxT) {
  let best = maxT, col = null;
  for (const c of D.caps) {
    const u = sub(c.b, c.a), L = Math.hypot(...u), ux = u.map(v => v / L), w0 = sub(O, c.a), b = dot(d, ux), dd = dot(d, w0), e = dot(ux, w0), den = 1 - b * b;
    if (den < 1e-9) continue;
    const s = Math.max(0, Math.min(L, (e - b * dd) / den)), t = b * s - dd, P = add(O, d, t), Q = add(c.a, ux, s), v = sub(P, Q), r = Math.hypot(...v);
    if (r < c.r && t > 0 && t < best) { best = t; const k = 0.55 + 0.6 * Math.sqrt(1 - (r / c.r) ** 2) + 0.25 * (v[1] < 0 ? r / c.r : 0); col = c.c.map(q => q * k); }
  }
  for (const f of D.fl) {
    const den = dot(d, f.n); if (Math.abs(den) < 1e-4) continue;
    const t = dot(sub(f.o, O), f.n) / den; if (t <= 0 || t >= best) continue;
    const p = sub(add(O, d, t), f.o), a = dot(p, f.ax), b = Math.abs(dot(p, f.q));
    if (a >= 0 && a <= 42 && b <= Math.min(19, 3 + a * 1.4)) { best = t; const k = 0.7 + 0.35 * Math.abs(den); col = f.c.map(q => q * k); }
  }
  return col && { t: best, col };
}
const NOISE = (() => { const u = rng(99), a = new Float32Array(512 * 512); for (let i = 0; i < a.length; i++) a[i] = u.gauss(); return (x, y) => a[((Math.floor(y) & 511) << 9) | (Math.floor(x) & 511)]; })();
function boardColor(x, y) {
  const r = Math.hypot(x, y), deg = (Math.atan2(x, -y) * 180 / Math.PI + 369) % 360, i = Math.floor(deg / 18) % 20, dark = i % 2 === 0;
  const g = NOISE(x * 1.5 + 200, y * 1.5 + 200) * 0.6 + NOISE(x / 5, y / 5) * 0.5;
  if (r > V.R.board) return [92 + g * 4, 84 + g * 4, 78 + g * 4];
  if (r < V.R.dblOut + 4 && V.wireDistance(x, y) < 0.75) return [165, 168, 170];
  if (r > V.R.dblOut) { if (Math.abs(r - 198) < 12 && ((deg % 18) > 6 && (deg % 18) < 12) && NOISE(x / 6, y / 6) > 0) return [205, 205, 205]; return [26 + g * 5, 25 + g * 5, 26 + g * 5]; }
  if (r < V.R.bullIn) return [170 + g * 8, 34 + g * 5, 38 + g * 5];
  if (r < V.R.bullOut) return [22 + g * 5, 105 + g * 8, 55 + g * 6];
  if ((r >= V.R.triIn && r <= V.R.triOut) || r >= V.R.dblIn) return dark ? [172 + g * 9, 32 + g * 5, 40 + g * 5] : [20 + g * 5, 108 + g * 8, 58 + g * 6];
  return dark ? [30 + g * 6, 28 + g * 6, 27 + g * 6] : [205 + g * 11, 188 + g * 11, 152 + g * 11];
}
const TEX = (() => { let t = null; const S = 0.3, n = 2300; return (x, y) => { // Scheibe einmal vorberechnen
  if (!t) { t = new Float32Array(n * n * 3); for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const c = boardColor((i - n / 2) * S, (j - n / 2) * S), q = (j * n + i) * 3; t[q] = c[0]; t[q + 1] = c[1]; t[q + 2] = c[2]; } }
  const i = Math.round(x / S + n / 2), j = Math.round(y / S + n / 2); if (i < 0 || j < 0 || i >= n || j >= n) return boardColor(x, y); const q = (j * n + i) * 3; return [t[q], t[q + 1], t[q + 2]]; }; })();
/* opts: light = [Position, Stärke] für Schlagschatten, ring = weiches Rundumlicht, noise, gain, shift in px */
function render(cam, darts, opts) {
  const { w, h } = cam, o = Object.assign({ light: [-500, -900, 1100], shadow: 0.35, noise: 2.5, gain: 1, seed: 1, shift: [0, 0], hand: null }, opts), u = rng(o.seed);
  const buf = new Float32Array(w * h * 3);
  const boxes = darts.map(D => { const ps = [D.T, add(D.T, D.ax, 86), ...[-20, 20].flatMap(k => D.fl.map(f => add(add(D.T, D.ax, 165), f.q, k)))].map(p => cam.project(p)); const xs = ps.map(p => p[0]), ys = ps.map(p => p[1]); return [Math.min(...xs) - 12, Math.min(...ys) - 12, Math.max(...xs) + 12, Math.max(...ys) + 12]; });
  const shade = darts.map(D => { const xs = [D.x], ys = [D.y]; for (const f of D.fl) for (const k of [-20, 20]) for (const a of [118, 165]) { const p = add(add(D.T, D.ax, a), f.q, k), l = sub(p, o.light), t = -o.light[2] / l[2]; xs.push(o.light[0] + t * l[0]); ys.push(o.light[1] + t * l[1]); } return [Math.min(...xs) - 5, Math.min(...ys) - 5, Math.max(...xs) + 5, Math.max(...ys) + 5]; });
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    let R = 0, G = 0, B = 0; const near = []; for (let k = 0; k < darts.length; k++) if (x >= boxes[k][0] && x <= boxes[k][2] && y >= boxes[k][1] && y <= boxes[k][3]) near.push(darts[k]);
    const S = near.length ? 2 : 1; // Kantenglättung nur, wo Pfeile sind
    for (let j = 0; j < S; j++) for (let i = 0; i < S; i++) {
      const d = cam.ray(x + (i + 0.5) / S - 0.5 + o.shift[0], y + (j + 0.5) / S - 0.5 + o.shift[1]), t = -cam.C[2] / d[2];
      let P = t > 0 ? add(cam.C, d, t) : [9999, 9999, 0], c = null, tm = t > 0 ? t : 1e9;
      for (const D of near) { const q = hitDart(D, cam.C, d, tm); if (q) { tm = q.t; c = q.col; } }
      if (!c) {
        c = TEX(P[0], P[1]);
        if (o.shadow && shade.some(b => P[0] > b[0] && P[0] < b[2] && P[1] > b[1] && P[1] < b[3])) { const l = sub(o.light, P), L = Math.hypot(...l), dir = l.map(v => v / L); for (const D of darts) { const q = [P[0] - D.x, P[1] - D.y]; if (Math.hypot(...q) < 260 && hitDart(D, add(P, dir, 0.5), dir, L)) { c = c.map(v => v * (1 - o.shadow)); break; } } }
      }
      const fall = 1 - 0.00035 * Math.hypot(P[0] + 100, P[1] + 150); const F = Math.max(0.5, Math.min(1.05, fall));
      R += c[0] * F; G += c[1] * F; B += c[2] * F;
    }
    const q = (y * w + x) * 3, s = S * S; buf[q] = R / s; buf[q + 1] = G / s; buf[q + 2] = B / s;
  }
  if (o.hand) for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (((x - o.hand[0]) / o.hand[2]) ** 2 + ((y - o.hand[1]) / o.hand[3]) ** 2 < 1) { const q = (y * w + x) * 3; buf[q] = 190; buf[q + 1] = 140; buf[q + 2] = 115; }
  const out = new Uint8ClampedArray(w * h * 4);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) for (let c = 0; c < 3; c++) { // leichte Unschärfe wie bei Videobildern, dann Rauschen
    const a = Math.max(0, x - 1), b = Math.min(w - 1, x + 1), e = Math.max(0, y - 1), f = Math.min(h - 1, y + 1), g = (X, Y) => buf[(Y * w + X) * 3 + c];
    out[(y * w + x) * 4 + c] = o.gain * (0.4 * g(x, y) + 0.15 * (g(a, y) + g(b, y) + g(x, e) + g(x, f))) + o.noise * u.gauss(); out[(y * w + x) * 4 + 3] = 255;
  }
  return out;
}
module.exports = { rng, camera, dart, render };
