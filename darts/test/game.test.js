/* node --test test/ */
'use strict';
const test = require('node:test'), assert = require('node:assert');
const { Game, points, label, checkout } = require('../game.js'), V = require('../vision.js');
const d = s => s === '0' ? { n: 0, m: 0 } : s === 'BULL' ? { n: 25, m: 2 } : { m: s[0] === 'T' ? 3 : s[0] === 'D' ? 2 : 1, n: +s.replace(/\D/g, '') };
const turn = (g, ...a) => { a.forEach(x => g.add(d(x))); return g.finish(); };

test('Aufnahme zählt und wechselt den Spieler', () => {
  const g = new Game({ start: 501, names: ['A', 'B'] }); turn(g, 'T20', 'T20', 'T20');
  assert.equal(g.players[0].score, 321); assert.equal(g.cur, 1); assert.equal(g.average(g.players[0]), 180);
});
test('Überworfen setzt zurück: unter 0, Rest 1, 0 ohne Doppel', () => {
  for (const [start, ...a] of [[40, '20', '20'], [41, 'D20'], [30, 'T20']]) { const g = new Game({ start, names: ['A'] }); a.forEach(x => g.add(d(x))); const s = g.status(); assert.ok(s.bust, start + ' ' + a); g.finish(); assert.equal(g.players[0].score, start); }
});
test('Doppel-Aus gewinnt, nächstes Leg beginnt mit dem anderen Spieler', () => {
  const g = new Game({ start: 100, names: ['A', 'B'] }); const r = turn(g, 'T20', 'D20');
  assert.equal(r.winner, 'A'); assert.equal(g.players[0].legs, 1); assert.equal(g.players[0].score, 100); assert.equal(g.cur, 1);
});
test('Ohne Doppel-Aus reicht ein einfaches Feld', () => { const g = new Game({ start: 20, doubleOut: false, names: ['A'] }); g.add(d('20')); assert.ok(g.status().win); });
test('Nach Überworfen oder drei Pfeilen wird nichts mehr gezählt', () => { const g = new Game({ start: 501, names: ['A'] }); ['1', '1', '1'].forEach(x => g.add(d(x))); assert.equal(g.add(d('1')), false); });
test('Korrigieren und Zurück', () => {
  const g = new Game({ start: 501, names: ['A', 'B'] }); g.add(d('5')); g.set(0, d('T20')); assert.equal(g.status().left, 441); g.undo(); assert.equal(g.status().left, 496);
  g.finish(); assert.equal(g.cur, 1); g.undo(); assert.equal(g.cur, 0); assert.equal(g.darts.length, 1);
});
test('Spielstand übersteht Speichern und Laden', () => { const g = new Game({ start: 501, names: ['A', 'B'] }); turn(g, 'T20', '5', '1'); const h = Game.from(JSON.parse(JSON.stringify(g))); assert.equal(h.players[0].score, 435); h.undo(); assert.equal(h.cur, 0); });
test('Checkout-Vorschläge sind immer gültig', () => {
  const none = []; for (let r = 2; r <= 180; r++) { const c = checkout(r, 3); if (!c) { none.push(r); continue; } assert.equal(c.reduce((s, x) => s + points(x), 0), r); assert.equal(c.at(-1).m, 2); assert.ok(c.length <= 3); }
  assert.deepEqual(none.filter(r => r <= 170), [159, 162, 163, 165, 166, 168, 169]); assert.equal(label(checkout(170, 3)[2]), 'Bull'); assert.equal(checkout(40, 1).length, 1);
});
test('Punkte aus der Lage auf der Scheibe', () => {
  const at = (r, deg) => { const s = V.scoreAt(...V.polar(r, deg)); return `${s.m}x${s.n}`; };
  assert.equal(at(0, 0), '2x25'); assert.equal(at(10, 50), '1x25'); assert.equal(at(103, 0), '3x20'); assert.equal(at(166, 90), '2x6'); assert.equal(at(103, 180), '3x3'); assert.equal(at(130, 270), '1x11'); assert.equal(at(130, 351.5), '1x20'); assert.equal(at(130, 350.5), '1x5'); assert.equal(at(171, 0), '0x0');
});
