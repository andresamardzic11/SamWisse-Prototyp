/* Spiellogik X01 (301/501/701), ohne Oberfläche. Ein Pfeil: { n: Feld 0-20 oder 25, m: 0-3 }. */
(function (root) {
  'use strict';
  const points = d => d.n * d.m;
  const label = d => !d.m || !d.n ? 'Daneben' : d.n === 25 ? (d.m === 2 ? 'Bull' : '25') : ['', '', 'D', 'T'][d.m] + d.n;
  const spoken = d => !d.m || !d.n ? 'Daneben' : d.n === 25 ? (d.m === 2 ? 'Bullseye' : '25') : ['', '', 'Doppel ', 'Triple '][d.m] + d.n;

  class Game {
    constructor(cfg) {
      this.cfg = Object.assign({ start: 501, doubleOut: true, names: ['Spieler 1'] }, cfg);
      this.players = this.cfg.names.map(name => ({ name, score: this.cfg.start, legs: 0, darts: 0, scored: 0, best: 0, last: null }));
      this.cur = 0; this.first = 0; this.leg = 1; this.darts = []; this.past = [];
    }
    get player() { return this.players[this.cur]; }
    /* Stand der laufenden Aufnahme */
    status() {
      let left = this.player.score, sum = 0;
      for (let i = 0; i < this.darts.length; i++) {
        const d = this.darts[i]; left -= points(d); sum += points(d);
        const dbl = !this.cfg.doubleOut || d.m === 2;
        if (left === 0 && dbl) return { left: 0, sum, win: true, bust: false, done: true, used: i + 1 };
        if (left < 0 || left === 0 || (this.cfg.doubleOut && left === 1)) return { left: this.player.score, sum: 0, win: false, bust: true, done: true, used: i + 1 };
      }
      return { left, sum, win: false, bust: false, done: this.darts.length >= 3, used: this.darts.length };
    }
    save() { const { past, ...rest } = this; this.past.push(JSON.stringify(rest)); if (this.past.length > 60) this.past.shift(); }
    undo() { const s = this.past.pop(); if (!s) return false; Object.assign(this, JSON.parse(s)); return true; }
    add(d) { if (this.status().done) return false; this.save(); this.darts.push({ ...d }); return true; }
    set(i, d) { if (i > this.darts.length || i > 2) return false; this.save(); this.darts[i] = { ...d }; const u = this.status(); this.darts.length = Math.min(this.darts.length, u.used); return true; }
    remove(i) { if (!this.darts[i]) return false; this.save(); this.darts.splice(i, 1); return true; }
    /* Aufnahme abschließen, gibt Ergebnis zurück */
    finish() {
      const s = this.status(), p = this.player; this.save();
      p.darts += s.win || s.bust ? s.used : 3; p.scored += s.sum; p.best = Math.max(p.best, s.sum); p.last = s.bust ? 'Überworfen' : String(s.sum); p.score = s.left; this.darts = [];
      if (s.win) { p.legs++; this.leg++; this.first = (this.first + 1) % this.players.length; this.cur = this.first; this.players.forEach(q => { q.score = this.cfg.start; q.last = null; }); return { ...s, winner: p.name }; }
      this.cur = (this.cur + 1) % this.players.length; return s;
    }
    average(p) { return p.darts ? p.scored / p.darts * 3 : 0; }
    toJSON() { return { ...this }; }
    static from(o) { return Object.assign(Object.create(Game.prototype), o); }
  }

  /* Vorschlag zum Auschecken */
  const DBL = [20, 16, 18, 12, 10, 8, 14, 6, 4, 2, 24, 19, 17, 15, 13, 11, 9, 7, 5, 3, 1].filter(n => n <= 20);
  const last = (r, dbl) => {
    if (r === 50) return { n: 25, m: 2 };
    if (r % 2 === 0 && r <= 40 && r > 0) return { n: r / 2, m: 2 };
    if (!dbl) { if (r <= 20 && r > 0) return { n: r, m: 1 }; if (r === 25) return { n: 25, m: 1 }; if (r % 3 === 0 && r <= 60 && r > 0) return { n: r / 3, m: 3 }; }
    return null;
  };
  const FIRST = [...[20, 19, 18, 17, 16, 15, 14, 13, 12, 11, 10].map(n => ({ n, m: 3 })), { n: 25, m: 2 }, { n: 25, m: 1 }];
  const SINGLE = [20, 19, 18, 17, 16, 15, 14, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1].map(n => ({ n, m: 1 }));
  function checkout(left, darts, dbl = true) {
    if (left < (dbl ? 2 : 1) || darts < 1 || left > 180) return null;
    const one = last(left, dbl); if (one && !(left === 50 && darts > 1)) return [one];
    if (darts > 1) {
      let best = null;
      for (const f of [...SINGLE, ...FIRST]) {
        const e = last(left - points(f), dbl); if (!e) continue;
        const cost = (f.m === 1 ? 0 : f.m === 3 ? 8 : 14) + (e.n === 25 ? 12 : DBL.indexOf(e.n)) - (f.m === 3 ? f.n / 10 : 0);
        if (!best || cost < best.cost) best = { cost, way: [f, e] };
      }
      if (best) return best.way;
      if (one) return [one];
    }
    if (darts > 2) for (const f of [...FIRST, ...SINGLE]) { const e = checkout(left - points(f), 2, dbl); if (e && e.length <= 2) return [f, ...e]; }
    return null;
  }
  const api = { Game, points, label, spoken, checkout };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.DartGame = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
