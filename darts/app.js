/* Oberfläche: Kamera, Ausrichten, Spielanzeige, Korrektur */
{
  const V = DartVision, { Game, label, spoken, checkout } = DartGame, $ = id => document.getElementById(id);
  const store = { get(k) { try { return JSON.parse(localStorage.getItem('dz.' + k)); } catch { return null; } }, set(k, v) { try { localStorage.setItem('dz.' + k, JSON.stringify(v)); } catch { /* privater Modus */ } } };
  const vid = $('vid'), full = document.createElement('canvas'), work = document.createElement('canvas');
  const fctx = full.getContext('2d', { willReadFrequently: true }), wctx = work.getContext('2d', { willReadFrequently: true });
  let stream = null, game = null, det = null, roi = null, pts = null, camera = false, voice = true, timer = 0, slot = 0, marks = [], shots = [], reports = [], lock = null, view = 'setup', downloads = null;

  /* ---------- Scheibe zum Antippen ---------- */
  function board() {
    const P = (r, d) => V.polar(r, d).map(v => v.toFixed(2)).join(' '), arc = (a, b, d0, d1) => `M${P(b, d0)}A${b} ${b} 0 0 1 ${P(b, d1)}L${P(a, d1)}A${a} ${a} 0 0 0 ${P(a, d0)}Z`;
    let s = `<circle r="225" fill="#14110f" data-n="0" data-m="0"/>`; const R = V.R;
    V.SEG.forEach((n, i) => {
      const a = i * 18 - 9, b = a + 18, dark = i % 2 === 0, c = dark ? '#1f1b18' : '#ead9b2', k = dark ? '#c62b36' : '#1f7f4a';
      for (const [r0, r1, m, f] of [[R.bullOut, R.triIn, 1, c], [R.triIn, R.triOut, 3, k], [R.triOut, R.dblIn, 1, c], [R.dblIn, R.dblOut, 2, k]]) s += `<path d="${arc(r0, r1, a, b)}" fill="${f}" stroke="#a9a49b" stroke-width=".8" data-n="${n}" data-m="${m}"/>`;
      const [x, y] = V.polar(196, i * 18); s += `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" fill="#f0e2c2" font-size="30" font-weight="700" font-family="Barlow Condensed,Arial Narrow,Arial" text-anchor="middle" dominant-baseline="central" pointer-events="none">${n}</text>`;
    });
    return `<svg viewBox="-226 -226 452 452" role="group" aria-label="Dartscheibe zum Antippen">${s}<circle r="15.9" fill="#1f7f4a" stroke="#a9a49b" stroke-width=".8" data-n="25" data-m="1"/><circle r="6.35" fill="#c62b36" stroke="#a9a49b" stroke-width=".8" data-n="25" data-m="2"/></svg>`;
  }
  /* Finger treffen Ringe schlecht: Doppel und Triple bekommen beim Tippen etwas mehr Fläche */
  function tapped(svg, e) {
    const q = svg.createSVGPoint(); q.x = e.clientX; q.y = e.clientY; const p = q.matrixTransform(svg.getScreenCTM().inverse()), r = Math.hypot(p.x, p.y);
    let t = r; if (r > 91 && r < 115) t = 103; else if (r > 153 && r < 179) t = 166; else if (r < 9) t = 0; else if (r < 21) t = 11;
    const k = r ? t / r : 0; return V.scoreAt(p.x * k, p.y * k);
  }
  $('pic').innerHTML = board(); $('fixb').innerHTML = board();

  /* ---------- Ansage ---------- */
  function say(t) { if (!voice || !('speechSynthesis' in window)) return; try { const u = new SpeechSynthesisUtterance(t); u.lang = 'de-DE'; u.rate = 1.1; speechSynthesis.speak(u); } catch { /* keine Stimme */ } }

  function show(v) { view = v; for (const id of ['setup', 'cal', 'play']) $(id).hidden = id !== v; }
  function message(t) { $('msg').hidden = !t; $('msg').textContent = t || ''; if (t) { show('setup'); $('msg').scrollIntoView({ block: 'center' }); } }

  /* ---------- Start ---------- */
  function readForm() {
    const names = $('names').value.split(',').map(s => s.trim().slice(0, 18)).filter(Boolean).slice(0, 6), cfg = { start: +document.querySelector('[name=start]:checked').value, doubleOut: $('dbl').checked, names: names.length ? names : ['Spieler 1'] };
    voice = $('voice').checked; store.set('cfg', { ...cfg, voice }); return cfg;
  }
  const saved = store.get('cfg');
  if (saved) { const r = document.querySelector(`[name=start][value="${+saved.start}"]`); if (r) r.checked = true; $('dbl').checked = !!saved.doubleOut; $('voice').checked = saved.voice !== false; if (Array.isArray(saved.names)) $('names').value = saved.names.join(', '); }
  const old = store.get('game'); let resume = false;
  if (old && old.players) $('resume').hidden = false;

  $('form').addEventListener('submit', async e => {
    e.preventDefault(); const cfg = readForm(); say(' '); message('');
    if (!resume || !game) game = new Game(cfg); resume = false; await startCamera();
  });
  $('manual').addEventListener('click', () => { const cfg = readForm(); if (!resume || !game) game = new Game(cfg); resume = false; camera = false; play(); });
  $('resume').addEventListener('click', () => { game = Game.from(old); voice = $('voice').checked; resume = true; $('resume').hidden = true; message('Spiel geladen. Wähle jetzt, ob du mit oder ohne Kamera weiterspielst.'); });

  async function startCamera() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return message('Dieser Browser gibt die Kamera hier nicht frei. Öffne die Seite in Safari oder Chrome, oder zähle ohne Kamera.');
    $('go').disabled = true;
    try {
      stop(); stream = await navigator.mediaDevices.getUserMedia({ audio: false, video: { facingMode: { ideal: 'environment' }, width: { ideal: 1920 }, height: { ideal: 1080 } } });
      vid.srcObject = stream; await vid.play(); camera = true; stream.getVideoTracks()[0].addEventListener('ended', () => { if (view !== 'setup') { stop(); message('Die Kamera wurde beendet. Starte sie neu, dein Spielstand ist gespeichert.'); $('resume').hidden = true; resume = true; } });
      try { lock = await navigator.wakeLock.request('screen'); } catch { lock = null; }
      calibrate(true);
    } catch (err) {
      message(['NotAllowedError', 'SecurityError', 'InvalidStateError'].includes(err.name) ? 'Die Kamera ist noch nicht erlaubt. Falls du eben zugestimmt hast, tippe noch einmal auf „Kamera starten“. In der Claude-App geht die Kamera nicht: Öffne den Link in Safari oder Chrome.'
        : err.name === 'NotFoundError' ? 'Keine Kamera gefunden. Du kannst ohne Kamera zählen.' : err.name === 'NotReadableError' ? 'Die Kamera wird gerade von einer anderen App benutzt. Schließe sie und versuche es noch einmal.' : `Die Kamera ließ sich nicht starten (${err.name}). Lade die Seite neu und versuche es noch einmal.`);
    } finally { $('go').disabled = false; }
  }
  function stop() { clearTimeout(timer); if (stream) stream.getTracks().forEach(t => t.stop()); stream = null; vid.srcObject = null; camera = false; det = null; if (lock) { lock.release().catch(() => {}); lock = null; } }
  document.addEventListener('visibilitychange', async () => { if (!document.hidden && camera) { try { lock = await navigator.wakeLock.request('screen'); } catch { lock = null; } vid.play().catch(() => {}); } });

  /* ---------- Ausrichten ---------- */
  const cal = $('calc'), cctx = cal.getContext('2d'); let drag = -1, busy = false, tries = 0;
  function grab() { const w = vid.videoWidth, h = vid.videoHeight; if (!w) return null; if (full.width !== w || full.height !== h) { full.width = w; full.height = h; } fctx.drawImage(vid, 0, 0); return fctx.getImageData(0, 0, w, h); }
  const fitBox = (cw, ch, w, h) => { const s = Math.min(cw / w, ch / h); return { s, x: (cw - w * s) / 2, y: (ch - h * s) / 2 }; };
  function sizeCanvas(c) { const d = Math.min(2, devicePixelRatio || 1), w = Math.round(c.clientWidth * d), h = Math.round(c.clientHeight * d); if (c.width !== w || c.height !== h) { c.width = w; c.height = h; } return d; }
  function grid(ctx, H, f, width, color) {
    const p = (x, y) => { const q = V.apply(H, x, y); return [q[0] * f.s + f.x, q[1] * f.s + f.y]; };
    ctx.strokeStyle = color; ctx.lineWidth = width; ctx.beginPath();
    for (const r of [V.R.bullIn, V.R.bullOut, V.R.triIn, V.R.triOut, V.R.dblIn, V.R.dblOut]) for (let i = 0; i <= 72; i++) { const q = p(...V.polar(r, i * 5)); i ? ctx.lineTo(...q) : ctx.moveTo(...q); }
    for (let i = 0; i < 20; i++) { ctx.moveTo(...p(...V.polar(V.R.bullOut, i * 18 - 9))); ctx.lineTo(...p(...V.polar(V.R.dblOut, i * 18 - 9))); }
    ctx.stroke(); return p;
  }
  function calibrate(search) { show('cal'); det = null; clearTimeout(timer); $('calok').disabled = !pts; tries = 0; if (search) { pts = null; busy = true; setTimeout(find, 900); } drawCal(); }
  function drawCal() {
    if (view !== 'cal') return;
    const d = sizeCanvas(cal), w = vid.videoWidth, h = vid.videoHeight; cctx.fillStyle = '#000'; cctx.fillRect(0, 0, cal.width, cal.height);
    if (w) {
      const f = fitBox(cal.width, cal.height, w, h); cctx.drawImage(vid, f.x, f.y, w * f.s, h * f.s);
      if (pts) {
        const H = V.fromCorners(pts); grid(cctx, H, f, 1.5 * d, 'rgba(60,220,255,.95)');
        pts.forEach((p, i) => { const x = p[0] * f.s + f.x, y = p[1] * f.s + f.y; cctx.beginPath(); cctx.arc(x, y, (i === drag ? 26 : 15) * d, 0, 7); cctx.strokeStyle = '#fff'; cctx.lineWidth = 3 * d; cctx.stroke(); });
        if (drag >= 0) { // Lupe, weil der Finger die Stelle verdeckt
          const r = 62 * d, q = pts[drag], z = 3.2 * f.s, right = q[0] * f.s + f.x < cal.width / 2, lx = right ? cal.width - r - 10 * d : r + 10 * d, ly = r + 10 * d;
          cctx.save(); cctx.beginPath(); cctx.arc(lx, ly, r, 0, 7); cctx.clip(); cctx.drawImage(vid, lx - q[0] * z, ly - q[1] * z, w * z, h * z); cctx.strokeStyle = '#3cdcff'; cctx.lineWidth = d; cctx.beginPath(); cctx.moveTo(lx - r, ly); cctx.lineTo(lx + r, ly); cctx.moveTo(lx, ly - r); cctx.lineTo(lx, ly + r); cctx.stroke(); cctx.restore();
        }
      }
    }
    requestAnimationFrame(drawCal);
  }
  function verdict(ok) {
    const H = pts && V.fromCorners(pts); $('calok').disabled = !H;
    if (!ok) { $('calh').textContent = 'Scheibe nicht sicher gefunden'; $('calt').textContent = 'Zieh die vier Kreise auf die Außenkante des Doppelrings: links neben der 20, über der 6, rechts neben der 3 und unter der 11. Mehr Licht oder ein anderer Winkel hilft auch.'; return; }
    const t = V.pose(H, full.width, full.height).tilt;
    $('calh').textContent = t < 20 ? 'Kamera steht zu frontal' : t > 58 ? 'Kamera steht sehr schräg' : 'Scheibe gefunden';
    $('calt').textContent = t < 20 ? `Nur etwa ${Math.round(t)} Grad schräg. Stell das Handy weiter zur Seite, sonst verdecken die Flights die Spitzen. Danach „Neu suchen“.` : t > 58 ? 'Stell das Handy etwas mehr nach vorn, dann werden die Treffer genauer.' : 'Liegt das Gitter genau auf den Drähten? Wenn nicht, zieh die Kreise zurecht. Es darf kein Pfeil stecken.';
  }
  function find() {
    if (view !== 'cal') return; const im = grab(); if (!im) { setTimeout(find, 300); return; }
    const r = V.findBoard(im.data, im.width, im.height), w = im.width, h = im.height;
    if (r && r.ok) { pts = r.pts; busy = false; verdict(true); }
    else if (++tries < 3) setTimeout(find, 700);
    else { busy = false; const m = Math.min(w, h) * 0.36; pts = V.CAL_PTS.map(p => [w / 2 + p[0] / V.R.dblOut * m, h / 2 + p[1] / V.R.dblOut * m]); verdict(false); }
  }
  $('calfind').addEventListener('click', () => { if (busy) return; $('calh').textContent = 'Scheibe wird gesucht'; $('calt').textContent = 'Zieh alle Pfeile aus der Scheibe und halte das Handy ruhig.'; busy = true; tries = 0; pts = null; $('calok').disabled = true; setTimeout(find, 60); });
  $('calback').addEventListener('click', () => { stop(); show('setup'); });
  $('calok').addEventListener('click', () => { startDetector(); play(); });
  const calPos = e => { const b = cal.getBoundingClientRect(), d = cal.width / b.width, f = fitBox(cal.width, cal.height, vid.videoWidth, vid.videoHeight); return { x: ((e.clientX - b.left) * d - f.x) / f.s, y: ((e.clientY - b.top) * d - f.y) / f.s, reach: 44 * d / f.s }; };
  let off = [0, 0];
  cal.addEventListener('pointerdown', e => { if (!pts || busy) return; const p = calPos(e); let best = p.reach; pts.forEach((q, i) => { const l = Math.hypot(q[0] - p.x, q[1] - p.y); if (l < best) { best = l; drag = i; off = [q[0] - p.x, q[1] - p.y]; } }); if (drag >= 0) cal.setPointerCapture(e.pointerId); });
  cal.addEventListener('pointermove', e => { if (drag < 0) return; const p = calPos(e); pts[drag] = [p.x + off[0], p.y + off[1]]; });
  const drop = () => { if (drag < 0) return; drag = -1; const im = grab(); if (!im) return; const r = V.snapBoard(im.data, im.width, im.height, pts), far = Math.max(...r.pts.map((p, i) => Math.hypot(p[0] - pts[i][0], p[1] - pts[i][1]))); const good = r.ok && far < 0.15 * Math.hypot(pts[0][0] - pts[2][0], pts[0][1] - pts[2][1]); if (good) pts = r.pts; verdict(good); };
  cal.addEventListener('pointerup', drop); cal.addEventListener('pointercancel', drop);

  /* ---------- Erkennung ---------- */
  function startDetector() {
    const w = vid.videoWidth, h = vid.videoHeight, H = V.fromCorners(pts), cam = V.pose(H, w, h); let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    for (let a = 0; a < 360; a += 15) for (const [r, z] of [[205, 0], [165, 150]]) { const p = cam.project3(...V.polar(r, a), z); x0 = Math.min(x0, p[0]); x1 = Math.max(x1, p[0]); y0 = Math.min(y0, p[1]); y1 = Math.max(y1, p[1]); }
    x0 = Math.max(0, Math.floor(x0 - 10)); y0 = Math.max(0, Math.floor(y0 - 10)); x1 = Math.min(w, Math.ceil(x1 + 10)); y1 = Math.min(h, Math.ceil(y1 + 10));
    const s = Math.min(1, 800 / Math.max(x1 - x0, y1 - y0)), W = Math.round((x1 - x0) * s), Hh = Math.round((y1 - y0) * s);
    roi = { x: x0, y: y0, w: x1 - x0, h: y1 - y0, s, vw: w, vh: h }; work.width = W; work.height = Hh;
    det = new V.Detector(V.cropH(H, x0, y0, s), W, Hh, V.cropPose(cam, x0, y0, s)); marks = []; shots = [];
  }
  function tick() {
    clearTimeout(timer); if (!camera || !det || view !== 'play') return; const t = performance.now();
    if (vid.videoWidth !== roi.vw || vid.videoHeight !== roi.vh) { $('calh').textContent = 'Bild wurde gedreht'; return calibrate(true); }
    if (vid.readyState >= 2 && !$('fix').open && !$('more').open) {
      wctx.imageSmoothingQuality = 'high'; wctx.drawImage(vid, roi.x, roi.y, roi.w, roi.h, 0, 0, work.width, work.height);
      for (const e of det.feed(wctx.getImageData(0, 0, work.width, work.height).data)) handle(e);
      state(); drawCam();
    }
    timer = setTimeout(tick, Math.max(25, 110 - (performance.now() - t)));
  }
  function handle(e) {
    if (e.type === 'dart') {
      if (game.status().done) return; shots[game.darts.length] = { before: e.before, after: e.after, found: e.dart }; marks.push(e.dart);
      const { n, m, unsure, x, y } = e.dart; throwDart({ n, m, unsure, x: +x.toFixed(1), y: +y.toFixed(1) });
    } else if (e.type === 'takeout') { marks = []; if (game.darts.length) finish(); }
    else if (e.type === 'moved') { say('Kamera prüfen'); $('hint').textContent = 'Kamera verdeckt oder verschoben? Menü, dann „Kamera neu ausrichten“.'; }
  }
  function drawCam() {
    const c = $('cam'), d = sizeCanvas(c), ctx = c.getContext('2d'), f = fitBox(c.width, c.height, work.width, work.height); ctx.fillStyle = '#000'; ctx.fillRect(0, 0, c.width, c.height);
    ctx.drawImage(work, f.x, f.y, work.width * f.s, work.height * f.s); grid(ctx, det.H, f, d * 0.8, 'rgba(60,220,255,.4)');
    game.darts.forEach((q, i) => { if (q.x === undefined) return; const p = V.apply(det.H, q.x, q.y), x = p[0] * f.s + f.x, y = p[1] * f.s + f.y; ctx.beginPath(); ctx.arc(x, y, 8 * d, 0, 7); ctx.lineWidth = 3 * d; ctx.strokeStyle = q.unsure ? '#ff4b57' : '#fff'; ctx.stroke(); ctx.font = `700 ${17 * d}px Barlow Condensed, Arial Narrow, Arial`; ctx.fillStyle = '#fff'; ctx.strokeStyle = '#000'; ctx.lineWidth = 4 * d; ctx.strokeText(label(q), x + 12 * d, y - 8 * d); ctx.fillText(label(q), x + 12 * d, y - 8 * d); });
  }

  /* ---------- Spiel ---------- */
  function throwDart(d) {
    if (!game.add(d)) return; const s = game.status();
    if (s.win) say(`${spoken(d)}. Gewonnen, ${game.player.name}!`); else if (s.bust) say('Überworfen'); else if (s.done) say(`${spoken(d)}. ${s.sum} Punkte`); else say(spoken(d) + (d.unsure ? ', bitte prüfen' : ''));
    draw();
  }
  function finish() { const r = game.finish(); shots = []; if (r.winner) say('Neues Spiel'); const p = game.player, c = checkout(p.score, 3, game.cfg.doubleOut); say(`${p.name}, ${c ? 'du brauchst' : 'noch'} ${p.score}`); draw(); }
  function state() {
    const s = game.status(), e = $('state'); let t = 'Bereit', c = 'go';
    if (s.done) { t = camera ? 'Pfeile ziehen' : 'Nächster'; c = 'pull'; }
    else if (camera && det) { if (det.state === 'start') { t = 'Scheibe leer lassen'; c = ''; } else if (det.state === 'blocked') { t = 'Sicht verdeckt'; c = ''; } else if (det.state === 'moving') { t = 'Bewegung'; c = ''; } else if (det.state === 'full' || det.state === 'pulling') { t = 'Pfeile ziehen'; c = 'pull'; } }
    if (e.textContent !== t) e.textContent = t; e.className = c;
  }
  function draw() {
    const s = game.status(), p = game.player; $('who').textContent = p.name; $('left').textContent = s.win ? '0' : s.left; $('left').className = 'num' + (s.bust ? ' bust' : ''); $('sum').textContent = s.sum;
    const c = !s.done && checkout(s.left, 3 - game.darts.length, game.cfg.doubleOut);
    $('hint').textContent = s.win ? `${p.name} gewinnt das Leg!` : s.bust ? 'Überworfen, zählt nicht' : game.darts.some(d => d.unsure) ? 'Rot ist unsicher: antippen und prüfen' : c ? 'Zum Beenden: ' + c.map(label).join('  ') : '';
    for (let i = 0; i < 3; i++) { const b = $('s' + i), d = game.darts[i]; b.textContent = d ? (d.m && d.n ? label(d) : '0') : '–'; b.className = d ? (d.unsure ? 'unsure' : '') : 'empty'; b.disabled = i > game.darts.length || (!d && s.done); b.setAttribute('aria-label', d ? `Pfeil ${i + 1}: ${label(d)}, antippen zum Ändern` : `Pfeil ${i + 1} eintragen`); }
    const L = $('list'); L.replaceChildren(...game.players.map((q, i) => { const e = document.createElement('div'); if (i === game.cur) e.className = 'on'; const a = document.createElement('span'), b = document.createElement('b'), t = document.createElement('small'); a.textContent = q.name; b.textContent = q.score; t.textContent = `Legs ${q.legs}, Schnitt ${game.average(q).toFixed(1).replace('.', ',')}`; e.append(a, b, t); return e; }));
    $('next').textContent = game.players.length > 1 || s.win ? (s.win ? 'Nächstes Leg' : 'Nächster') : 'Weiter'; $('undo').disabled = !game.past.length; state(); store.set('game', game);
  }
  function play() {
    show('play'); const v = $('view'), has = v.querySelector('svg'); $('cam').hidden = !camera;
    if (!camera && !has) v.insertAdjacentHTML('beforeend', board()); if (camera && has) has.remove(); $('mcal').hidden = !camera; draw(); if (camera) tick();
  }
  $('view').addEventListener('click', e => { const s = e.target.closest('svg'); if (s && !camera) throwDart(tapped(s, e)); });
  $('next').addEventListener('click', () => { finish(); if (det) det.resync(det.count); });
  $('undo').addEventListener('click', () => { if (game.undo()) { draw(); } });

  /* ---------- Korrektur ---------- */
  function correct(d) {
    const s = shots[slot], was = game.darts[slot]; $('fix').close();
    if (s && det) { report(s, was, d); }
    if (d) game.set(slot, d); else game.remove(slot);
    if (!d) shots.splice(slot, 1); if (det) det.resync(game.darts.length); say(d ? spoken(d) : 'Entfernt'); draw();
  }
  [0, 1, 2].forEach(i => $('s' + i).addEventListener('click', () => { slot = Math.min(i, game.darts.length); $('fixh').textContent = game.darts[slot] ? `Pfeil ${slot + 1}: ${label(game.darts[slot])}. Richtig ist:` : `Pfeil ${slot + 1} eintragen`; $('fixdel').hidden = !game.darts[slot]; $('fix').showModal(); }));
  $('fixb').addEventListener('click', e => { const s = e.target.closest('svg'); if (s) correct(tapped(s, e)); });
  $('fix0').addEventListener('click', () => correct({ n: 0, m: 0 })); $('fixdel').addEventListener('click', () => correct(null)); $('fixx').addEventListener('click', () => $('fix').close());

  /* Bilder von falsch erkannten Würfen bleiben im Speicher und können auf Wunsch als Datei gesichert werden */
  function report(s, was, right) {
    const jpg = data => { const c = document.createElement('canvas'); c.width = work.width; c.height = work.height; c.getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(data), c.width, c.height), 0, 0); return c.toDataURL('image/jpeg', 0.92); };
    reports.push({ erkannt: was && label(was), richtig: right ? label(right) : 'kein Pfeil', H: det.H, w: det.w, h: det.h, px: s.found.px, vorher: jpg(s.before), nachher: jpg(s.after) }); if (reports.length > 12) reports.shift();
  }
  async function saveReports() {
    const data = JSON.stringify(reports), filename = 'dart-fehlerbilder.json';
    try { if (downloads) await downloads.save({ filename, data }); else { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([data], { type: 'application/json' })); a.download = filename; a.click(); } } catch { $('msave').textContent = 'Speichern hat nicht geklappt'; }
  }
  $('menu').addEventListener('click', () => { $('msave').hidden = !reports.length || (!!window.claude && !downloads); $('msave').textContent = `Fehlerbilder speichern (${reports.length})`; $('mvoice').textContent = voice ? 'Ansage ausschalten' : 'Ansage einschalten'; $('more').showModal(); });
  $('mx').addEventListener('click', () => $('more').close()); $('msave').addEventListener('click', saveReports);
  $('mvoice').addEventListener('click', () => { voice = !voice; $('more').close(); }); $('mcal').addEventListener('click', () => { $('more').close(); calibrate(true); });
  $('mend').addEventListener('click', () => { $('more').close(); stop(); store.set('game', null); game = null; $('resume').hidden = true; show('setup'); });
  if (window.claude && claude.use) claude.use('downloads').then(d => { downloads = d; }).catch(() => {});
}
