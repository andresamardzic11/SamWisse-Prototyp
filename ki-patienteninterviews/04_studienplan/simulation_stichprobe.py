#!/usr/bin/env python3
"""Wie genau wird das Ergebnis mit 12 Interviews? Eine Simulation mit ANGENOMMENEN Werten.

Das ist eine Planungshilfe, kein Forschungsergebnis. Alle Zahlen im Block "Annahmen"
sind gesetzt und nicht gemessen. Benötigt nur numpy.

Idee: Drei Codierende (Mensch 1, Mensch 2, KI) vergeben für jeden Textabschnitt zehn
Ja/Nein-Codes. Wir erzeugen viele künstliche Studien und schauen, wie breit der
95-%-Unsicherheitsbereich für den Unterschied "KI-Mensch minus Mensch-Mensch" ausfällt.
Ganze Interviews werden neu gezogen, weil Abschnitte einer Person zusammenhängen.
"geschätzt ±"   = halbe Breite, die eine einzelne Studie berichten würde
"tatsächlich ±" = Streuung zwischen den künstlichen Studien (zum Vergleich)
"""
import argparse
import numpy as np

# ---------------- Annahmen
HAEUFIGKEIT = np.array([0.25, 0.20, 0.15, 0.12, 0.10, 0.10, 0.08, 0.06, 0.05, 0.04])  # Anteil der Abschnitte je Code
MENSCH = dict(treffer=0.88, fehlalarm=0.015)   # ergibt etwa Kappa 0,71 zwischen zwei Menschen
KI     = dict(treffer=0.80, fehlalarm=0.035)   # ergibt etwa Kappa 0,60 zwischen KI und Mensch
STREUUNG = 0.6                                 # wie stark sich Interviews in den Themen unterscheiden
LAUNE = 0.5                                    # wie stark Treffer und Fehlalarme je Interview, Code und Person schwanken


def kappa(a, b):
    """Cohens Kappa je Code; a, b: (Abschnitte, Codes) aus 0/1."""
    po = (a == b).mean(0)
    pa, pb = a.mean(0), b.mean(0)
    pe = pa * pb + (1 - pa) * (1 - pb)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(pe < 1, (po - pe) / (1 - pe), np.nan)


def studie(rng, n_interviews, n_abschnitte):
    logit = np.log(HAEUFIGKEIT / (1 - HAEUFIGKEIT))
    daten = []
    for _ in range(n_interviews):
        p = 1 / (1 + np.exp(-(logit + rng.normal(0, STREUUNG, len(HAEUFIGKEIT)))))
        wahr = rng.random((n_abschnitte, len(p))) < p
        def urteil(q):
            def schwanke(w):                     # Fehler häufen sich in manchen Interviews
                return 1 / (1 + np.exp(-(np.log(w / (1 - w)) + rng.normal(0, LAUNE, len(p)))))
            tr, fa = schwanke(q["treffer"]), schwanke(q["fehlalarm"])
            return np.where(wahr, rng.random(wahr.shape) < tr, rng.random(wahr.shape) < fa).astype(np.int8)
        daten.append((urteil(MENSCH), urteil(MENSCH), urteil(KI)))
    return daten


def kennzahlen(daten, auswahl):
    h1, h2, ki = (np.concatenate([daten[i][j] for i in auswahl]) for j in range(3))
    mm = np.nanmean(kappa(h1, h2))
    km = (np.nanmean(kappa(ki, h1)) + np.nanmean(kappa(ki, h2))) / 2
    return mm, km, km - mm


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--studien", type=int, default=60)
    ap.add_argument("--ziehungen", type=int, default=200)
    ap.add_argument("--abschnitte", type=int, default=60)
    a = ap.parse_args()
    rng = np.random.default_rng(2026)
    print("Simulation mit angenommenen Werten, kein Forschungsergebnis")
    print(f"{'Interviews':>10} {'Mensch-Mensch':>14} {'KI-Mensch':>10} {'Unterschied':>12} {'geschätzt ±':>12} {'tatsächlich ±':>14}")
    for n in (6, 12, 14, 20, 30):
        werte, breiten = [], []
        for _ in range(a.studien):
            d = studie(rng, n, a.abschnitte)
            werte.append(kennzahlen(d, range(n)))
            zug = [kennzahlen(d, rng.integers(0, n, n))[2] for _ in range(a.ziehungen)]
            lo, hi = np.percentile(zug, [2.5, 97.5])
            breiten.append((hi - lo) / 2)
        m = np.mean(werte, axis=0)
        echt = 1.96 * np.std([w[2] for w in werte], ddof=1)      # Streuung zwischen den künstlichen Studien
        print(f"{n:>10} {m[0]:>14.2f} {m[1]:>10.2f} {m[2]:>12.2f} {np.mean(breiten):>12.3f} {echt:>14.3f}")


if __name__ == "__main__":
    main()
