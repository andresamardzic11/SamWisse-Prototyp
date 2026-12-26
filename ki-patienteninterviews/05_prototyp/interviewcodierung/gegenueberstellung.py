"""Stellt zwei Läufe an denselben Abschnitten gegenüber, zum Beispiel freie Zitate und Satznummern.

Verglichen wird, wie gut jeder Lauf im Mittel mit den beiden Menschen übereinstimmt. Die Unsicherheit
entsteht wie im Hauptvergleich durch Neuziehen ganzer Interviews, für beide Läufe mit derselben Auswahl.
"""
from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path

from .bericht import anteil, zahl
from .daten import Eingabefehler, lies_codebuch, lies_codierung
from .uebereinstimmung import MINDESTENS_INTERVIEWS, Codierung, _mittel, cohen_kappa, vierfelder
from .zitate import GELTEN_ALS_WOERTLICH


def vergleiche_laeufe(mensch1: Codierung, mensch2: Codierung, a: Codierung, b: Codierung, codes: list[str], *,
                      mindesthaeufigkeit: int = 5, ziehungen: int = 2000, startwert: int = 1) -> dict:
    """Mittleres Kappa (Modell–Mensch) für Lauf A und B sowie der Unterschied B minus A mit 95-%-Bereich."""
    interview = {e: e.rsplit("-", 1)[0] for e in mensch1}
    interviews = sorted(set(interview.values()))
    haeufige = [c for c in codes if sum(c in mensch1[e] or c in mensch2[e] for e in mensch1) >= mindesthaeufigkeit]
    je_interview = {i: [e for e in mensch1 if interview[e] == i] for i in interviews}
    zaehl = {(n, m, c, i): vierfelder(mensch, lauf, c, je_interview[i])
             for n, lauf in (("a", a), ("b", b)) for m, mensch in ((1, mensch1), (2, mensch2)) for c in haeufige for i in interviews}

    def kappa(n: str, auswahl: list[str]) -> float | None:
        je_mensch = [_mittel(cohen_kappa(tuple(sum(zaehl[(n, m, c, i)][f] for i in auswahl) for f in range(4))) for c in haeufige) for m in (1, 2)]
        return None if None in je_mensch else sum(je_mensch) / 2

    ka, kb = (kappa(n, interviews) if haeufige else None for n in "ab")
    unterschied, bereich = None if None in (ka, kb) else kb - ka, None
    if unterschied is not None and len(interviews) >= 2:
        zufall, werte = random.Random(startwert), []
        for _ in range(ziehungen):
            auswahl = zufall.choices(interviews, k=len(interviews))
            x, y = kappa("a", auswahl), kappa("b", auswahl)
            if None not in (x, y):
                werte.append(y - x)
        werte.sort()
        if len(werte) >= 0.9 * ziehungen:
            bereich = (werte[int(0.025 * (len(werte) - 1))], werte[int(round(0.975 * (len(werte) - 1)))])
    return {"kappa_a": ka, "kappa_b": kb, "unterschied": unterschied, "bereich": bereich, "codes": len(haeufige), "interviews": len(interviews)}


def _lies(ordner: str | Path) -> tuple[dict, dict]:
    datei = Path(ordner) / "ergebnis.json"
    if not datei.exists():
        raise Eingabefehler(f"In {ordner} fehlt ergebnis.json. Bitte zuerst „codieren“ ausführen.")
    roh = json.loads(datei.read_text(encoding="utf-8"))
    return roh, roh["laeufe"][0]


def _mengen(lauf: dict) -> Codierung:
    mengen: Codierung = {e: set() for e in lauf["einheiten"]}
    for c in lauf["codierungen"]:
        mengen[c["abschnitt"]].add(c["code"])
    return mengen


def _beschreibe(lauf: dict) -> str:
    e = lauf.get("einstellung", {})
    return (f"{lauf['modell']}, {'Satznummern' if e.get('zitatart') == 'satz' else 'freie Zitate'}, "
            f"{'mit Ankerbeispielen' if e.get('beispiele', True) else 'ohne Ankerbeispiele'}")


def stelle_gegenueber(ordner_a, ordner_b, codebuch_datei, mensch1_datei, mensch2_datei) -> str:
    (roh_a, a), (roh_b, b) = _lies(ordner_a), _lies(ordner_b)
    if a["einheiten"] != b["einheiten"]:
        raise Eingabefehler("Die beiden Läufe haben verschiedene Abschnitte und lassen sich nicht vergleichen.")
    codebuch = lies_codebuch(codebuch_datei)
    m1, m2 = (lies_codierung(d, a["einheiten"], codebuch) for d in (mensch1_datei, mensch2_datei))
    v = vergleiche_laeufe(m1, m2, _mengen(a), _mengen(b), list(codebuch))

    def falsch(lauf: dict) -> str:
        klassen = Counter(c["pruefung"]["klasse"] for c in lauf["codierungen"])
        n = sum(klassen.values())
        k = n - sum(klassen[x] for x in GELTEN_ALS_WOERTLICH)
        return f"{k} von {n} ({anteil(k, n)})"

    z = ["# Gegenüberstellung zweier Läufe", ""]
    if roh_a["kuenstliche_daten"] or roh_b["kuenstliche_daten"]:
        z += ["> **KÜNSTLICHE BEISPIELTEXTE. KEIN FORSCHUNGSERGEBNIS.** Die Zahlen zeigen nur, dass das Programm rechnet.", ""]
    bereich = f"{zahl(v['bereich'][0])} bis {zahl(v['bereich'][1])}" if v["bereich"] else "nicht berechenbar"
    z += ["| | A | B |", "|---|---|---|", f"| Lauf | {_beschreibe(a)} | {_beschreibe(b)} |",
          f"| Nicht wörtliche Zitate | {falsch(a)} | {falsch(b)} |",
          f"| Kappa mit den Menschen (Mittel) | {zahl(v['kappa_a'])} | {zahl(v['kappa_b'])} |", "",
          f"- Unterschied im Kappa (B minus A): {zahl(v['unterschied'])}, 95-%-Bereich: {bereich}",
          f"- Grundlage: {v['codes']} Codes, die oft genug vorkommen, aus {v['interviews']} Interviews"]
    if v["interviews"] < MINDESTENS_INTERVIEWS:
        z.append(f"- Hinweis: Unter {MINDESTENS_INTERVIEWS} Interviews ist der Bereich nicht verlässlich.")
    if "satz" in (a.get("einstellung", {}).get("zitatart"), b.get("einstellung", {}).get("zitatart")):
        z.append("- Bei Satznummern sind falsche Zitate durch das Verfahren ausgeschlossen. Ob der Satz passt, muss ein Mensch prüfen.")
    return "\n".join(z) + "\n"
