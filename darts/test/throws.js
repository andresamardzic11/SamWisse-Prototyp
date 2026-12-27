/* Viele künstliche Aufnahmen (je 3 Pfeile nacheinander) aus verschiedenen Kamerawinkeln, ein Prozess je Winkel.
 * node test/throws.js [Aufnahmen je Winkel] [dump] */
'use strict';
const { spawn } = require('child_process');
const V = require('../vision.js'), S = require('./sim.js');
const N = +process.argv[2] || 8, dump = process.argv[3];
const setups = [
  { name: 'seitlich 25°', side: 25, up: 5 }, { name: 'seitlich 40°', side: 40, up: 0 }, { name: 'seitlich 50°', side: 50, up: 10 },
  { name: 'links 40°', side: -40, up: 5 }, { name: 'von unten 35°', side: 0, up: -35 }, { name: 'fast frontal 8°', side: 6, up: 5 }];
const targets = [[20, 3], [20, 3], [19, 3], [18, 3], [25, 2], [20, 2], [16, 2], [10, 2], [5, 1], [7, 1]];
/* gerenderte Bilder zwischenspeichern (CACHE=Ordner), damit Änderungen an der Erkennung schnell geprüft sind */
function cached(name, make) { const fs = require('fs'), c = process.env.CACHE; if (!c) return make(); const f = `${c}/${name}.rgba`; if (fs.existsSync(f)) return new Uint8ClampedArray(fs.readFileSync(f)); const im = make(); fs.writeFileSync(f, im); return im; }
function save(im, cam, xy, d, name) { require('fs').writeFileSync(`${process.env.SHOT}/${name}.rgba`, im); const p = cam.project([xy[0], xy[1], 0]); require('fs').writeFileSync(`${process.env.SHOT}/${name}.json`, JSON.stringify({ want: p, px: d.px, axis: d.axis })); }
const only = process.argv[4], all = [];
if (only === undefined) {
  const jobs = setups.map((_, i) => i), run = () => { const i = jobs.shift(); if (i !== undefined) spawn(process.execPath, [__filename, N, dump || '', i], { stdio: 'inherit' }).on('exit', run); };
  for (let i = 0; i < Math.max(1, require('os').cpus().length); i++) run();
} else for (const st of [setups[only]]) {
  let n = 0, ok = 0, miss = 0, unsureWrong = 0, wrong = 0, extra = 0, take = 0; const err = [], along = [], across = [];
  for (let k = 0; k < N; k++) {
    const u = S.rng(1000 * (k + 1 + (+process.env.SEED || 0)) + Math.abs(st.side) * 7 + 3), cam = S.camera({ ...st, side: st.side + u.gauss() * 3, up: st.up + u.gauss() * 3, dist: 640 + u() * 160, w: 720, h: 720, f: 1.42, roll: u.gauss() * 2 });
    const opt = { shadow: 0.15 + 0.35 * u(), light: [(u() - 0.5) * 1600, -900, 700 + u() * 600], noise: 1.5 + 2 * u() };
    let shot = 0; const frame = (d, i) => cached(`${only}_${k}_${shot++}`, () => S.render(cam, d, { ...opt, seed: 77 + i + k * 50, gain: 1 + 0.015 * Math.sin(k * 7 + i * 3), shift: [0.25 * Math.sin(k * 5 + i), 0.25 * Math.cos(k * 3 + i * 2)] }));
    const empty = frame([], 0), cal = V.findBoard(empty, 720, 720);
    if (!cal || !cal.ok) { console.log(st.name, k, 'Scheibe nicht gefunden', cal && cal.score); n += 3; miss += 3; continue; }
    const H = V.fromCorners(cal.pts), det = new V.Detector(H, 720, 720, V.pose(H, 720, 720, 1022 * (0.88 + 0.24 * u()))), feed = im => { const e = []; for (let i = 0; i < 7; i++) e.push(...det.feed(im)); return e; };
    feed(empty); const on = [], style = (u() * 6) | 0;
    for (let i = 0; i < 3; i++) {
      const tg = targets[(u() * targets.length) | 0], r0 = tg[0] === 25 ? 0 : [0, 135, 166, 103][tg[1]], p = V.polar(r0, V.SEG.indexOf(tg[0] === 25 ? 20 : tg[0]) * 18), x = p[0] + u.gauss() * 14, y = p[1] + u.gauss() * 14;
      on.push(S.dart(x, y, u, style)); const im = frame(on, i + 1), ev = feed(im).filter(e => e.type === 'dart'), want = V.scoreAt(x, y); n++;
      if (!ev.length) { miss++; if (dump) all.push({ st: st.name, k, i, why: 'fehlt', want }); continue; }
      extra += ev.length - 1; const d = ev[0].dart, e = Math.hypot(d.x - x, d.y - y); err.push(e); { const t = cam.project([x, y, 0]), dx = d.axis[0] - d.px[0], dy = d.axis[1] - d.px[1], l = Math.hypot(dx, dy), ex = d.px[0] - t[0], ey = d.px[1] - t[1]; along.push((ex * dx + ey * dy) / l); across.push(Math.abs(ex * dy - ey * dx) / l); }
      if (d.n === want.n && d.m === want.m) ok++; else { wrong++; if (d.unsure) unsureWrong++; if (dump) { if (process.env.SHOT) save(im, cam, [x, y], d, `${only}_${k}_${i}`); } if (dump) all.push({ st: st.name, k, i, why: `Soll ${want.m}x${want.n} Ist ${d.m}x${d.n}`, e: e.toFixed(1), unsure: d.unsure, len: d.length.toFixed(0) }); }
    }
    if (det.count) { if (feed(frame([], 9)).some(e => e.type === 'takeout')) take++; } else take++;
  }
  for (const a of [err, along, across]) a.sort((x, y) => x - y); const q = (a, p) => (a[Math.min(a.length - 1, (a.length * p) | 0)] || 0).toFixed(1);
  console.log(`${st.name.padEnd(16)} richtig ${ok}/${n} (${(100 * ok / n).toFixed(0)} %)  falsch ${wrong} (davon als unsicher markiert ${unsureWrong})  nicht erkannt ${miss}  doppelt ${extra}  Abstand Mitte ${(err[err.length >> 1] || 0).toFixed(1)} mm, 90 %: ${(err[(err.length * 0.9) | 0] || 0).toFixed(1)} mm  längs ${q(along, 0.1)}/${q(along, 0.5)}/${q(along, 0.9)} px, quer ${q(across, 0.5)}/${q(across, 0.9)} px  Ziehen erkannt ${take}/${N}`);
}
if (dump) all.forEach(a => console.log(JSON.stringify(a)));
