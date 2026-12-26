"""Schreibt Ergebnisse als lesbaren Bericht (Markdown), Tabelle (CSV) und Rohdaten (JSON)."""
from __future__ import annotations

import csv
import json
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from .codieren import Codierlauf
from .daten import Code, Transkript
from .uebereinstimmung import MINDESTENS_INTERVIEWS, Vergleich, alle_codes_zusammen, anteil_bereich
from .zitate import GELTEN_ALS_WOERTLICH, KLASSEN, UMLAUTE

BESCHRIFTUNG = {"woertlich": "wörtlich", "schreibweise": "nur Schreibweise anders", "gekuerzt": "gekürzt",
                "aus_codebuch": "aus dem Codebuch", "falsche_stelle": "falsche Stelle",
                "veraendert": "verändert", "nicht_gefunden": "nicht gefunden", "kein_zitat": "kein Zitat angegeben"}


def zahl(w: float | None, stellen: int = 2) -> str:
    return "–" if w is None else f"{w:.{stellen}f}".replace(".", ",").replace("-", "−")


def prozentzahl(w: float | None) -> str:
    return "–" if w is None else f"{100 * w:.1f} %".replace(".", ",")


def anteil(teil: int, ganz: int) -> str:
    return prozentzahl(teil / ganz if ganz else None)


def warnhinweis(transkripte: list[Transkript], lauf: Codierlauf) -> list[str]:
    """Steht immer ganz oben im Bericht und lässt sich nicht abschalten."""
    z = []
    if any(t.kuenstlich for t in transkripte):
        z.append("> **KÜNSTLICHE BEISPIELTEXTE. KEIN FORSCHUNGSERGEBNIS.** Die Texte sind frei erfunden. "
                 "Die Zahlen zeigen nur, dass das Programm rechnet.")
    if not lauf.ist_ki:
        z.append("> **KEINE KI VERWENDET.** Der Platzhalter sucht nur Stichworte. Die Zahlen sagen nichts über Sprachmodelle aus.")
    return ["\n>\n".join(z), ""] if z else []


def zitat_zaehlung(lauf: Codierlauf) -> Counter:
    return Counter(c.pruefung.klasse for c in lauf.codierungen)


def schreibe(ordner: str | Path, transkripte: list[Transkript], codebuch: dict[str, Code], laeufe: list[Codierlauf],
             vergleich: Vergleich | None = None, stabil: float | None = None, konsens: dict | None = None) -> Path:
    ordner = Path(ordner)
    ordner.mkdir(parents=True, exist_ok=True)
    lauf = laeufe[0]
    satznummern = lauf.einstellung.zitatart == "satz"
    n, zaehlung = len(lauf.codierungen), zitat_zaehlung(lauf)
    woertlich = sum(zaehlung[k] for k in GELTEN_ALS_WOERTLICH)
    z = ["# Ergebnisbericht", ""] + warnhinweis(transkripte, lauf)
    z += [f"- Modell: `{lauf.modell}`, Durchläufe: {len(laeufe)}, Startwert: {lauf.startwert}"]
    if s := lauf.steckbrief:
        z.append(f"- Genaue Fassung: Prüfsumme `{s.get('pruefsumme')}`, {s.get('groesse')} Parameter, Komprimierung {s.get('komprimierung')}, "
                 f"Ollama {s.get('ollama')}, Temperatur {zahl(s.get('temperatur'), 1)}, Kontext {s.get('kontext')}, "
                 f"Antwort höchstens {s.get('antwortlaenge')} Token")
    z += [f"- Belege: {'Satznummern' if satznummern else 'Zitate frei formuliert'}, Ankerbeispiele {'mitgeschickt' if lauf.einstellung.beispiele else 'weggelassen'}",
          f"- Fassung von Anweisung und Codebuch: `{lauf.prompt_kennung}`",
          f"- Interviews: {len(transkripte)}, Abschnitte: {len(lauf.einheiten)}, Codes im Codebuch: {len(codebuch)}",
          f"- Vergebene Codes: {lauf.codezahl}, Zitate: {n}, ungültige Antworten: {len(lauf.ungueltig)}, erfundene Codes: {len(lauf.erfundene_codes)}", ""]
    if n > lauf.codezahl:
        z += [f"{n - lauf.codezahl}-mal hat das Modell einen Code im selben Abschnitt mit einem weiteren Zitat belegt. Der Code zählt einmal, geprüft wird jedes Zitat.", ""]
    if lauf.ungueltig:
        z += ["Abschnitte mit ungültiger Antwort zählen als „kein Code“: " + ", ".join(f"{a} ({g})" for a, g in lauf.ungueltig[:10]), ""]

    z += ["## Zitatprüfung", "", "| Klasse | Anzahl | Anteil |", "|---|---:|---:|"]
    z += [f"| {BESCHRIFTUNG[k]} | {zaehlung[k]} | {anteil(zaehlung[k], n)} |" for k in KLASSEN]
    falsch_ids = [c.abschnitt for c in lauf.codierungen if c.pruefung.klasse not in GELTEN_ALS_WOERTLICH]
    alle_ids = [c.abschnitt for c in lauf.codierungen]
    kennungen = [{a.id for a in t.abschnitte} for t in transkripte]
    unsicher = anteil_bereich([(sum(i in k for i in falsch_ids), sum(i in k for i in alle_ids)) for k in kennungen]) if falsch_ids else None
    zeile = f"**Nicht wörtlich: {n - woertlich} von {n} ({anteil(n - woertlich, n)}).**"
    if unsicher:
        zeile += f" 95-%-Bereich: {prozentzahl(unsicher[0])} bis {prozentzahl(unsicher[1])}."
        if len(transkripte) < MINDESTENS_INTERVIEWS:
            zeile += f" Bei nur {len(transkripte)} Interviews ist dieser Bereich nicht verlässlich."
    z += ["", zeile]
    if umlaute := sum(c.pruefung.fundstelle == UMLAUTE for c in lauf.codierungen):
        z += ["", f"Bei {umlaute} davon stimmen nur Umlaute nicht (zum Beispiel „ö“ statt „ü“). Das ist eher ein technischer Fehler als ein erfundenes Zitat."]
    if satznummern:
        z += ["", "Das Modell hat nur Satznummern genannt, den Wortlaut setzt das Programm ein. Erfundene Zitate sind so ausgeschlossen. "
              "Ob der Satz den Code wirklich stützt, muss trotzdem ein Mensch prüfen."]
    kurze = sum(1 for c in lauf.codierungen if c.pruefung.kurz)
    if kurze:
        z += ["", ("Ein Zitat hat" if kurze == 1 else f"{kurze} Zitate haben") + " weniger als drei Wörter. So kurze Stellen finden sich leicht zufällig, bitte von Hand prüfen."]
    auffaellig = [c for c in lauf.codierungen if c.pruefung.klasse not in GELTEN_ALS_WOERTLICH]
    if auffaellig:
        z += ["", "### Bitte von Hand prüfen", "", "| Abschnitt | Code | Klasse | Ähnlichkeit | Angegebenes Zitat |", "|---|---|---|---:|---|"]
        for c in auffaellig:
            ort = f" ({c.pruefung.fundstelle})" if c.pruefung.fundstelle else ""
            sauber = c.zitat.replace("|", "/").replace("\n", " ")
            z.append(f"| {c.abschnitt} | {c.code} | {BESCHRIFTUNG[c.pruefung.klasse]}{ort} | {zahl(c.pruefung.aehnlichkeit)} | {sauber or '–'} |")
    z.append("")

    if vergleich:
        v = vergleich
        z += ["## Übereinstimmung", "", f"Mittelwerte über {len(v.haeufige)} Codes, die oft genug vorkommen.", "",
              "| Paar | Kappa | AC1 | F1 | Prozent gleich |", "|---|---:|---:|---:|---:|"]
        for name, m in v.mittel.items():
            z.append(f"| {name} | {zahl(m['kappa'])} | {zahl(m['ac1'])} | {zahl(m['f1'])} | {prozentzahl(m['prozent'])} |")
        bereich = f"{zahl(v.bereich[0])} bis {zahl(v.bereich[1])}" if v.bereich else "nicht berechenbar"
        z += ["", f"- Krippendorffs Alpha für alle drei: {zahl(v.alpha)}",
              f"- Unterschied im Kappa (Modell–Mensch minus Mensch–Mensch): {zahl(v.unterschied)}, 95-%-Bereich: {bereich}",
              f"- Vorab festgelegte Entscheidung: **{v.entscheidung}**"]
        z += [f"- Hinweis: {h}" for h in v.hinweise]
        z += ["", "### Je Code", "", "| Code | Name | M1 | M2 | Modell | κ M1–M2 | κ Mo–M1 | κ Mo–M2 | AC1 M1–M2 | AC1 Mo–M1 | AC1 Mo–M2 |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        paare = list(v.mittel)
        for c in v.codes:
            j = v.je_code[c]
            stern = "" if c in v.haeufige else " *"
            z.append(f"| {c}{stern} | {codebuch[c].name} | {j['mensch1']} | {j['mensch2']} | {j['modell']} | "
                     + " | ".join(zahl(j[p]["kappa"]) for p in paare) + " | " + " | ".join(zahl(j[p]["ac1"]) for p in paare) + " |")
        z += ["", "M1, M2 = Mensch 1 und 2, Mo = Modell. \\* zu selten, zählt nicht im Mittelwert. – = nicht berechenbar.", ""]

    if stabil is not None:
        z += ["## Stabilität", "", f"Übereinstimmung des Modells mit sich selbst über {len(laeufe)} Durchläufe (Kappa): {zahl(stabil)}."]
        if lauf.ist_ki and lauf.steckbrief.get("temperatur") == 0:
            z.append("Bei Temperatur 0 sind Wiederholungen fast immer gleich. Aussagekräftig ist die Stabilität erst, wenn die Antworten schwanken dürfen (`--temperatur 0,7`).")
        z.append("")

    if konsens:
        z += ["## Modell gegen Konsens der Menschen", "", "| Code | Name | Konsens | Modell | Trefferquote | Genauigkeit | F1 |", "|---|---|---:|---:|---:|---:|---:|"]
        z += [f"| {c} | {codebuch[c].name} | {k['konsens']} | {k['modell']} | {zahl(k['treffer'])} | {zahl(k['genauigkeit'])} | {zahl(k['f1'])} |" for c, k in konsens.items()]
        g = alle_codes_zusammen(konsens)
        z.append(f"| **alle** | alle Codes zusammen | {g['konsens']} | {g['modell']} | {zahl(g['treffer'])} | {zahl(g['genauigkeit'])} | **{zahl(g['f1'])}** |")
        z += ["", "Trefferquote: Wie viele der Konsens-Stellen findet das Modell? Genauigkeit: Wie viele seiner Vorschläge sind richtig?", ""]
    (ordner / "bericht.md").write_text("\n".join(z), encoding="utf-8")
    with (ordner / "codierungen.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["durchlauf", "abschnitt", "code", "zitat", "klasse", "aehnlichkeit", "start", "ende", "fundstelle", "kurz"])
        for nr, l in enumerate(laeufe, 1):
            for c in l.codierungen:
                p = c.pruefung
                w.writerow([nr, c.abschnitt, c.code, c.zitat, p.klasse, p.aehnlichkeit, p.start if p.start is not None else "",
                            p.ende if p.ende is not None else "", p.fundstelle, "ja" if p.kurz else ""])
    roh = {"kuenstliche_daten": any(t.kuenstlich for t in transkripte), "ist_ki": lauf.ist_ki, "laeufe": [asdict(l) for l in laeufe],
           "vergleich": asdict(vergleich) if vergleich else None, "gegen_konsens": konsens, "stabilitaet": stabil, "bereich_falsche_zitate": unsicher}
    (ordner / "ergebnis.json").write_text(json.dumps(roh, ensure_ascii=False, indent=1), encoding="utf-8")
    return ordner / "bericht.md"
