"""Vergleicht nur die beiden Menschen: für die Abstimmungsrunde vor der Studie und für den Konsens danach.

Schreibt einen Bericht und eine Konsens-Vorlage. Wo beide gleich codiert haben, ist die Vorlage schon ausgefüllt.
Wo sie sich unterscheiden, steht ein Fragezeichen. Solange eines übrig ist, nimmt das Programm die Datei nicht an.
"""
from __future__ import annotations

import csv
from pathlib import Path

from .bericht import prozentzahl, zahl
from .daten import Code, Transkript, fuer_excel
from .uebereinstimmung import Codierung, _mittel, cohen_kappa, gwet_ac1, krippendorff_alpha, prozent, vierfelder

STARTBEDINGUNG = 0.67        # ab hier darf die Studie laut Plan beginnen
OFFEN = "?"


def vergleiche_menschen(m1: Codierung, m2: Codierung, codes: list[str], *, mindesthaeufigkeit: int = 5) -> dict:
    """Alpha über alle Entscheidungen (jeder Abschnitt mal jeder Code) und Kennzahlen je Code."""
    einheiten = list(m1)
    je_code = {}
    for c in codes:
        v = vierfelder(m1, m2, c, einheiten)
        je_code[c] = {"person1": v[0] + v[1], "person2": v[0] + v[2], "beide": v[0], "vorkommen": v[0] + v[1] + v[2],
                      "kappa": cohen_kappa(v), "ac1": gwet_ac1(v), "prozent": prozent(v)}
    haeufige = [c for c in codes if je_code[c]["vorkommen"] >= mindesthaeufigkeit]
    return {"alpha": krippendorff_alpha([[c in m1[e], c in m2[e]] for e in einheiten for c in codes]),
            "kappa_mittel": _mittel(je_code[c]["kappa"] for c in haeufige), "haeufige": haeufige, "je_code": je_code,
            "abschnitte": len(einheiten), "verschieden": [e for e in einheiten if m1[e] != m2[e]]}


def schreibe_abstimmung(ordner: str | Path, transkripte: list[Transkript], codebuch: dict[str, Code], m1: Codierung, m2: Codierung) -> tuple[Path, dict]:
    ordner = Path(ordner)
    ordner.mkdir(parents=True, exist_ok=True)
    e = vergleiche_menschen(m1, m2, list(codebuch))
    erfuellt = e["alpha"] is not None and e["alpha"] >= STARTBEDINGUNG
    z = ["# Vergleich der beiden Menschen", ""]
    if any(t.kuenstlich for t in transkripte):
        z += ["> **KÜNSTLICHE BEISPIELTEXTE. KEIN FORSCHUNGSERGEBNIS.** Die Zahlen zeigen nur, dass das Programm rechnet.", ""]
    z += [f"- **Krippendorffs Alpha über alle Entscheidungen: {zahl(e['alpha'])}** (Startbedingung: mindestens {zahl(STARTBEDINGUNG)}, "
          f"{'erfüllt' if erfuellt else 'nicht erfüllt'})",
          f"- Mittleres Kappa über {len(e['haeufige'])} Codes, die mindestens fünfmal vorkommen: {zahl(e['kappa_mittel'])}",
          f"- Unterschiedlich codiert: {len(e['verschieden'])} von {e['abschnitte']} Abschnitten", "",
          "| Code | Name | Person 1 | Person 2 | beide | Kappa | AC1 | Prozent gleich |", "|---|---|---:|---:|---:|---:|---:|---:|"]
    for c, k in e["je_code"].items():
        z.append(f"| {c}{'' if c in e['haeufige'] else ' *'} | {codebuch[c].name} | {k['person1']} | {k['person2']} | {k['beide']} | "
                 f"{zahl(k['kappa'])} | {zahl(k['ac1'])} | {prozentzahl(k['prozent'])} |")
    z += ["", "\\* kommt selten vor, Kappa ist hier wenig aussagekräftig. – = nicht berechenbar.", "",
          f"Die offenen Stellen stehen in `konsens_vorlage.csv` mit „{OFFEN}“ in der Spalte `codes`. Bitte gemeinsam entscheiden und in der Spalte "
          "`grund` eintragen: übersehen, Regel falsch verstanden oder wirklich mehrdeutig."]
    (ordner / "bericht.md").write_text("\n".join(z) + "\n", encoding="utf-8")
    with (ordner / "konsens_vorlage.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["abschnitt", "frage", "text", "person1", "person2", "codes", "grund"])
        for t in transkripte:
            for a in t.abschnitte:
                x, y = (", ".join(sorted(m[a.id])) for m in (m1, m2))
                w.writerow([a.id, fuer_excel(a.frage), fuer_excel(a.text), x, y, x if x == y else OFFEN, ""])
    return ordner / "bericht.md", e
