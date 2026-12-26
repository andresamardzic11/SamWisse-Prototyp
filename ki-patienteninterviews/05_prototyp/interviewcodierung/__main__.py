"""Bedienung über die Kommandozeile: python -m interviewcodierung --help"""
from __future__ import annotations

import argparse
import sys
import time
from collections import Counter
from pathlib import Path

from . import bericht
from .abstimmung import schreibe_abstimmung
from .codieren import Einstellung, codiere
from .daten import Eingabefehler, lies_codebuch, lies_codierung, lies_transkripte, schreibe_vorlage
from .gegenueberstellung import stelle_gegenueber
from .modelle import FehlerPlatzhalter, MitZwischenstand, Modellfehler, erzeuge_modell
from .uebereinstimmung import gegen_konsens, stabilitaet, vergleiche
from .umwandeln import FORMATE, wandle_alle_um

BEISPIELE = Path(__file__).resolve().parent.parent / "beispiele"


def _liste(text: str) -> tuple[str, ...]:
    return tuple(x.strip() for x in text.split(",") if x.strip())


def _temperatur(text: str) -> float:
    try:
        wert = float(text.replace(",", "."))
    except ValueError:
        wert = -1.0
    if not 0 <= wert <= 2:
        raise argparse.ArgumentTypeError(f"„{text}“ geht nicht. Bitte eine Zahl von 0 bis 2, zum Beispiel 0 oder 0,7.")
    return wert


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m interviewcodierung", description="Interviews codieren, Zitate prüfen, Übereinstimmung berechnen")
    u = p.add_subparsers(dest="befehl", required=True)

    def gemeinsam(q):
        q.add_argument("--transkripte", nargs="+", required=True, help="Textdateien oder Ordner")
        q.add_argument("--befragte", type=_liste, default=("B", "P"), help="Sprecherkürzel der befragten Person (Standard: B,P)")
        q.add_argument("--interviewer", type=_liste, default=("I",), help="Sprecherkürzel der Interviewenden (Standard: I)")
        q.add_argument("--max-woerter", type=int, default=120, help="längere Beiträge werden am Satzende geteilt (Standard: 120)")

    w = u.add_parser("umwandeln", help="Transkripte aus Word, RTF oder PDF in Textdateien umwandeln")
    w.add_argument("--eingabe", nargs="+", required=True, help=f"Dateien oder Ordner ({', '.join(FORMATE)})")
    w.add_argument("--ausgabe", required=True, help="Ordner für die Textdateien und das Protokoll")

    v = u.add_parser("vorlage", help="leeres Codierblatt für Menschen erzeugen")
    gemeinsam(v)
    v.add_argument("--ausgabe", required=True, help="CSV-Datei, wird neu angelegt")

    b = u.add_parser("abstimmen", help="nur die beiden Menschen vergleichen und eine Vorlage für den Konsens schreiben")
    gemeinsam(b)
    b.add_argument("--codebuch", required=True)
    b.add_argument("--mensch1", required=True)
    b.add_argument("--mensch2", required=True)
    b.add_argument("--ausgabe", required=True, help="Ordner für Bericht und Konsens-Vorlage")

    c = u.add_parser("codieren", help="Modell codieren lassen, Zitate prüfen, auf Wunsch mit Menschen vergleichen")
    gemeinsam(c)
    c.add_argument("--codebuch", required=True)
    c.add_argument("--modell", default="platzhalter", help="platzhalter, platzhalter-fehler oder ollama:<name>")
    c.add_argument("--zitate", choices=("frei", "satz"), default="frei",
                   help="frei: Modell schreibt das Zitat selbst (so lässt sich messen, wie oft es falsch zitiert); satz: es nennt nur Satznummern")
    c.add_argument("--ohne-beispiele", action="store_true", help="Ankerbeispiele nicht an das Modell schicken")
    c.add_argument("--laeufe", type=int, default=1, help="Anzahl Durchläufe; der erste zählt, die anderen zeigen die Stabilität")
    c.add_argument("--mensch1", help="unabhängige Codierung der ersten Person")
    c.add_argument("--mensch2", help="unabhängige Codierung der zweiten Person")
    c.add_argument("--konsens", help="gemeinsame Codierung nach der Besprechung")
    c.add_argument("--ausgabe", required=True, help="Ordner für Bericht und Tabellen")
    c.add_argument("--adresse", help="Adresse von Ollama (Standard: eigener Rechner)")
    c.add_argument("--temperatur", type=_temperatur, default=0.0,
                   help="0 = immer dieselbe Antwort (Standard, für das Ergebnis); 0,7 = Antworten schwanken (für die Stabilität)")
    c.add_argument("--kontext", type=int, help="so viele Token sieht das Modell höchstens (Standard: 4096); größer braucht mehr Speicher")
    c.add_argument("--server-erlaubt", action="store_true", help="Daten dürfen an einen anderen Rechner gehen (nur nach Freigabe)")

    g = u.add_parser("gegenueberstellen", help="zwei fertige Läufe vergleichen, zum Beispiel freie Zitate und Satznummern")
    g.add_argument("--a", required=True, help="Ergebnisordner des ersten Laufs")
    g.add_argument("--b", required=True, help="Ergebnisordner des zweiten Laufs")
    g.add_argument("--codebuch", required=True)
    g.add_argument("--mensch1", required=True)
    g.add_argument("--mensch2", required=True)
    g.add_argument("--ausgabe", help="Datei für das Ergebnis (Markdown); ohne Angabe nur Anzeige")

    d = u.add_parser("demo", help="alles mit künstlichen Texten und Platzhalter ausprobieren")
    d.add_argument("--ausgabe", default="ergebnisse_kuenstlich")
    return p


def _umwandeln(a) -> int:
    ergebnisse = wandle_alle_um(a.eingabe, a.ausgabe)
    for u in ergebnisse:
        print(f"{u.quelle}: {sum(u.kuerzel.values())} Redebeiträge, {u.woerter} Wörter")
        for h in u.hinweise:
            print(f"  Bitte ansehen: {h}")
    haeufig = sum((u.kuerzel for u in ergebnisse), Counter()).most_common(4)
    print(f"\nHäufigste Kürzel: {', '.join(f'{k} ({n})' for k, n in haeufig) or 'keine'}. "
          "Wer davon fragt, gehört zu --interviewer, wer antwortet, zu --befragte.")
    print(f"Protokoll: {Path(a.ausgabe) / 'umwandlung_protokoll.md'}")
    return 0


def _abstimmen(a) -> int:
    if (Path(a.ausgabe) / "konsens_vorlage.csv").exists():
        raise Eingabefehler(f"In {a.ausgabe} liegt schon eine konsens_vorlage.csv. Sie wird nicht überschrieben.")
    transkripte = lies_transkripte(a.transkripte, befragte=a.befragte, interviewer=a.interviewer, max_woerter=a.max_woerter)
    codebuch = lies_codebuch(a.codebuch)
    einheiten = [x.id for t in transkripte for x in t.abschnitte]
    pfad, e = schreibe_abstimmung(a.ausgabe, transkripte, codebuch, *(lies_codierung(m, einheiten, codebuch) for m in (a.mensch1, a.mensch2)))
    print(f"Krippendorffs Alpha der beiden Menschen: {bericht.zahl(e['alpha'])}. {len(e['verschieden'])} von {e['abschnitte']} Abschnitten verschieden.")
    print(f"Bericht: {pfad}\nVorlage für den Konsens: {pfad.with_name('konsens_vorlage.csv')}")
    return 0


def _codieren(a) -> int:
    transkripte = lies_transkripte(a.transkripte, befragte=a.befragte, interviewer=a.interviewer, max_woerter=a.max_woerter)
    codebuch = lies_codebuch(a.codebuch)
    einheiten = {x.id: t.id for t in transkripte for x in t.abschnitte}
    if bool(a.mensch1) != bool(a.mensch2):
        raise Eingabefehler("Für den Vergleich werden beide Dateien gebraucht: --mensch1 und --mensch2.")
    if a.laeufe < 1:
        raise Eingabefehler("--laeufe muss mindestens 1 sein.")
    menschen = [lies_codierung(m, list(einheiten), codebuch) for m in (a.mensch1, a.mensch2) if m]
    laeufe, einstellung = [], Einstellung(a.zitate, not a.ohne_beispiele)
    beginn, neu = time.perf_counter(), 0
    for nr in range(1, a.laeufe + 1):
        modell = erzeuge_modell(a.modell, adresse=a.adresse, server_erlaubt=a.server_erlaubt, kontext=a.kontext, temperatur=a.temperatur)
        if modell.ist_ki:
            modell = MitZwischenstand(modell, Path(a.ausgabe) / "zwischenstand.jsonl")
        zeige = (lambda i, n, nr=nr: print(f"\r  Durchlauf {nr}: Abschnitt {i} von {n}", end="", flush=True)) if modell.ist_ki else None
        laeufe.append(codiere(transkripte, codebuch, modell, startwert=nr, fortschritt=zeige, einstellung=einstellung))
        neu += len(einheiten) - getattr(modell, "uebernommen", len(einheiten))
        if zeige:
            print(f" ({modell.uebernommen} aus dem Zwischenstand)" if modell.uebernommen else "")
    mengen = [l.als_mengen() for l in laeufe]
    vergleich = vergleiche(*menschen, mengen[0], einheiten, list(codebuch)) if menschen else None
    stabil = stabilitaet(mengen, list(codebuch)) if len(mengen) > 1 else None
    konsens = gegen_konsens(lies_codierung(a.konsens, list(einheiten), codebuch), mengen[0], list(codebuch)) if a.konsens else None
    pfad = bericht.schreibe(a.ausgabe, transkripte, codebuch, laeufe, vergleich, stabil, konsens)
    if any(t.kuenstlich for t in transkripte):
        print("ACHTUNG: künstliche Beispieltexte, kein Forschungsergebnis.")
    n, z = len(laeufe[0].codierungen), bericht.zitat_zaehlung(laeufe[0])
    print(f"{len(einheiten)} Abschnitte, {laeufe[0].codezahl} Codes vergeben, {n - z['woertlich'] - z['schreibweise']} von {n} Zitaten nicht wörtlich.")
    if neu:
        dauer = time.perf_counter() - beginn
        print(f"Rechenzeit: {bericht.zahl(dauer / 60, 1)} Minuten, {bericht.zahl(dauer / neu, 1)} Sekunden je Abschnitt.")
    print(f"Bericht: {pfad}")
    return 0


def _gegenueberstellen(a) -> int:
    text = stelle_gegenueber(a.a, a.b, a.codebuch, a.mensch1, a.mensch2)
    print(text)
    if a.ausgabe:
        Path(a.ausgabe).write_text(text, encoding="utf-8")
    return 0


def _demo(a) -> int:
    basis = ["codieren", "--transkripte", str(BEISPIELE), "--codebuch", str(BEISPIELE / "KUENSTLICH_codebuch.csv"),
             "--mensch1", str(BEISPIELE / "KUENSTLICH_mensch1.csv"), "--mensch2", str(BEISPIELE / "KUENSTLICH_mensch2.csv"),
             "--konsens", str(BEISPIELE / "KUENSTLICH_konsens.csv")]
    print("1) Platzhalter mit richtigen Zitaten")
    main(basis + ["--modell", "platzhalter", "--laeufe", "2", "--ausgabe", str(Path(a.ausgabe) / "platzhalter")])
    print("\n2) Platzhalter mit eingebauten Zitatfehlern")
    main(basis + ["--modell", "platzhalter-fehler", "--ausgabe", str(Path(a.ausgabe) / "platzhalter_mit_fehlern")])
    transkripte, codebuch, modell = lies_transkripte([BEISPIELE]), lies_codebuch(BEISPIELE / "KUENSTLICH_codebuch.csv"), FehlerPlatzhalter()
    gefunden = {(c.abschnitt, c.code): c.pruefung.klasse for c in codiere(transkripte, codebuch, modell).codierungen}
    richtig = sum(gefunden[(x, c)] == art for x, c, art in modell.eingebaut)
    falschalarm = sum(k not in ("woertlich", "schreibweise") for s, k in gefunden.items() if s not in {(x, c) for x, c, _ in modell.eingebaut})
    print(f"\n3) Selbsttest der Zitatprüfung: {richtig} von {len(modell.eingebaut)} eingebauten Fehlern richtig erkannt, {falschalarm} Fehlalarme.")
    return 0 if richtig == len(modell.eingebaut) and not falschalarm else 1


def main(argumente: list[str] | None = None) -> int:
    for strom in (sys.stdout, sys.stderr):
        if hasattr(strom, "reconfigure"):
            strom.reconfigure(encoding="utf-8", errors="replace")     # Windows-Konsole
    a = _parser().parse_args(argumente)
    try:
        if a.befehl == "vorlage":
            if Path(a.ausgabe).exists():
                raise Eingabefehler(f"{a.ausgabe} gibt es schon. Bestehende Codierungen werden nicht überschrieben.")
            t = lies_transkripte(a.transkripte, befragte=a.befragte, interviewer=a.interviewer, max_woerter=a.max_woerter)
            print(f"{schreibe_vorlage(a.ausgabe, t)} Abschnitte geschrieben: {a.ausgabe}")
            return 0
        return {"umwandeln": _umwandeln, "abstimmen": _abstimmen, "codieren": _codieren, "gegenueberstellen": _gegenueberstellen, "demo": _demo}[a.befehl](a)
    except (Eingabefehler, Modellfehler, FileNotFoundError) as e:
        print(f"Fehler: {e}", file=sys.stderr)
        return 2
    except PermissionError as e:
        print(f"Fehler: Kein Zugriff auf {e.filename}. Ist die Datei noch in Excel oder Word geöffnet? Bitte schließen und noch einmal starten.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
