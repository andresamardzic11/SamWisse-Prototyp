"""Kennzahlen für die Übereinstimmung von Codierenden.

Jede Kombination aus Abschnitt und Code ist eine Ja/Nein-Entscheidung. Alle Maße liefern None,
wenn sie nicht berechenbar sind (z. B. wenn ein Code von niemandem vergeben wurde).
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from itertools import combinations

Codierung = dict[str, set[str]]          # Abschnitt -> vergebene Codes
Vierfelder = tuple[int, int, int, int]   # beide ja, nur A, nur B, beide nein
MINDESTENS_INTERVIEWS = 10                # darunter gibt es keine Entscheidung


def vierfelder(a: Codierung, b: Codierung, code: str, einheiten: list[str]) -> Vierfelder:
    ja = nur_a = nur_b = nein = 0
    for e in einheiten:
        x, y = code in a[e], code in b[e]
        if x and y:
            ja += 1
        elif x:
            nur_a += 1
        elif y:
            nur_b += 1
        else:
            nein += 1
    return ja, nur_a, nur_b, nein


def prozent(v: Vierfelder) -> float | None:
    n = sum(v)
    return (v[0] + v[3]) / n if n else None


def cohen_kappa(v: Vierfelder) -> float | None:
    """1 = immer gleich, 0 = nicht besser als Zufall. Fällt bei sehr seltenen Codes oft niedrig aus."""
    ja, nur_a, nur_b, nein = v
    n = sum(v)
    if not n:
        return None
    po, pa, pb = (ja + nein) / n, (ja + nur_a) / n, (ja + nur_b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return None if abs(1 - pe) < 1e-12 else (po - pe) / (1 - pe)


def gwet_ac1(v: Vierfelder) -> float | None:
    """Ähnlich wie Kappa, aber stabiler bei seltenen Codes."""
    ja, nur_a, nur_b, nein = v
    n = sum(v)
    if not n:
        return None
    po, p = (ja + nein) / n, (2 * ja + nur_a + nur_b) / (2 * n)
    pe = 2 * p * (1 - p)
    return (po - pe) / (1 - pe)


def treffer_genauigkeit_f1(v: Vierfelder) -> tuple[float | None, float | None, float | None]:
    """A ist der Maßstab, B wird bewertet: (Trefferquote, Genauigkeit, F1)."""
    ja, nur_a, nur_b, _ = v
    treffer = ja / (ja + nur_a) if ja + nur_a else None
    genau = ja / (ja + nur_b) if ja + nur_b else None
    f1 = 2 * ja / (2 * ja + nur_a + nur_b) if 2 * ja + nur_a + nur_b else None
    return treffer, genau, f1


def krippendorff_alpha(zeilen: list[list]) -> float | None:
    """Krippendorffs Alpha für beliebig viele Codierende und Kategorien (nominal). None = fehlender Wert.

    zeilen: je Einheit die Liste der Urteile aller Codierenden.
    """
    paare: dict[tuple, float] = {}
    for werte in zeilen:
        da = [w for w in werte if w is not None]
        if len(da) < 2:
            continue
        for i, x in enumerate(da):
            for j, y in enumerate(da):
                if i != j:
                    paare[(x, y)] = paare.get((x, y), 0.0) + 1 / (len(da) - 1)
    rand: dict = {}
    for (x, _), w in paare.items():
        rand[x] = rand.get(x, 0.0) + w
    n = sum(rand.values())
    if n <= 1:
        return None
    beobachtet = sum(w for (x, y), w in paare.items() if x != y)
    erwartet = sum(rand[x] * rand[y] for x in rand for y in rand if x != y) / (n - 1)
    return None if erwartet == 0 else 1 - beobachtet / erwartet


def _mittel(werte) -> float | None:
    da = [w for w in werte if w is not None]
    return sum(da) / len(da) if da else None


@dataclass
class Vergleich:
    codes: list[str]                              # alle Codes
    haeufige: list[str]                           # Codes, die in den Mittelwert eingehen
    je_code: dict[str, dict]
    mittel: dict[str, dict[str, float | None]]    # Paar -> Kennzahl -> Wert
    alpha: float | None
    unterschied: float | None                     # Modell-Mensch minus Mensch-Mensch (Kappa)
    bereich: tuple[float, float] | None
    entscheidung: str
    hinweise: list[str]


def vergleiche(mensch1: Codierung, mensch2: Codierung, modell: Codierung, gruppen: dict[str, str], codes: list[str], *,
               mindesthaeufigkeit: int = 5, grenze: float = 0.10, ziehungen: int = 2000, startwert: int = 1) -> Vergleich:
    """Vergleicht zwei Menschen und ein Modell.

    gruppen ordnet jedem Abschnitt sein Interview zu. Beim Neuziehen werden immer ganze Interviews
    gezogen, weil Abschnitte derselben Person einander ähnlich sind.
    """
    einheiten = list(gruppen)
    interviews = sorted(set(gruppen.values()))
    paare = {"Mensch 1 – Mensch 2": (mensch1, mensch2), "Modell – Mensch 1": (mensch1, modell), "Modell – Mensch 2": (mensch2, modell)}
    je_code, haeufige = {}, []
    for c in codes:
        vorkommen = sum(1 for e in einheiten if c in mensch1[e] or c in mensch2[e])
        if vorkommen >= mindesthaeufigkeit:
            haeufige.append(c)
        zeile = {"vorkommen": vorkommen, "mensch1": sum(c in mensch1[e] for e in einheiten),
                 "mensch2": sum(c in mensch2[e] for e in einheiten), "modell": sum(c in modell[e] for e in einheiten)}
        for name, (a, b) in paare.items():
            v = vierfelder(a, b, c, einheiten)
            zeile[name] = {"prozent": prozent(v), "kappa": cohen_kappa(v), "ac1": gwet_ac1(v), "f1": treffer_genauigkeit_f1(v)[2]}
        zeile["alpha"] = krippendorff_alpha([[c in k[e] for k in (mensch1, mensch2, modell)] for e in einheiten])
        je_code[c] = zeile

    mittel = {name: {m: _mittel(je_code[c][name][m] for c in haeufige) for m in ("prozent", "kappa", "ac1", "f1")} for name in paare}
    alpha = _mittel(je_code[c]["alpha"] for c in haeufige)

    # Vierfeldertafeln je Interview vorab zählen, dann ist das Neuziehen schnell.
    je_interview = {i: [e for e in einheiten if gruppen[e] == i] for i in interviews}
    zaehl = {(name, c, i): vierfelder(a, b, c, je_interview[i]) for name, (a, b) in paare.items() for c in haeufige for i in interviews}

    def unterschied(auswahl: list[str]) -> float | None:
        k = {}
        for name in paare:
            k[name] = _mittel(cohen_kappa(tuple(sum(zaehl[(name, c, i)][f] for i in auswahl) for f in range(4))) for c in haeufige)
        if any(w is None for w in k.values()):
            return None
        return (k["Modell – Mensch 1"] + k["Modell – Mensch 2"]) / 2 - k["Mensch 1 – Mensch 2"]

    punkt, bereich, hinweise = unterschied(interviews) if haeufige else None, None, []
    if punkt is not None and len(interviews) >= 2:
        zufall = random.Random(startwert)
        werte = sorted(w for w in (unterschied(zufall.choices(interviews, k=len(interviews))) for _ in range(ziehungen)) if w is not None)
        if len(werte) >= 0.9 * ziehungen:
            bereich = (werte[int(0.025 * (len(werte) - 1))], werte[int(round(0.975 * (len(werte) - 1)))])
        else:
            hinweise.append("Unsicherheitsbereich nicht berechenbar: In zu vielen Ziehungen fehlte ein Code ganz.")
    zu_wenige = len(interviews) < MINDESTENS_INTERVIEWS
    if zu_wenige:
        hinweise.append(f"Nur {len(interviews)} Interview(s). Der Unsicherheitsbereich ist nicht verlässlich, "
                        f"eine Entscheidung gibt es erst ab {MINDESTENS_INTERVIEWS}.")
    if len(haeufige) < len(codes):
        hinweise.append(f"{len(codes) - len(haeufige)} von {len(codes)} Codes kommen seltener als {mindesthaeufigkeit}-mal vor "
                        "und zählen nicht im Mittelwert.")
    if bereich is None or zu_wenige:
        entscheidung = "nicht entscheidbar"
    elif bereich[0] > -grenze:
        entscheidung = "ähnlich wie ein zweiter Mensch"
    elif bereich[1] < -grenze:
        entscheidung = "schwächer als ein zweiter Mensch"
    else:
        entscheidung = "nicht entscheidbar"
    return Vergleich(codes, haeufige, je_code, mittel, alpha, punkt, bereich, entscheidung, hinweise)


def gegen_konsens(konsens: Codierung, modell: Codierung, codes: list[str]) -> dict[str, dict]:
    """Trefferquote, Genauigkeit und F1 des Modells, wenn der Konsens der Menschen als Maßstab dient."""
    ergebnis = {}
    for c in codes:
        v = vierfelder(konsens, modell, c, list(konsens))
        treffer, genau, f1 = treffer_genauigkeit_f1(v)
        ergebnis[c] = {"konsens": v[0] + v[1], "modell": v[0] + v[2], "beide": v[0], "treffer": treffer, "genauigkeit": genau, "f1": f1}
    return ergebnis


def alle_codes_zusammen(je_code: dict[str, dict]) -> dict:
    """Ein Gesamtwert über alle Entscheidungen. Häufige Codes zählen dadurch mehr als seltene."""
    k, m, b = (sum(z[feld] for z in je_code.values()) for feld in ("konsens", "modell", "beide"))
    return {"konsens": k, "modell": m, "beide": b, "treffer": b / k if k else None, "genauigkeit": b / m if m else None, "f1": 2 * b / (k + m) if k + m else None}


def anteil_bereich(je_interview: list[tuple[int, int]], ziehungen: int = 2000, startwert: int = 1) -> tuple[float, float] | None:
    """95-%-Bereich für einen Anteil, zum Beispiel falscher Zitate. Erwartet je Interview (falsche, alle).

    Wie beim Kappa werden ganze Interviews neu gezogen: Fehler häufen sich oft bei einzelnen Personen.
    """
    if len(je_interview) < 2 or not sum(n for _, n in je_interview):
        return None
    zufall, werte = random.Random(startwert), []
    for _ in range(ziehungen):
        auswahl = zufall.choices(je_interview, k=len(je_interview))
        if n := sum(x[1] for x in auswahl):
            werte.append(sum(x[0] for x in auswahl) / n)
    werte.sort()
    return werte[int(0.025 * (len(werte) - 1))], werte[int(round(0.975 * (len(werte) - 1)))]


def stabilitaet(laeufe: list[Codierung], codes: list[str]) -> float | None:
    """Mittleres Kappa zwischen mehreren Durchläufen desselben Modells, über Codes, die mindestens einmal vorkommen."""
    werte = []
    for a, b in combinations(laeufe, 2):
        for c in codes:
            v = vierfelder(a, b, c, list(a))
            if v[0] + v[1] + v[2]:
                werte.append(cohen_kappa(v))
    return _mittel(werte)
