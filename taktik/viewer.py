"""Schritt 7: Taktiktafel als eigenständige HTML-Datei (läuft offline in jedem Browser).

Erzeugt tactics_board.html im Run-Ordner – Daten sind eingebettet, kein Server nötig.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

CODES = {("A", "player"): 0, ("B", "player"): 1, ("A", "goalkeeper"): 2, ("B", "goalkeeper"): 3}
REF, UNKNOWN = 4, 5


def build_data(df: pd.DataFrame, teams: dict, title: str) -> dict:
    frames = sorted(df.frame.unique())
    index = {f: i for i, f in enumerate(frames)}
    times = df.groupby("frame").time_s.first().reindex(frames).round(2).tolist()
    players: list[list] = [[] for _ in frames]
    for r in df.itertuples():
        team = r.team if isinstance(r.team, str) else ""
        code = REF if r.role == "referee" else CODES.get((team, r.role), UNKNOWN)
        players[index[r.frame]] += [int(r.track_id), code, int(round(r.x * 10)), int(round(r.y * 10))]
    return dict(title=title, pitch=teams["pitch"], fps=teams["fps"],
                colors=teams["team_colors"], t=times, p=players)


def run(run_dir: str, title: str | None = None) -> Path:
    out = Path(run_dir)
    df = pd.read_csv(out / "tracks.csv")
    teams = json.loads((out / "teams.json").read_text(encoding="utf-8"))
    data = build_data(df, teams, title or out.name)
    html = TEMPLATE.replace("__DATA__", json.dumps(data, separators=(",", ":"))) \
                   .replace("__TITLE__", data["title"])
    path = out / "tactics_board.html"
    path.write_text(html, encoding="utf-8")
    print(f"Taktiktafel: {path}  ({len(data['t'])} Frames) – im Browser öffnen")
    return path


TEMPLATE = r"""<!doctype html>
<html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Taktiktafel – __TITLE__</title>
<style>
:root{--bg:#14181c;--panel:#1f262d;--fg:#e8edf2;--muted:#9aa7b4;--accent:#4fb3ff}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.4 system-ui,Segoe UI,Roboto,sans-serif}
header{display:flex;gap:16px;align-items:baseline;padding:12px 16px;flex-wrap:wrap}
h1{font-size:17px;margin:0;font-weight:600}
.legend{display:flex;gap:14px;flex-wrap:wrap;color:var(--muted)}
.legend span{display:inline-flex;align-items:center;gap:6px}
.dot{width:12px;height:12px;border-radius:50%;border:2px solid #111;display:inline-block}
.sq{border-radius:2px}
main{padding:0 16px 16px}
canvas{width:100%;display:block;border-radius:8px;background:#2f6f3a}
.controls{display:flex;gap:10px;align-items:center;margin-top:10px;flex-wrap:wrap;
  background:var(--panel);padding:10px 12px;border-radius:8px}
button,select{background:#2b343d;color:var(--fg);border:1px solid #3a4652;border-radius:6px;
  padding:6px 12px;font:inherit;cursor:pointer}
button:hover{border-color:var(--accent)}
#play{min-width:84px}
#slider{flex:1;min-width:160px;accent-color:var(--accent)}
#time{font-variant-numeric:tabular-nums;min-width:120px;text-align:right}
label{color:var(--muted);display:inline-flex;gap:5px;align-items:center;cursor:pointer}
.hint{color:var(--muted);font-size:12px;margin-top:8px}
</style></head><body>
<header><h1>Taktiktafel – __TITLE__</h1><div class="legend" id="legend"></div></header>
<main>
<canvas id="c"></canvas>
<div class="controls">
  <button id="play">▶ Play</button>
  <input type="range" id="slider" min="0" value="0" step="0.01">
  <span id="time">00:00</span>
  <select id="speed"><option>0.5</option><option selected>1</option><option>2</option><option>4</option><option>8</option><option>16</option></select>
  <label><input type="checkbox" id="trails" checked> Laufwege (4 s)</label>
  <label><input type="checkbox" id="ids"> IDs</label>
</div>
<div class="hint">Leertaste = Play/Pause · ←/→ = 5 s springen · Klick auf die Zeitleiste = springen</div>
</main>
<script>
const D = __DATA__;
const L = D.pitch.length, W = D.pitch.width, M = 3;
const COL = [D.colors.A, D.colors.B, D.colors.A, D.colors.B, "#f5d000", "#9a9a9a"];
const NAMES = ["Team A", "Team B", "Torwart A", "Torwart B", "Schiedsrichter", "unklar"];
const N = D.t.length;
const isDark = hex => { const n = parseInt(hex.slice(1), 16); return ((n >> 16) * 0.3 + ((n >> 8) & 255) * 0.59 + (n & 255) * 0.11) < 80; };
const cv = document.getElementById("c"), ctx = cv.getContext("2d");
const slider = document.getElementById("slider"), timeEl = document.getElementById("time");
slider.max = N - 1;

// Frames in Maps umwandeln: id -> [code, x, y]
const F = D.p.map(a => { const m = new Map(); for (let i = 0; i < a.length; i += 4) m.set(a[i], [a[i+1], a[i+2]/10, a[i+3]/10]); return m; });

document.getElementById("legend").innerHTML = NAMES.map((n, i) =>
  `<span><i class="dot ${i===2||i===3?'sq':''}" style="background:${COL[i]}"></i>${n}</span>`).join("");

let scale = 10;
function resize() {
  const w = cv.clientWidth, dpr = window.devicePixelRatio || 1;
  scale = w / (L + 2*M);
  cv.width = Math.round(w * dpr); cv.height = Math.round((W + 2*M) * scale * dpr);
  cv.style.height = ((W + 2*M) * scale) + "px";
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  draw();
}
const X = x => (x + M) * scale, Y = y => (y + M) * scale;

function drawPitch() {
  const w = (L + 2*M) * scale, h = (W + 2*M) * scale;
  ctx.fillStyle = "#2f6f3a"; ctx.fillRect(0, 0, w, h);
  ctx.fillStyle = "#337a3f";
  for (let k = 0; k < 12; k += 2) ctx.fillRect(X(k*L/12), Y(0), L/12*scale, W*scale);
  ctx.strokeStyle = "rgba(255,255,255,.85)"; ctx.lineWidth = Math.max(1, 0.12*scale);
  const line = pts => { ctx.beginPath(); pts.forEach(([x,y],i)=> i?ctx.lineTo(X(x),Y(y)):ctx.moveTo(X(x),Y(y))); ctx.stroke(); };
  line([[0,0],[L,0],[L,W],[0,W],[0,0]]); line([[L/2,0],[L/2,W]]);
  const cy = W/2;
  ctx.beginPath(); ctx.arc(X(L/2), Y(cy), 9.15*scale, 0, 2*Math.PI); ctx.stroke();
  for (const [x0, s] of [[0,1],[L,-1]]) {
    line([[x0,cy-20.16],[x0+s*16.5,cy-20.16],[x0+s*16.5,cy+20.16],[x0,cy+20.16]]);
    line([[x0,cy-9.16],[x0+s*5.5,cy-9.16],[x0+s*5.5,cy+9.16],[x0,cy+9.16]]);
    const a = Math.acos(5.5/9.15), c = s > 0 ? 0 : Math.PI;
    ctx.beginPath(); ctx.arc(X(x0+s*11), Y(cy), 9.15*scale, c-a, c+a); ctx.stroke();
    ctx.fillStyle = "rgba(255,255,255,.85)";
    ctx.beginPath(); ctx.arc(X(x0+s*11), Y(cy), 0.25*scale, 0, 2*Math.PI); ctx.fill();
    ctx.strokeStyle = "rgba(255,255,255,.6)";
    ctx.strokeRect(s > 0 ? X(x0-1.5) : X(x0), Y(cy-3.66), 1.5*scale, 7.32*scale);
    ctx.strokeStyle = "rgba(255,255,255,.85)";
  }
  ctx.beginPath(); ctx.arc(X(L/2), Y(cy), 0.25*scale, 0, 2*Math.PI); ctx.fill();
}

// Position eines Spielers zur (gebrochenen) Frame-Zeit f, linear interpoliert
function stateAt(f) {
  const i = Math.floor(f), a = f - i, A = F[i], B = F[Math.min(i+1, N-1)];
  const out = [];
  for (const [id, p] of A) {
    const q = B.get(id);
    out.push(q ? [id, p[0], p[1] + (q[1]-p[1])*a, p[2] + (q[2]-p[2])*a] : [id, p[0], p[1], p[2]]);
  }
  return out;
}

function drawTrails(f) {
  const n = Math.round(4 * D.fps), i = Math.floor(f);
  const paths = new Map();
  for (let k = Math.max(0, i - n); k <= i; k++)
    for (const [id, p] of F[k]) { if (!paths.has(id)) paths.set(id, [p[0], []]); paths.get(id)[1].push([p[1], p[2]]); }
  ctx.lineWidth = Math.max(1, 0.25*scale); ctx.lineCap = "round"; ctx.lineJoin = "round";
  for (const [id, [code, pts]] of paths) {
    if (pts.length < 2 || code === 5) continue;
    ctx.strokeStyle = COL[code]; ctx.globalAlpha = 0.45;
    ctx.beginPath(); pts.forEach(([x,y],j)=> j?ctx.lineTo(X(x),Y(y)):ctx.moveTo(X(x),Y(y))); ctx.stroke();
  }
  ctx.globalAlpha = 1;
}

let cur = 0, playing = false, last = null;
function draw() {
  drawPitch();
  if (document.getElementById("trails").checked) drawTrails(cur);
  const showIds = document.getElementById("ids").checked, r = Math.max(4, 0.9*scale);
  for (const [id, code, x, y] of stateAt(cur)) {
    // dunkle Teams bekommen einen hellen Rand, damit sie auf dem Rasen sichtbar bleiben
    ctx.fillStyle = COL[code]; ctx.strokeStyle = isDark(COL[code]) ? "#e8e8e8" : "#111"; ctx.lineWidth = 2;
    ctx.beginPath();
    if (code === 2 || code === 3) ctx.rect(X(x)-r, Y(y)-r, 2*r, 2*r); else ctx.arc(X(x), Y(y), r, 0, 2*Math.PI);
    ctx.fill(); ctx.stroke();
    if (showIds) { ctx.fillStyle = "#fff"; ctx.font = `${Math.max(9, 0.9*scale)}px system-ui`; ctx.fillText(id, X(x)+r+1, Y(y)-r); }
  }
  const t = D.t[Math.floor(cur)] ?? 0;
  timeEl.textContent = `${String(Math.floor(t/60)).padStart(2,"0")}:${(t%60).toFixed(1).padStart(4,"0")}`;
}

function tick(ts) {
  if (!playing) return;
  if (last !== null) {
    cur += (ts - last) / 1000 * D.fps * parseFloat(document.getElementById("speed").value);
    if (cur >= N - 1) { cur = N - 1; setPlaying(false); }
    slider.value = cur;
  }
  last = ts; draw();
  requestAnimationFrame(tick);
}
function setPlaying(p) {
  playing = p; last = null;
  document.getElementById("play").textContent = p ? "❚❚ Pause" : "▶ Play";
  if (p) { if (cur >= N - 1) cur = 0; requestAnimationFrame(tick); }
}
document.getElementById("play").onclick = () => setPlaying(!playing);
slider.oninput = () => { cur = parseFloat(slider.value); draw(); };
for (const id of ["trails", "ids"]) document.getElementById(id).onchange = draw;
document.addEventListener("keydown", e => {
  if (e.code === "Space") { e.preventDefault(); setPlaying(!playing); }
  if (e.code === "ArrowRight" || e.code === "ArrowLeft") {
    cur = Math.min(N-1, Math.max(0, cur + (e.code === "ArrowRight" ? 5 : -5) * D.fps)); slider.value = cur; draw();
  }
});
window.addEventListener("resize", resize);
resize();
</script></body></html>
"""
