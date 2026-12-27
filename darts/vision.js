/* Bilderkennung für den Dart-Zähler. Läuft im Browser und in Node, ohne Bibliotheken.
 *
 * Koordinaten der Scheibe: Millimeter, Mitte = (0,0), x nach rechts, y nach unten, 20 liegt oben.
 * H bildet Scheibe -> Bild ab (3x3, zeilenweise).
 *
 * Ablauf: findBoard() sucht die Scheibe, Detector.feed() bekommt Einzelbilder und meldet
 * neue Pfeile (Vergleich mit dem Bild vor dem Wurf) sowie das Ziehen der Pfeile.
 */
(function (root) {
  'use strict';

  const R = { bullIn: 6.35, bullOut: 15.9, triIn: 99, triOut: 107, dblIn: 162, dblOut: 170, board: 225.5 };
  const SEG = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5];
  const CAL_DEG = [-9, 81, 171, 261]; // Außenkante Doppelring: links an 20, oben an 6, rechts an 3, unten an 11
  const rad = d => d * Math.PI / 180;
  const polar = (r, deg) => [r * Math.sin(rad(deg)), -r * Math.cos(rad(deg))];
  const CAL_PTS = CAL_DEG.map(d => polar(R.dblOut, d));

  /* ---------- Punkte ---------- */
  function scoreAt(x, y) {
    const r = Math.hypot(x, y);
    const deg = (Math.atan2(x, -y) * 180 / Math.PI + 369) % 360;
    const n = SEG[Math.floor(deg / 18) % 20];
    if (r <= R.bullIn) return { n: 25, m: 2 };
    if (r <= R.bullOut) return { n: 25, m: 1 };
    if (r > R.dblOut) return { n: 0, m: 0 };
    if (r >= R.dblIn) return { n, m: 2 };
    if (r >= R.triIn && r <= R.triOut) return { n, m: 3 };
    return { n, m: 1 };
  }
  /* Abstand zum nächsten Draht in mm: klein = knapp, also unsicher */
  function wireDistance(x, y) {
    const r = Math.hypot(x, y);
    let d = Infinity;
    for (const k of [R.bullIn, R.bullOut, R.triIn, R.triOut, R.dblIn, R.dblOut]) d = Math.min(d, Math.abs(r - k));
    if (r > R.bullOut && r < R.dblOut) {
      const deg = (Math.atan2(x, -y) * 180 / Math.PI + 369) % 18;
      d = Math.min(d, r * Math.sin(rad(Math.min(deg, 18 - deg))));
    }
    return d;
  }

  /* ---------- Abbildung Scheibe <-> Bild ---------- */
  function solve(A, b) {
    const n = b.length;
    for (let i = 0; i < n; i++) {
      let p = i;
      for (let j = i + 1; j < n; j++) if (Math.abs(A[j][i]) > Math.abs(A[p][i])) p = j;
      if (Math.abs(A[p][i]) < 1e-12) return null;
      [A[i], A[p]] = [A[p], A[i]]; [b[i], b[p]] = [b[p], b[i]];
      for (let j = i + 1; j < n; j++) {
        const f = A[j][i] / A[i][i];
        for (let k = i; k < n; k++) A[j][k] -= f * A[i][k];
        b[j] -= f * b[i];
      }
    }
    for (let i = n - 1; i >= 0; i--) {
      for (let k = i + 1; k < n; k++) b[i] -= A[i][k] * b[k];
      b[i] /= A[i][i];
    }
    return b;
  }
  function homography(src, dst) {
    const A = [], b = [];
    for (let i = 0; i < 4; i++) {
      const [x, y] = src[i], [u, v] = dst[i];
      A.push([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.push(u);
      A.push([0, 0, 0, x, y, 1, -v * x, -v * y]); b.push(v);
    }
    const h = solve(A, b);
    return h && [...h, 1];
  }
  const fromCorners = pts => homography(CAL_PTS, pts);
  function apply(H, x, y) {
    const w = H[6] * x + H[7] * y + H[8];
    return [(H[0] * x + H[1] * y + H[2]) / w, (H[3] * x + H[4] * y + H[5]) / w];
  }
  function invert(m) {
    const [a, b, c, d, e, f, g, h, i] = m;
    const A = e * i - f * h, B = f * g - d * i, C = d * h - e * g, det = a * A + b * B + c * C;
    return [A, c * h - b * i, b * f - c * e, B, a * i - c * g, c * d - a * f, C, b * g - a * h, a * e - b * d].map(v => v / det);
  }
  /* Bild verschoben (x0,y0) und skaliert (s): passt H an den Ausschnitt an */
  const cropH = (H, x0, y0, s) => [
    s * (H[0] - x0 * H[6]), s * (H[1] - x0 * H[7]), s * (H[2] - x0 * H[8]),
    s * (H[3] - y0 * H[6]), s * (H[4] - y0 * H[7]), s * (H[5] - y0 * H[8]), H[6], H[7], H[8]];

  /* Kameralage aus H (Brennweite geschätzt). project3(x,y,z): z = Abstand vor der Scheibe in mm */
  function pose(H, w, h, fGuess) {
    const cx = w / 2, cy = h / 2;
    const a = [H[0] - cx * H[6], H[3] - cy * H[6], H[6]], b = [H[1] - cx * H[7], H[4] - cy * H[7], H[7]];
    const t = [H[2] - cx * H[8], H[5] - cy * H[8], H[8]];
    const cand = [];
    const d1 = a[2] * b[2]; // Bedingung a·b = 0
    if (Math.abs(d1) > 1e-10) cand.push(-(a[0] * b[0] + a[1] * b[1]) / d1);
    const d2 = b[2] * b[2] - a[2] * a[2]; // Bedingung |a| = |b|
    if (Math.abs(d2) > 1e-10) cand.push((a[0] * a[0] + a[1] * a[1] - b[0] * b[0] - b[1] * b[1]) / d2);
    const L = Math.max(w, h), typical = fGuess || 0.8 * L;
    const ok = cand.filter(v => v > 0).map(Math.sqrt).filter(v => v > 0.6 * typical && v < 1.7 * typical);
    const f = ok.length ? ok.reduce((p, v) => Math.abs(v - typical) < Math.abs(p - typical) ? v : p) : typical;
    const A = [a[0] / f, a[1] / f, a[2]], B = [b[0] / f, b[1] / f, b[2]], T = [t[0] / f, t[1] / f, t[2]];
    const s = 2 / (Math.hypot(...A) + Math.hypot(...B)) * (T[2] < 0 ? -1 : 1);
    const r1 = A.map(v => v * s), r2 = B.map(v => v * s), tt = T.map(v => v * s);
    // Normale zur Kamera hin: -(r1 x r2), weil x rechts, y unten, Tiefe von der Kamera weg
    const n = [r1[1] * r2[2] - r1[2] * r2[1], r1[2] * r2[0] - r1[0] * r2[2], r1[0] * r2[1] - r1[1] * r2[0]];
    const nl = -Math.hypot(...n), N = n.map(v => v / nl);
    const project3 = (x, y, z) => {
      const X = r1[0] * x + r2[0] * y + N[0] * z + tt[0], Y = r1[1] * x + r2[1] * y + N[1] * z + tt[1], Z = r1[2] * x + r2[2] * y + N[2] * z + tt[2];
      return [f * X / Z + cx, f * Y / Z + cy];
    };
    const depth = Math.hypot(...tt);
    const tilt = Math.acos(Math.min(1, Math.abs(N[0] * tt[0] + N[1] * tt[1] + N[2] * tt[2]) / depth)) * 180 / Math.PI;
    return { f, project3, tilt, distance: depth };
  }

  const cropPose = (cam, x0, y0, s) => Object.assign({}, cam, { project3: (x, y, z) => { const p = cam.project3(x, y, z); return [(p[0] - x0) * s, (p[1] - y0) * s]; } });

  /* ---------- Scheibe automatisch finden ---------- */
  /* Vergleicht das Farbmuster der Scheibe (rot/grün in den Ringen, schwarz/hell in den Feldern) mit dem Bild. */
  function pyramid(rgba, w, h, target) {
    const k = Math.max(1, Math.round(Math.max(w, h) / target)), W = Math.floor(w / k), Hh = Math.floor(h / k);
    const lum = new Float32Array(W * Hh), col = new Float32Array(W * Hh);
    for (let y = 0; y < Hh; y++) for (let x = 0; x < W; x++) {
      let r = 0, g = 0, b = 0;
      for (let j = 0; j < k; j++) for (let i = 0; i < k; i++) {
        const p = ((y * k + j) * w + x * k + i) * 4; r += rgba[p]; g += rgba[p + 1]; b += rgba[p + 2];
      }
      const q = k * k; r /= q; g /= q; b /= q;
      lum[y * W + x] = 0.3 * r + 0.59 * g + 0.11 * b;
      const c = (r - g) / (Math.max(r, g, b) + 25);
      col[y * W + x] = Math.max(-0.5, Math.min(0.5, c)) * 2;
    }
    return { w: W, h: Hh, k, lum, col };
  }
  function template(kind) {
    const s = [];
    const add = (r, deg, type, sign) => { const [x, y] = polar(r, deg); s.push([x, y, type, sign]); };
    for (let i = 0; i < 20; i++) {
      const dark = i % 2 === 0 ? 1 : -1, c = i * 18; // gerade Felder: schwarz mit rotem Ring
      if (kind === 'coarse') {
        for (const r of [45, 80, 125, 150]) add(r, c, 0, -dark);
        add(103, c, 1, dark); add(166, c, 1, dark);
      } else {
        for (const o of [-7.4, -4, 0, 4, 7.4]) {
          for (const r of [35, 60, 85, 118, 140, 155]) add(r, c + o, 0, -dark);
          for (const r of [101, 105]) add(r, c + o, 1, dark);
          for (const r of [164, 168]) add(r, c + o, 1, dark);
          for (const r of [95, 111, 158, 174]) add(r, c + o, 2, dark);
        }
      }
    }
    const n = s.length, out = { n, x: new Float32Array(n), y: new Float32Array(n), t: new Uint8Array(n), s: new Float32Array(n) };
    s.forEach((v, i) => { out.x[i] = v[0]; out.y[i] = v[1]; out.t[i] = v[2]; out.s[i] = v[3]; });
    return out;
  }
  const T_COARSE = template('coarse'), T_FINE = template('fine');
  function fit(P, T, H) {
    let l1 = 0, l2 = 0, ls = 0, nl = 0, c = 0, nc = 0, e = 0, ne = 0;
    for (let i = 0; i < T.n; i++) {
      const x = T.x[i], y = T.y[i], q = H[6] * x + H[7] * y + H[8];
      const u = (H[0] * x + H[1] * y + H[2]) / q, v = (H[3] * x + H[4] * y + H[5]) / q;
      if (!(u >= 0 && v >= 0 && u < P.w - 1 && v < P.h - 1)) { if (T.t[i] === 0) nl++; else if (T.t[i] === 1) nc++; else ne++; continue; }
      const xi = u | 0, yi = v | 0, fx = u - xi, fy = v - yi, p = yi * P.w + xi, A = T.t[i] === 0 ? P.lum : P.col;
      const val = (A[p] * (1 - fx) + A[p + 1] * fx) * (1 - fy) + (A[p + P.w] * (1 - fx) + A[p + P.w + 1] * fx) * fy;
      if (T.t[i] === 0) { l1 += val; l2 += val * val; ls += val * T.s[i]; nl++; }
      else if (T.t[i] === 1) { c += val * T.s[i]; nc++; } else { e += val * T.s[i]; ne++; }
    }
    const sd = Math.sqrt(Math.max(1, l2 / nl - (l1 / nl) ** 2));
    return ls / nl / Math.max(sd, 12) + 1.6 * c / nc - (ne ? 0.8 * e / ne : 0);
  }
  function poseH(cx, cy, s, tilt, dir, f, w, h) {
    // Scheibe um "tilt" gekippt, Kipprichtung "dir", Bildmitte der Scheibe (cx,cy), Maßstab s px/mm
    const d = f / s, ct = Math.cos(tilt), st = Math.sin(tilt), cd = Math.cos(dir), sd = Math.sin(dir);
    const a = 1 + (ct - 1) * cd * cd, b = (ct - 1) * cd * sd, c = 1 + (ct - 1) * sd * sd;
    const p = st * cd / d, q = st * sd / d;
    return [s * a + cx * p, s * b + cx * q, cx, s * b + cy * p, s * c + cy * q, cy, p, q, 1];
  }
  function refine(P, T, pts, step, min) {
    let best = fit(P, T, fromCorners(pts));
    pts = pts.map(p => p.slice());
    while (step > min) {
      let moved = false;
      const tryMove = f => {
        const c = pts.map((p, i) => f(p, i)), H = fromCorners(c);
        if (!H) return;
        const v = fit(P, T, H);
        if (v > best + 1e-6) { best = v; pts = c; moved = true; }
      };
      const mx = (pts[0][0] + pts[1][0] + pts[2][0] + pts[3][0]) / 4, my = (pts[0][1] + pts[1][1] + pts[2][1] + pts[3][1]) / 4;
      const size = Math.hypot(pts[0][0] - pts[2][0], pts[0][1] - pts[2][1]) / 2 || 1, k = step / size;
      for (const d of [1, -1]) {
        tryMove(p => [p[0] + d * step, p[1]]); tryMove(p => [p[0], p[1] + d * step]);
        tryMove(p => [mx + (p[0] - mx) * (1 + d * k), p[1]]); tryMove(p => [p[0], my + (p[1] - my) * (1 + d * k)]);
        tryMove(p => [mx + (p[0] - mx) - d * k * (p[1] - my), my + (p[1] - my) + d * k * (p[0] - mx)]);
        for (let i = 0; i < 4; i++) for (const a of [0, 1]) tryMove((p, j) => j === i ? (a ? [p[0], p[1] + d * step] : [p[0] + d * step, p[1]]) : p);
      }
      if (!moved) step *= 0.6;
    }
    return { pts, score: best };
  }
  function findBoard(rgba, w, h) {
    const P = pyramid(rgba, w, h, 200), f = 0.8 * Math.max(P.w, P.h), m = Math.min(P.w, P.h);
    let top = [];
    const push = c => { top.push(c); if (top.length > 400) { top.sort((a, b) => b.v - a.v); top.length = 60; } };
    for (let rr = 0.2; rr < 0.56; rr *= 1.11) {
      const s = rr * m / R.dblOut, stepPx = Math.max(1.5, 0.075 * rr * m), reach = rr * m * 0.55;
      for (let cy = reach; cy <= P.h - reach; cy += stepPx) for (let cx = reach; cx <= P.w - reach; cx += stepPx) {
        for (const tl of [0, 28, 45, 57]) for (let dd = 0; dd < (tl ? 8 : 1); dd++) {
          const H = poseH(cx, cy, s, rad(tl), dd * Math.PI / 4, f, P.w, P.h), v = fit(P, T_COARSE, H);
          if (v > 0.5) push({ v, H });
        }
      }
    }
    if (!top.length) return null;
    top.sort((a, b) => b.v - a.v);
    let best = null;
    for (const c of top.slice(0, 14)) {
      const r = refine(P, T_FINE, CAL_PTS.map(p => apply(c.H, p[0], p[1])), 4, 0.4);
      if (!best || r.score > best.score) best = r;
    }
    const Q = pyramid(rgba, w, h, 800), z = P.k / Q.k;
    best = refine(Q, T_FINE, best.pts.map(p => [(p[0] + 0.5) * z - 0.5, (p[1] + 0.5) * z - 0.5]), 3 * z / 2, 0.12);
    return { pts: best.pts.map(p => [(p[0] + 0.5) * Q.k - 0.5, (p[1] + 0.5) * Q.k - 0.5]), score: best.score, ok: best.score > 1.15 };
  }
  /* Von Hand grob gesetzte Punkte einrasten lassen */
  function snapBoard(rgba, w, h, pts) {
    const Q = pyramid(rgba, w, h, 800);
    const r = refine(Q, T_FINE, pts.map(p => [(p[0] + 0.5) / Q.k - 0.5, (p[1] + 0.5) / Q.k - 0.5]), 6, 0.12);
    return { pts: r.pts.map(p => [(p[0] + 0.5) * Q.k - 0.5, (p[1] + 0.5) * Q.k - 0.5]), score: r.score, ok: r.score > 1.15 };
  }

  /* ---------- Pfeile erkennen ---------- */
  function gains(cur, ref) {
    const out = [];
    for (let c = 0; c < 3; c++) {
      const hist = new Uint32Array(400); let n = 0;
      for (let i = c; i < cur.length; i += 4 * 37) if (ref[i] > 40 && ref[i] < 245 && cur[i] < 250) { hist[Math.min(399, (cur[i] / ref[i] * 100) | 0)]++; n++; }
      let k = 0, s = 0; while (k < 399 && (s += hist[k]) < n / 2) k++;
      out.push(n > 50 ? Math.max(0.5, Math.min(2, (k + 0.5) / 100)) : 1);
    }
    return out;
  }
  /* Unterschied zweier Bilder. tol=1 verzeiht Verschiebungen um einen Pixel (Wackeln, Drahtkanten). */
  function difference(cur, ref, w, h, tol) {
    const g = gains(cur, ref), out = new Uint8Array(w * h), D = w * 4;
    const nb = tol ? [0, 4, -4, D, -D, D + 4, D - 4, -D + 4, -D - 4] : [0];
    for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) {
      const p = (y * w + x) * 4, r = cur[p], gg = cur[p + 1], b = cur[p + 2];
      let best = 255;
      for (let k = 0; k < nb.length; k++) {
        const q = p + nb[k];
        const a = Math.abs(r - ref[q] * g[0]), c = Math.abs(gg - ref[q + 1] * g[1]), e = Math.abs(b - ref[q + 2] * g[2]);
        const m = a > c ? (a > e ? a : e) : (c > e ? c : e);
        if (m < best) { best = m; if (best < 6) break; }
      }
      out[y * w + x] = best;
    }
    return out;
  }
  /* Verschiebt ref um Bruchteile eines Pixels, bis es auf cur liegt (Kamera wackelt minimal, Drahtkanten sähen sonst verändert aus) */
  function align(cur, ref, w, h) {
    let sx = 0, sy = 0, out = ref; const g = gains(cur, ref)[1];
    for (let it = 0; it < 3; it++) {
      let a = 0, b = 0, c = 0, e = 0, f = 0;
      for (let y = 4; y < h - 4; y += 2) for (let x = 4 + (y >> 1 & 1); x < w - 4; x += 2) {
        const p = (y * w + x) * 4 + 1, gx = (out[p + 4] - out[p - 4]) * g / 2, gy = (out[p + w * 4] - out[p - w * 4]) * g / 2;
        if (gx * gx + gy * gy < 64) continue; const r = cur[p] - out[p] * g; if (r > 45 || r < -45) continue;
        a += gx * gx; b += gx * gy; c += gy * gy; e += gx * r; f += gy * r;
      }
      const det = a * c - b * b; if (det < 1e3) break;
      const dx = (c * e - b * f) / det, dy = (a * f - b * e) / det; sx += dx; sy += dy;
      if (Math.abs(sx) > 2.5 || Math.abs(sy) > 2.5) return ref;
      out = new Uint8ClampedArray(ref.length); const ix = Math.floor(sx), iy = Math.floor(sy), fx = sx - ix, fy = sy - iy, A = (1 - fx) * (1 - fy), B = fx * (1 - fy), C = (1 - fx) * fy, D = fx * fy, W = w * 4;
      for (let y = 3; y < h - 4; y++) for (let x = 3; x < w - 4; x++) { const p = (y * w + x) * 4, q = ((y + iy) * w + x + ix) * 4; for (let k = 0; k < 3; k++) out[p + k] = ref[q + k] * A + ref[q + 4 + k] * B + ref[q + W + k] * C + ref[q + W + 4 + k] * D; }
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { if (y > 2 && y < h - 4 && x === 3) x = w - 4; const p = (y * w + x) * 4; for (let k = 0; k < 3; k++) out[p + k] = cur[p + k]; }
      if (Math.abs(dx) + Math.abs(dy) < 0.03) break;
    }
    return out;
  }
  /* Unterschied ohne Toleranz, dafür mit Abzug an harten Kanten */
  function edgeDifference(cur, ref, w, h, k) {
    const raw = difference(cur, ref, w, h, 0), W = w * 4;
    for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) { const i = y * w + x; if (raw[i] < 8) continue; const p = i * 4; let g = 0; for (let c = 0; c < 3; c++) { const a = Math.abs(ref[p + 4 + c] - ref[p - 4 + c]), b = Math.abs(ref[p + W + c] - ref[p - W + c]); if (a > g) g = a; if (b > g) g = b; } raw[i] = Math.max(0, raw[i] - k * g); }
    return raw;
  }
  function components(d, w, h, lo, hi) {
    const lab = new Int32Array(w * h), list = [], stack = [];
    for (let i = 0; i < d.length; i++) {
      if (d[i] < hi || lab[i]) continue;
      const id = list.length + 1, px = []; lab[i] = id; stack.push(i);
      while (stack.length) {
        const p = stack.pop(); px.push(p);
        const x = p % w, y = (p / w) | 0;
        for (let j = -1; j <= 1; j++) for (let k = -1; k <= 1; k++) {
          const X = x + k, Y = y + j; if (X < 0 || Y < 0 || X >= w || Y >= h) continue;
          const q = Y * w + X; if (!lab[q] && d[q] >= lo) { lab[q] = id; stack.push(q); }
        }
      }
      list.push(px);
    }
    return list;
  }

  /* Findet Achse und Spitze eines Pfeils in den veränderten Pixeln.
   * Idee: Der Pfeil ragt aus der Scheibe zur Kamera. In welche Bildrichtung er ragt, folgt aus der Kameralage.
   * Die Spitze ist also das Ende, das der Einstichstelle entspricht. */
  function locate(px, d, w, h, cam, Hinv, mm, gapMax) {
    const n = px.length; let sx = 0, sy = 0;
    for (const p of px) { sx += p % w; sy += (p / w) | 0; }
    const cx = sx / n, cy = sy / n;
    const base = apply(Hinv, cx, cy), p0 = cam.project3(base[0], base[1], 0), p1 = cam.project3(base[0], base[1], 60);
    const vx = p1[0] - p0[0], vy = p1[1] - p0[1], vl = Math.hypot(vx, vy);
    const prior = Math.atan2(vy, vx), strong = vl * mm > 14; // Kamera genügend schräg?
    const half = Math.max(1.2, 1.6 / mm), stepA = rad(2), range = strong ? rad(44) : Math.PI;
    const sub = px.length > 6000 ? px.filter((_, i) => i % Math.ceil(px.length / 6000) === 0) : px;
    let best = null;
    for (let a = prior - range; a < prior + range; a += stepA) {
      const c = Math.cos(a), s = Math.sin(a);
      let oMin = 1e9, oMax = -1e9, sMin = 1e9, sMax = -1e9;
      for (const p of sub) { const x = p % w - cx, y = ((p / w) | 0) - cy, u = x * c + y * s, v = -x * s + y * c; if (v < oMin) oMin = v; if (v > oMax) oMax = v; if (u < sMin) sMin = u; if (u > sMax) sMax = u; }
      const nb = Math.ceil((sMax - sMin) / 3) + 1, no = Math.ceil((oMax - oMin) / half) + 1, grid = new Uint8Array(nb * no), wide = new Uint16Array(nb);
      for (const p of sub) {
        const x = p % w - cx, y = ((p / w) | 0) - cy, i = ((x * c + y * s - sMin) / 3) | 0, o = ((-x * s + y * c - oMin) / half) | 0;
        if (!grid[i * no + o]) { grid[i * no + o] = 1; wide[i]++; }
      }
      for (let o = 0; o < no - 1; o++) {
        // längster zusammenhängender Abschnitt, kleine Lücken erlaubt
        let run = 0, gap = 0, start = 0, len = 0, st = 0, en = 0, thin = 0, thinBest = 0;
        for (let i = 0; i < nb; i++) {
          if (grid[i * no + o] || grid[i * no + o + 1]) {
            if (!run) { start = i; thin = 0; } run++; gap = 0; if (wide[i] <= 7) thin++;
            if (run > len) { len = run; st = start; en = i; thinBest = thin; }
          } else if (run && ++gap > (gapMax || 5)) { run = 0; gap = 0; }
        }
        let v = len + 0.5 * thinBest;
        if (strong) v *= 0.55 + 0.45 * Math.cos((a - prior) * 1.6);
        else { // Kamera fast frontal: das breite Ende ist der Flight, das schmale die Spitze
          let lead = 0, tail = 0; const third = Math.max(1, ((en - st) / 3) | 0);
          for (let i = 0; i < third; i++) { lead += wide[st + i]; tail += wide[en - i]; }
          v *= lead < tail ? 1 : 0.7;
        }
        if (!best || v > best.v) best = { v, a, off: oMin + (o + 1) * half, s0: sMin + st * 3, s1: sMin + (en + 1) * 3, len: (en - st + 1) * 3 };
      }
    }
    if (!best) return null;
    // Achse nachziehen: Schwerpunkte der schmalen Querschnitte in der Hälfte bei der Spitze
    let { a, off, s0, s1 } = best;
    for (let it = 0; it < 3; it++) {
      const c = Math.cos(a), s = Math.sin(a), end = s0 + (s1 - s0) * 0.62, reach = 5 / mm, bins = new Map();
      for (const p of px) {
        const x = p % w - cx, y = ((p / w) | 0) - cy, u = x * c + y * s, v = -x * s + y * c - off;
        if (u < s0 || u > end || Math.abs(v) > reach) continue;
        const k = ((u - s0) / 2) | 0, e = bins.get(k) || [0, 0, 0], q = d[p]; e[0] += q; e[1] += q * v; e[2] += q * u; bins.set(k, e);
      }
      let W = 0, U = 0, V = 0, UU = 0, UV = 0;
      for (const e of bins.values()) { const u = e[2] / e[0], v = e[1] / e[0], q = Math.min(1, e[0] / 120); W += q; U += q * u; V += q * v; UU += q * u * u; UV += q * u * v; }
      if (bins.size < 4) break;
      const den = W * UU - U * U; if (Math.abs(den) < 1e-6) break;
      const k = (W * UV - U * V) / den, q = (V - k * U) / W;
      if (Math.abs(k) > 0.35) break;
      a += Math.atan(k); off += q * Math.cos(Math.atan(k));
    }
    return { a, off, s0, s1, cx, cy, len: s1 - s0, v: best.v, strong };
  }
  /* Läuft entlang der Achse zur Spitze. Eine übliche Pfeillänge dient als Plausibilitätsprüfung:
   * Bricht die Spur viel zu früh ab (dunkler Schaft auf schwarzem Feld, anderer Pfeil davor), wird dahinter weitergesucht. */
  function walkTip(L, clean, full, w, h, mm, low, cam, Hinv, expect) {
    const c = Math.cos(L.a), s = Math.sin(L.a), pt = u => [L.cx + u * c - L.off * s, L.cy + u * s + L.off * c];
    const px = (A, x, y) => { const X = Math.floor(x), Y = Math.floor(y); if (X < 0 || Y < 0 || X >= w - 1 || Y >= h - 1) return 0; const fx = x - X, fy = y - Y, p = Y * w + X; return (A[p] * (1 - fx) + A[p + 1] * fx) * (1 - fy) + (A[p + w] * (1 - fx) + A[p + w + 1] * fx) * fy; };
    const at = (A, u) => { let m = 0; for (const o of [-1.5, -0.75, 0, 0.75, 1.5]) { let v = 0; for (const q of [-0.6, 0, 0.6]) v += px(A, L.cx + (u + q) * c - (L.off + o) * s, L.cy + (u + q) * s + (L.off + o) * c); if (v > m) m = v; } return m / 3; };
    // Länge des Pfeils in mm, wenn die Spitze bei u sitzt und er senkrecht steckt
    const size = u => {
      const b = apply(Hinv, ...pt(u)); let lo = 0, hi = 400;
      for (let i = 0; i < 18; i++) { const z = (lo + hi) / 2, p = cam.project3(b[0], b[1], z), v = (p[0] - L.cx) * c + (p[1] - L.cy) * s; if (v < L.s1) lo = z; else hi = z; }
      return lo;
    };
    const walk = (A, from, gap, limit) => {
      let tip = from, last = [];
      for (let u = from, miss = 0; miss < gap && u > limit; u -= 0.5) {
        const v = at(A, u), ref = last.length > 7 ? last.slice().sort((a, b) => a - b)[last.length >> 1] : 0;
        if (v >= Math.max(low, 0.28 * Math.min(ref, 90))) { tip = u; miss = 0; last.push(v); if (last.length > 14) last.shift(); } else miss += 0.5;
      }
      return tip;
    };
    let tip = walk(clean, L.s0 + 12 / mm, 3 / mm, L.s0 - 25 / mm), len = L.strong ? size(tip) : expect, hidden = false;
    if (L.strong && len < 0.74 * expect) {
      const ends = []; let u = tip; const stop = tip - 170 / mm;
      while (u > stop) { // weitere Stücke auf derselben Linie
        while (u > stop && at(full, u) < low) u -= 0.5;
        if (u <= stop) break;
        const e = walk(full, u, 2.5 / mm, stop); if (u - e > 3 / mm) ends.push(e); u = e - 1;
        if (size(e) > 1.3 * expect) break;
      }
      const good = ends.map(e => ({ e, n: size(e) })).filter(e => e.n > 0.74 * expect && e.n < 1.25 * expect).sort((a, b) => Math.abs(a.n - expect) - Math.abs(b.n - expect));
      if (good.length) { tip = good[0].e; len = good[0].n; }
      else { hidden = true; let g = tip; while (g > stop && size(g) < expect) g -= 1; tip = g; len = expect; } // Spitze verdeckt: Lage aus der Länge geschätzt
    }
    return { px: pt(tip + 0.6), size: len, hidden };
  }

  /* Sucht neue Pfeile zwischen ref (vor dem Wurf) und cur. empty = Scheibe ohne Pfeile (optional). */
  function findDarts(cur, ref, w, h, H, opt) {
    opt = opt || {};
    const Hinv = invert(H), cam = opt.cam || pose(H, w, h);
    const c0 = apply(H, 0, 0), e0 = apply(H, 100, 0), e1 = apply(H, 0, 100);
    const pxPerMm = Math.sqrt(Math.abs((e0[0] - c0[0]) * (e1[1] - c0[1]) - (e0[1] - c0[1]) * (e1[0] - c0[0]))) / 100, mm = 1 / pxPerMm;
    ref = align(cur, ref, w, h);
    const raw = edgeDifference(cur, ref, w, h, 0.3), d = raw, noise = opt.noise || 3;
    const hi = Math.max(26, noise * 6), lo = Math.max(13, noise * 3.2);
    const g = gains(cur, ref), ds = d.slice();
    // Schatten ausblenden: alle Farbkanäle gleichmäßig dunkler, aber nicht schwarz
    for (let i = 0; i < d.length; i++) if (raw[i] >= 8) {
      const p = i * 4, a = ref[p] * g[0], b = ref[p + 1] * g[1], c = ref[p + 2] * g[2], x = cur[p], y = cur[p + 1], z = cur[p + 2];
      if (a + b + c < 170) { if (x + y + z < a + b + c) { ds[i] *= 0.45; } continue; } // dunkles Feld wird dunkler: Schatten oder schwarzer Flight
      const q = (x + y + z) / (a + b + c); if (q > 0.95 || q < 0.4) continue;
      if (Math.abs(x - a * q) < 9 && Math.abs(y - b * q) < 9 && Math.abs(z - c * q) < 9) ds[i] = 0;
    }
    let comps = components(ds, w, h, lo, hi).filter(c => c.length * mm * mm > 6);
    const changed = comps.reduce((s, c) => s + c.length, 0) / (w * h);
    const area = c => c.length * mm * mm;
    let removed = 0;
    if (opt.empty) { // Stellen, die jetzt wieder wie die leere Scheibe aussehen: Pfeil wurde entfernt
      const de = difference(cur, opt.empty, w, h, 1);
      comps = comps.filter(c => { let same = 0; for (const p of c) if (de[p] < lo) same++; if (same > c.length * 0.6) { removed += area(c); return false; } return true; });
    }
    const darts = [];
    for (let k = 0; k < (opt.max || 1); k++) {
      comps.sort((a, b) => b.length - a.length);
      if (!comps.length) break;
      const total = comps.reduce((s, c) => s + area(c), 0);
      if (total < 90) break;
      // Mehrere Ausgangsstücke probieren: das längste, deutlichste Gebilde in der erwarteten Richtung gewinnt
      let pick = null;
      for (const seed of [...comps.slice(0, 4), null]) { // null = alle Teile gemeinsam
        if (seed && area(seed) < 30) continue;
        let main = seed || [].concat(...comps), used = seed ? [seed] : comps, L = locate(main, ds, w, h, cam, Hinv, mm, seed ? 5 : Math.round(15 / mm)); if (!L) continue;
        // Teile dazunehmen, die auf derselben Achse liegen (dunkler Schaft auf schwarzem Feld reißt Lücken)
        for (let it = 0; seed && it < 3; it++) {
          const c = Math.cos(L.a), s = Math.sin(L.a), more = comps.filter(q => {
            if (used.includes(q)) return false;
            let mx = 0, my = 0; for (const p of q) { mx += p % w; my += (p / w) | 0; } mx = mx / q.length - L.cx; my = my / q.length - L.cy;
            const u = mx * c + my * s, v = -mx * s + my * c - L.off;
            return Math.abs(v) < 8 * pxPerMm && u > L.s0 - 60 * pxPerMm && u < L.s1 + 60 * pxPerMm && L.len * mm < 170;
          });
          if (!more.length) break;
          used = used.concat(more); main = main.concat(...more); L = locate(main, ds, w, h, cam, Hinv, mm) || L;
        }
        let sum = 0, on = 0; // nur zählen, was nahe an der Achse liegt
        { const c = Math.cos(L.a), s = Math.sin(L.a); for (const p of main) { const x = p % w - L.cx, y = ((p / w) | 0) - L.cy, u = x * c + y * s; if (Math.abs(-x * s + y * c - L.off) < 22 * pxPerMm && u > L.s0 - 3 && u < L.s1 + 3) { sum += ds[p]; on++; } } }
        if (!on) continue;
        const value = Math.min(L.v * 3 * mm, 230) * Math.sqrt(sum / on) * Math.min(1, on * mm * mm / 250);
        if (!pick || value > pick.value) pick = { value, L, main, used, on };
      }
      if (!pick) break;
      const { L, used } = pick; comps = comps.filter(q => !used.includes(q));
      const W = walkTip(L, ds, d, w, h, mm, Math.max(11, noise * 3.5), cam, Hinv, opt.expect || 150), tip = W.px, b = apply(Hinv, tip[0], tip[1]);
      const length = L.len * mm;
      if (length < 22 || Math.hypot(b[0], b[1]) > 260) continue;
      // Endet die Achse an einem alten Pfeil, ist die Spitze womöglich verdeckt
      let hidden = W.hidden;
      if (opt.old) for (let j = -3; j <= 3 && !hidden; j++) for (let i = -3; i <= 3; i++) { const X = Math.round(tip[0] + i), Y = Math.round(tip[1] + j); if (X >= 0 && Y >= 0 && X < w && Y < h && opt.old[Y * w + X] >= hi) { hidden = true; break; } }
      const near = wireDistance(b[0], b[1]);
      darts.push({ x: b[0], y: b[1], px: tip, axis: [L.cx + L.s1 * Math.cos(L.a) - L.off * Math.sin(L.a), L.cy + L.s1 * Math.sin(L.a) + L.off * Math.cos(L.a)], length, size: W.size, area: pick.on * mm * mm, ...scoreAt(b[0], b[1]), near, hidden, unsure: hidden || near < 1.5 || (L.strong && (W.size > 1.35 * (opt.expect || 150) || W.size < 0.68 * (opt.expect || 150))) });
    }
    return { darts, removed, changed, mm };
  }

  /* ---------- Ablauf über die Zeit ---------- */
  class Detector {
    constructor(H, w, h, cam) { this.H = H; this.w = w; this.h = h; this.cam = cam || pose(H, w, h); this.reset(); }
    reset() { this.empty = this.ref = this.sum = this.small = null; this.count = 0; this.still = 0; this.noise = 3; this.sizes = this.sizes || []; this.pulling = false; this.blocked = 0; this.state = 'start'; this.old = null; this.checked = false; }
    /* Nach einer Korrektur von Hand: n Pfeile stecken, das nächste ruhige Bild gilt als neuer Stand */
    resync(n) { this.count = n; this.sync = true; this.sum = null; this.still = 0; }
    /* übliche Pfeillänge aus den letzten Würfen, anfangs 150 mm */
    expect() { if (this.sizes.length < 4) return 150; const a = this.sizes.slice().sort((x, y) => x - y); return Math.max(115, Math.min(185, a[a.length >> 1])); }
    motion(rgba) {
      const { w, h } = this, B = 8, W = (w / B) | 0, Hh = (h / B) | 0, s = new Float32Array(W * Hh);
      for (let y = 0; y < Hh; y++) for (let x = 0; x < W; x++) {
        let v = 0; for (let j = 1; j < B; j += 2) for (let i = 1; i < B; i += 2) v += rgba[((y * B + j) * w + x * B + i) * 4 + 1]; s[y * W + x] = v / 16;
      }
      const o = this.small; this.small = s; if (!o) return 1;
      let m = 0; for (let i = 0; i < s.length; i++) m += s[i] - o[i]; m /= s.length;
      let n = 0; for (let i = 0; i < s.length; i++) if (Math.abs(s[i] - o[i] - m) > 9) n++;
      return n / s.length;
    }
    feed(rgba) {
      const ev = [], m = this.motion(rgba);
      if (m > 0.0025) { this.still = 0; this.sum = null; this.checked = false; if (this.state !== 'start') this.state = 'moving'; return ev; }
      this.still++;
      if (this.still < 3) return ev;
      if (!this.sum) { this.sum = new Float32Array(rgba.length); this.nsum = 0; }
      for (let i = 0; i < rgba.length; i++) this.sum[i] += rgba[i];
      if (++this.nsum < 3) return ev;
      const cur = new Uint8ClampedArray(rgba.length); for (let i = 0; i < cur.length; i++) cur[i] = this.sum[i] / this.nsum;
      this.sum = null;
      if (!this.ref) { this.ref = this.empty = cur; this.state = 'ready'; return [{ type: 'ready' }]; }
      const { w, h, H, cam } = this;
      if (this.sync) { this.sync = false; this.ref = cur; this.old = this.count ? difference(cur, this.empty, w, h, 1) : null; this.state = this.count >= 3 ? 'full' : 'ready'; return ev; }
      const r = findDarts(cur, this.ref, w, h, H, { cam, empty: this.count ? this.empty : null, old: this.old, noise: this.noise, expect: this.expect() }); // immer nur ein Pfeil je Wurf
      if (r.changed > 0.22) { // jemand steht davor oder die Kamera wurde verschoben
        this.state = 'blocked'; if (++this.blocked === 25) ev.push({ type: 'moved' }); return ev;
      }
      this.blocked = 0;
      if (this.count) {
        const de = difference(cur, this.empty, w, h, 1), left = components(de, w, h, 14, 30).filter(c => c.length * r.mm * r.mm > 12).reduce((s, c) => s + c.length, 0) * r.mm * r.mm;
        if (left < 110) { this.ref = this.empty = cur; this.count = 0; this.old = null; this.pulling = false; this.state = 'ready'; return [{ type: 'takeout' }]; }
      }
      if (r.removed > 60 && (!r.darts.length || r.removed > 0.7 * r.darts[0].area)) { this.state = 'pulling'; if (this.pulling++ > 8 && this.count < 3) { this.ref = cur; this.pulling = false; } return ev; }
      if (this.count >= 3) { this.state = 'full'; return ev; }
      if (r.darts.length) {
        for (const d of r.darts) { this.count++; if (!d.hidden) { this.sizes.push(d.size); if (this.sizes.length > 9) this.sizes.shift(); } ev.push({ type: 'dart', dart: d, before: this.ref, after: cur }); }
        this.ref = cur; this.old = difference(cur, this.empty, w, h, 1);
      } else if (r.changed < 0.0004) { this.ref = cur; if (!this.count) this.empty = cur; } // langsame Lichtänderung mitnehmen
      this.state = this.count >= 3 ? 'full' : 'ready';
      return ev;
    }
  }

  const api = { R, SEG, CAL_PTS, CAL_DEG, polar, scoreAt, wireDistance, homography, fromCorners, apply, invert, cropH, pose, cropPose, findBoard, snapBoard, findDarts, difference, components, Detector };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.DartVision = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
