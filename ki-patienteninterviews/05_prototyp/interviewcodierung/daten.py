"""Einlesen von Transkripten, Codebuch und Codierungen."""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path

# Kürzel am Zeilenanfang, auch eingerückt, mit Zeitmarke ("[00:01:23] B:"), "P-07:" oder "Frau C.:"
SPRECHER = re.compile(r"^\s*(?:[\[(#]?\d{1,2}:\d{2}(?::\d{2})?(?:[.,-]\d+)?[\])#]?\s+)?"
                      r"((?:Frau|Herr)\s+\w+\.?|[A-Za-zÄÖÜäöüß][\w\-.]{0,20})\s*:\s*")
SATZENDE = re.compile(r"(?<=[.!?…])\s+")
# Nach "Dr.", "z. B." oder "am 3." endet kein Satz
ABKUERZUNG = re.compile(r"(?:\b(?:Dr|Prof|Hr|Fr|St|Nr|ca|bzw|evtl|ggf|inkl|sog|vgl|Tel|Std|[A-Za-zÄÖÜ])|\b\d{1,2})\.$")
KENNWORT_KUENSTLICH = "KÜNSTLICHER TEXT"


class Eingabefehler(ValueError):
    """Eine Eingabedatei ist unvollständig oder widersprüchlich."""


@dataclass(frozen=True)
class Abschnitt:
    """Kleinste Einheit, die codiert wird: ein Redebeitrag der befragten Person."""
    id: str
    transkript: str
    text: str      # unveränderter Wortlaut aus der Datei
    frage: str     # vorangehende Interviewfrage, nur als Zusammenhang
    start: int     # Position im Originaltext
    ende: int


@dataclass(frozen=True)
class Transkript:
    id: str
    text: str
    kuenstlich: bool
    abschnitte: tuple[Abschnitt, ...]
    fragen: tuple[str, ...]


@dataclass(frozen=True)
class Code:
    code: str
    name: str
    definition: str
    dazu: str = ""
    nicht_dazu: str = ""
    beispiel: str = ""
    stichworte: tuple[str, ...] = ()   # nutzt nur der Platzhalter


def teile_in_saetze(text: str) -> list[tuple[int, int]]:
    """Positionen (Start, Ende) aller Sätze. Der Wortlaut bleibt unverändert."""
    grenzen, pos = [], 0
    for m in SATZENDE.finditer(text):
        if not ABKUERZUNG.search(text, max(pos, m.start() - 12), m.start()):
            grenzen.append((pos, m.start()))
            pos = m.end()
    return grenzen + [(pos, len(text))]


def _teile_lange(text: str, max_woerter: int) -> list[tuple[int, int]]:
    """Teilt einen Redebeitrag am Satzende; liefert Positionen (Start, Ende)."""
    if len(text.split()) <= max_woerter:
        return [(0, len(text))]
    grenzen = teile_in_saetze(text)
    teile, start, ende, woerter = [], grenzen[0][0], grenzen[0][1], 0
    for a, b in grenzen:
        n = len(text[a:b].split())
        if woerter and woerter + n > max_woerter:
            teile.append((start, ende))
            start, woerter = a, 0
        ende, woerter = b, woerter + n
    teile.append((start, ende))
    return teile


def lies_transkript(pfad: str | Path, *, befragte=("B", "P"), interviewer=("I",), max_woerter: int = 120) -> Transkript:
    """Liest ein Transkript. Jede Zeile mit Sprecherkürzel beginnt einen Redebeitrag:

        I: Frage der interviewenden Person
        B: Antwort der befragten Person

    Zeilen mit # am Anfang sind Kommentare. Zeilen ohne Kürzel gehören zum vorigen Beitrag.
    """
    pfad = Path(pfad)
    try:
        text = pfad.read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    except UnicodeDecodeError as e:
        raise Eingabefehler(f"{pfad.name} ist nicht als UTF-8 gespeichert. Bitte zuerst den Befehl „umwandeln“ benutzen.") from e
    kennung = pfad.stem.removeprefix("KUENSTLICH_")
    if kennung[:1].isdigit():            # Excel macht aus „3-012“ sonst ein Datum
        kennung = "T" + kennung
    beitraege: list[list] = []          # [Sprecher, Start, Ende]
    pos, unbekannt, kommentare = 0, [], []
    for nr, zeile in enumerate(text.split("\n"), 1):
        inhalt = zeile.strip()
        if inhalt.startswith("#") and not SPRECHER.match(zeile):
            kommentare.append(inhalt)
        elif inhalt:
            m = SPRECHER.match(zeile)
            kuerzel = re.sub(r"[-_]?\d+$", "", m.group(1)) if m else ""      # P-07 -> P, B1 -> B
            if m and (kuerzel in befragte or kuerzel in interviewer):
                beitraege.append([kuerzel, pos + m.end(), pos + len(zeile.rstrip())])
            elif m and m.group(1)[0].isupper():                              # z. B. "A:" oder "Ehefrau:"
                unbekannt.append(f"Zeile {nr}: „{m.group(1)}“")
            elif beitraege:
                beitraege[-1][2] = pos + len(zeile.rstrip())
            else:
                raise Eingabefehler(f"{pfad.name}, Zeile {nr}: Text vor dem ersten Sprecherkürzel.")
        pos += len(zeile) + 1
    if unbekannt:
        raise Eingabefehler(f"{pfad.name}: unbekannte Sprecherkürzel ({', '.join(unbekannt[:5])}). "
                            "Bitte mit --befragte oder --interviewer angeben. Ist es normaler Text, die Zeile an die vorige anhängen.")
    abschnitte, fragen, frage = [], [], ""
    for sprecher, a, b in beitraege:
        if a >= b:
            continue
        if sprecher in interviewer:
            frage = text[a:b]
            fragen.append(frage)
            continue
        for x, y in _teile_lange(text[a:b], max_woerter):
            abschnitte.append(Abschnitt(f"{kennung}-{len(abschnitte) + 1:03d}", kennung, text[a + x:a + y], frage, a + x, a + y))
    if not abschnitte:
        raise Eingabefehler(f"{pfad.name}: keine Redebeiträge der befragten Person gefunden.")
    kuenstlich = any(KENNWORT_KUENSTLICH in k.upper() for k in kommentare)
    return Transkript(kennung, text, kuenstlich, tuple(abschnitte), tuple(fragen))


def lies_transkripte(pfade, **kw) -> list[Transkript]:
    dateien = []
    for p in map(Path, pfade):
        dateien += sorted(p.glob("*.txt")) if p.is_dir() else [p]
    if not dateien:
        raise Eingabefehler("Keine Transkripte (*.txt) gefunden.")
    transkripte = [lies_transkript(d, **kw) for d in dateien]
    ids = [t.id for t in transkripte]
    if len(set(ids)) != len(ids):
        raise Eingabefehler("Zwei Transkripte haben denselben Dateinamen.")
    return transkripte


def _lies_csv(pfad: str | Path) -> list[dict]:
    """Liest auch Dateien, die ein deutsches Excel als einfaches CSV gespeichert hat (Zeichensatz Windows-1252)."""
    try:
        Path(pfad).read_text(encoding="utf-8-sig")
        zeichensatz = "utf-8-sig"
    except UnicodeDecodeError:
        zeichensatz = "cp1252"
    with Path(pfad).open(encoding=zeichensatz, newline="", errors="replace") as f:
        kopf = f.readline()
        f.seek(0)
        return list(csv.DictReader(f, delimiter=";" if kopf.count(";") >= kopf.count(",") else ","))


def lies_codebuch(pfad: str | Path) -> dict[str, Code]:
    codes: dict[str, Code] = {}
    for nr, z in enumerate(_lies_csv(pfad), 2):
        kennung = (z.get("code") or "").strip()
        if not kennung or not (z.get("name") or "").strip() or not (z.get("definition") or "").strip():
            raise Eingabefehler(f"Codebuch, Zeile {nr}: code, name und definition müssen ausgefüllt sein.")
        if kennung in codes:
            raise Eingabefehler(f"Codebuch, Zeile {nr}: Code „{kennung}“ kommt doppelt vor.")
        codes[kennung] = Code(kennung, z["name"].strip(), z["definition"].strip(), (z.get("gehoert_dazu") or "").strip(),
                              (z.get("gehoert_nicht_dazu") or "").strip(),
                              (z.get("ankerbeispiel") or z.get("ankerbeispiel_kuenstlich") or "").strip(),
                              tuple(s.strip().lower() for s in (z.get("stichworte") or "").split("|") if s.strip()))
    if not codes:
        raise Eingabefehler("Das Codebuch ist leer.")
    return codes


def lies_codierung(pfad: str | Path, einheiten: list[str], codebuch: dict[str, Code]) -> dict[str, set[str]]:
    """Liest eine menschliche Codierung mit den Spalten abschnitt und codes (z. B. "K01, K05").

    Ein leeres Feld heißt "geprüft, kein Code". Fehlt ein Abschnitt ganz, ist das ein Fehler:
    Sonst würde eine vergessene Zeile wie eine Entscheidung gezählt.
    """
    codierung: dict[str, set[str]] = {}
    kennungen = {c.casefold(): c for c in codebuch}
    for nr, z in enumerate(_lies_csv(pfad), 2):
        a = (z.get("abschnitt") or "").strip()
        if not a:
            continue
        if a in codierung:
            raise Eingabefehler(f"{Path(pfad).name}, Zeile {nr}: Abschnitt {a} kommt doppelt vor.")
        codes = {kennungen.get(c.casefold(), c) for c in re.split(r"[,;/\s|]+", (z.get("codes") or "").strip()) if c}
        if "?" in codes:
            raise Eingabefehler(f"{Path(pfad).name}, Zeile {nr}: Abschnitt {a} ist noch offen („?“). Bitte erst gemeinsam entscheiden.")
        falsch = codes - set(codebuch)
        if falsch:
            raise Eingabefehler(f"{Path(pfad).name}, Zeile {nr}: unbekannte Codes {sorted(falsch)}.")
        codierung[a] = codes
    fehlend = [e for e in einheiten if e not in codierung]
    if fehlend:
        raise Eingabefehler(f"{Path(pfad).name}: {len(fehlend)} Abschnitte fehlen, z. B. {fehlend[:3]}.")
    zuviel = sorted(set(codierung) - set(einheiten))
    if zuviel:
        raise Eingabefehler(f"{Path(pfad).name}: unbekannte Abschnitte, z. B. {zuviel[:3]}.")
    return codierung


def fuer_excel(text: str) -> str:
    """Excel hält Text, der mit = + - oder @ beginnt, für eine Formel und zeigt einen Fehler. Ein Hochkomma verhindert das."""
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def schreibe_vorlage(pfad: str | Path, transkripte: list[Transkript]) -> int:
    """Leeres Codierblatt für Menschen, mit denselben Abschnitten wie für die KI."""
    zeilen = 0
    with Path(pfad).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["abschnitt", "frage", "text", "codes", "notiz"])
        for t in transkripte:
            for a in t.abschnitte:
                w.writerow([a.id, fuer_excel(a.frage), fuer_excel(a.text), "", ""])
                zeilen += 1
    return zeilen
