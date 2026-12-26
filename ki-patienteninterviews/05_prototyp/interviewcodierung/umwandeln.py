"""Wandelt Transkripte aus Word (.docx), RTF, PDF und Text in einfache Textdateien um.

Am Wortlaut wird nichts geändert, denn jedes Zitat wird später mit genau diesem Text verglichen.
Angepasst wird nur die äußere Form. Jede Anpassung wird gezählt und steht im Protokoll:
  - Zeilenumbrüche mitten im Satz werden zu Leerzeichen (nur PDF)
  - Silbentrennung am Zeilenende wird aufgehoben (nur PDF)
  - Seitenzahlen, Zeilennummern und Zeilen, die auf jeder Seite gleich sind, fallen weg (nur PDF)
  - Zeitmarken am Anfang oder Ende eines Absatzes fallen weg, zum Beispiel #00:01:23-4#
  - Bei Transkripten in Tabellenform kommt nach dem Kürzel ein Doppelpunkt dazu
  - Text vor dem ersten Redebeitrag wird zur Kommentarzeile

PDF braucht das Programm "pdftotext" (Poppler) oder das Python-Paket "pypdf".
"""
from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree

from .daten import SPRECHER, Eingabefehler

FORMATE = (".docx", ".rtf", ".pdf", ".txt")
ZEITMARKE = r"[#\[(]\s*\d{1,2}:\d{2}(?::\d{2})?(?:[.,-]\s?\d+)?\s*[#\])]"
SEITENZAHL = re.compile(r"(?i)^(?:-\s*)?(?:seite\s*)?\d{1,4}(?:\s*(?:/|von)\s*\d{1,4})?(?:\s*-)?$")


@dataclass
class Umwandlung:
    quelle: str
    absaetze: list[str]
    werkzeug: str = ""
    aenderungen: Counter = field(default_factory=Counter)
    kuerzel: Counter = field(default_factory=Counter)
    hinweise: list[str] = field(default_factory=list)

    @property
    def woerter(self) -> int:
        return sum(len(a.split()) for a in self.absaetze if not a.startswith("#"))


# ---------------------------------------------------------------- Word

def lies_docx(pfad: Path) -> list[str]:
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    try:
        wurzel = ElementTree.fromstring(zipfile.ZipFile(pfad).read("word/document.xml"))
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError) as e:
        raise Eingabefehler(f"{pfad.name} ist keine lesbare Word-Datei (.docx).") from e

    def text(absatz) -> str:
        teile = []
        for e in absatz.iter():
            if e.tag == w + "t":
                teile.append(e.text or "")
            elif e.tag in (w + "tab", w + "br", w + "cr"):
                teile.append(" ")
            elif e.tag == w + "noBreakHyphen":
                teile.append("-")
        return "".join(teile)

    absaetze = []
    for element in wurzel.find(w + "body"):
        if element.tag == w + "p":
            absaetze.append(text(element))
        elif element.tag == w + "tbl":                    # Transkript als Tabelle: Kürzel | Text
            for zeile in element.iter(w + "tr"):
                zellen = [" ".join(text(p) for p in z.iter(w + "p")).strip() for z in zeile.findall(w + "tc")]
                absaetze.append(_tabellenzeile([z for z in zellen if z]))
    return absaetze


def _tabellenzeile(zellen: list[str]) -> str:
    if len(zellen) >= 2:
        for i, z in enumerate(zellen[:-1]):               # davor stehen manchmal Nummer oder Uhrzeit
            if re.fullmatch(r"[A-Za-zÄÖÜäöü][\w\-.]{0,14}:?", z):
                return f"{z.rstrip(':')}: " + " ".join(zellen[i + 1:])
    return " ".join(zellen)


# ---------------------------------------------------------------- RTF

_RTF = re.compile(r"\\([a-z]{1,32})(-?\d{1,10})?[ ]?|\\'([0-9a-f]{2})|\\([^a-z])|([{}])|[\r\n]+|(.)", re.IGNORECASE | re.DOTALL)
_RTF_OHNE_TEXT = frozenset("""fonttbl colortbl stylesheet info pict object header headerl headerr headerf footer footerl footerr footerf
    footnote annotation generator listtable listoverridetable rsidtbl themedata colorschememapping datastore xmlnstbl latentstyles
    fldinst filetbl revtbl expandedcolortbl mmathPr wgrffmtfilter pntext listtext""".split())
_RTF_ZEICHEN = {"par": "\n", "sect": "\n", "page": "\n", "row": "\n", "line": " ", "tab": " ", "cell": " ", "emdash": "—", "endash": "–",
                "lquote": "‘", "rquote": "’", "ldblquote": "“", "rdblquote": "”", "bullet": "•", "emspace": " ", "enspace": " "}


def rtf_text(roh: str) -> str:
    """Kleiner RTF-Leser: nur Text und Absätze. Formatierung, Bilder, Kopf- und Fußzeilen werden übergangen."""
    m = re.search(r"\\ansicpg(\d+)", roh)
    codepage = f"cp{m[1]}" if m and m[1] not in ("0", "10000") else ("mac_roman" if m and m[1] == "10000" else "cp1252")
    stapel, ohne_text, ersatz, ueberspringen, aus, puffer = [], False, 1, 0, [], bytearray()

    def leere():
        if puffer:
            aus.append(bytes(puffer).decode(codepage, "replace"))
            puffer.clear()

    for t in _RTF.finditer(roh):
        wort, zahl, hexa, zeichen, klammer, sonst = t.groups()
        if hexa is None:
            leere()
        if klammer == "{":
            stapel.append((ohne_text, ersatz))
            ueberspringen = 0
        elif klammer == "}":
            if stapel:
                ohne_text, ersatz = stapel.pop()
            ueberspringen = 0
        elif zeichen is not None:
            ueberspringen = 0
            if zeichen == "*":
                ohne_text = True
            elif not ohne_text:
                aus.append({"~": "\u00a0", "_": "-", "\n": "\n", "\r": "\n"}.get(zeichen, zeichen if zeichen in "{}\\" else ""))
        elif wort is not None:
            ueberspringen = 0
            if wort in _RTF_OHNE_TEXT:
                ohne_text = True
            elif wort == "uc":
                ersatz = int(zahl or 1)
            elif wort == "u" and zahl:
                if not ohne_text:
                    aus.append(chr(int(zahl) % 65536))
                ueberspringen = ersatz                    # danach folgt ein Ersatzzeichen für alte Programme
            elif not ohne_text and wort in _RTF_ZEICHEN:
                aus.append(_RTF_ZEICHEN[wort])
        elif hexa is not None:
            if ueberspringen:
                ueberspringen -= 1
            elif not ohne_text:
                puffer.append(int(hexa, 16))
        elif sonst is not None:
            if ueberspringen:
                ueberspringen -= 1
            elif not ohne_text:
                aus.append(sonst)
    leere()
    return "".join(aus).encode("utf-16", "surrogatepass").decode("utf-16", "replace")


def lies_rtf(pfad: Path) -> list[str]:
    roh = pfad.read_bytes().decode("latin-1")
    if not roh.lstrip().startswith("{\\rtf"):
        raise Eingabefehler(f"{pfad.name} ist keine RTF-Datei.")
    return rtf_text(roh).split("\n")


# ---------------------------------------------------------------- PDF

def _pdf_seiten(pfad: Path) -> tuple[list[str], str]:
    if programm := shutil.which("pdftotext"):
        # -layout ist wichtig: Ohne diese Angabe macht pdftotext am Zeilenende aus "Herz-Kreislauf" still "HerzKreislauf".
        erg = subprocess.run([programm, "-layout", "-enc", "UTF-8", str(pfad), "-"], capture_output=True)
        if erg.returncode:
            raise Eingabefehler(f"{pfad.name} lässt sich nicht als PDF lesen: {erg.stderr.decode('utf-8', 'replace').strip()[:120]}")
        return erg.stdout.decode("utf-8", "replace").split("\f"), "pdftotext"
    try:
        import pypdf
    except ImportError:
        raise Eingabefehler("Für PDF-Dateien fehlt ein Leser. Abhilfe: „python -m pip install pypdf“ ausführen.") from None
    try:
        return [s.extract_text() or "" for s in pypdf.PdfReader(str(pfad)).pages], f"pypdf {pypdf.__version__}"
    except Exception as e:                                # pypdf meldet je nach Datei sehr verschiedene Fehler
        raise Eingabefehler(f"{pfad.name} lässt sich nicht als PDF lesen: {e}") from e


def lies_pdf(pfad: Path, aenderungen: Counter, hinweise: list[str]) -> tuple[list[str], str]:
    seiten, werkzeug = _pdf_seiten(pfad)
    seiten = _ohne_zeilennummern([[x for x in s.splitlines() if x.strip()] for s in seiten], aenderungen)
    seiten = _doppelpunkt_ergaenzen(seiten, aenderungen)
    seiten = [z for z in ([" ".join(x.split()) for x in s if x.strip()] for s in seiten) if z]
    if not seiten:
        raise Eingabefehler(f"{pfad.name} enthält keinen Text. Wahrscheinlich ein Scan, dann ist vorher eine Texterkennung nötig.")
    # Kopf- und Fußzeilen: gleiche Zeile am Rand von mindestens drei Seiten und mehr als der Hälfte
    raender = Counter(z for s in seiten for z in {s[0], s[-1]})
    gleich = {z for z, n in raender.items() if n >= 3 and n > len(seiten) / 2 and not SPRECHER.match(z)}
    zeilen = []
    for s in seiten:
        while s and (s[0] in gleich or SEITENZAHL.match(s[0])):
            aenderungen["Kopfzeilen und Seitenzahlen entfernt"] += 1
            s = s[1:]
        while s and (s[-1] in gleich or SEITENZAHL.match(s[-1])):
            aenderungen["Kopfzeilen und Seitenzahlen entfernt"] += 1
            s = s[:-1]
        zeilen += s
    return _verbinde(zeilen, aenderungen, hinweise), werkzeug


def _ohne_zeilennummern(seiten: list[list[str]], aenderungen: Counter) -> list[list[str]]:
    """Entfernt Zeilennummern am linken Rand (1, 2, 3 … oder 5, 10, 15 …).

    Zahlen, die zum Text gehören ("10 Uhr"), bleiben stehen: Eine Zeilennummer muss um den richtigen Betrag
    größer sein als die vorige und auch im passenden Zeilenabstand folgen.
    """
    muster = re.compile(r"\s*(\d{1,4})(?=\s|$)")
    treffer, zeile = [], 0                                # (Zeile im Dokument, Seite, Zeile der Seite, Zahl)
    for s, seite in enumerate(seiten):
        for i, z in enumerate(seite):
            zeile += 1
            if m := muster.match(z):
                treffer.append((zeile, s, i, int(m[1])))
    beste: list[tuple] = []
    for schritt in (1, 5, 10):
        kette = [next((x for x in treffer if x[3] in (1, schritt)), None)]
        while (letzte := kette[-1]) is not None:
            spaeter = [x for x in treffer if x[0] > letzte[0]]
            weiter = [x for x in spaeter if x[3] == letzte[3] + schritt and x[0] - letzte[0] <= 2 * schritt + 3]
            neu_ab_seite = [x for x in spaeter if x[1] > letzte[1] and x[3] in (1, schritt)]
            kette.append(min(weiter, key=lambda x: abs(x[0] - letzte[0] - schritt)) if weiter else next(iter(neu_ab_seite), None))
        kette = kette[:-1]
        if len(kette) >= max(4, 0.6 * zeile / schritt) and len(kette) > len(beste):
            beste = kette
    neu = [list(s) for s in seiten]
    for _, s, i, _ in beste:
        neu[s][i] = muster.sub("", neu[s][i], count=1)
        aenderungen["Zeilennummern entfernt"] += 1
    return neu


def _doppelpunkt_ergaenzen(seiten: list[list[str]], aenderungen: Counter) -> list[list[str]]:
    """Transkripte als Tabelle haben im PDF oft nur "I   Text" statt "I: Text". Ergänzt dann den Doppelpunkt."""
    mit = Counter(_grund(m.group(1)) for s in seiten for z in s if (m := SPRECHER.match(z)) and m.group(1)[0].isupper())
    if sum(n >= 3 for n in mit.values()) >= 2:            # normale Schreibweise mit Doppelpunkt
        return seiten
    spalte = re.compile(r"^(\s*)([A-ZÄÖÜ][\w\-.]{0,9})(\s{2,})(?=\S)")
    ohne = Counter(_grund(m[2]) for s in seiten for z in s if (m := spalte.match(z)))
    kuerzel = {k for k, n in ohne.most_common(3) if n >= 3}
    if len(kuerzel) < 2:
        return seiten
    neu = []
    for s in seiten:
        neu.append([])
        for z in s:
            m = spalte.match(z)
            if m and _grund(m[2]) in kuerzel:
                z = f"{m[1]}{m[2]}: {z[m.end():]}"
                aenderungen["Doppelpunkt nach dem Kürzel ergänzt"] += 1
            neu[-1].append(z)
    return neu


def _verbinde(zeilen: list[str], aenderungen: Counter, hinweise: list[str]) -> list[str]:
    """Fügt umbrochene Zeilen wieder zu Redebeiträgen zusammen. Ein neuer Beitrag beginnt mit einem Kürzel.

    "Sprechstundenhilfe:" kann zufällig am Zeilenanfang stehen. Als Kürzel gilt nur, was oft genug vorkommt.
    Alles andere wird gemeldet, denn es könnte auch eine dritte Person sein, die selten spricht.
    """
    anzahl = _zaehle_kuerzel(zeilen)
    haeufig = {k for k, n in anzahl.items() if n >= 3 and n >= 0.1 * max(anzahl.values())}
    if haeufig and (selten := [f"„{k}:“ ({n}×)" for k, n in anzahl.items() if k not in haeufig]):
        hinweise.append(f"Am Zeilenanfang stand auch {', '.join(selten[:8])}. Das gilt jetzt als normaler Text. "
                        "Ist es eine sprechende Person, den Beitrag bitte von Hand abtrennen.")
    absaetze: list[str] = []
    for z in zeilen:
        m = SPRECHER.match(_ohne_zeitmarke(z))
        if not absaetze or (m and (_grund(m.group(1)) in haeufig or not haeufig)):
            absaetze.append(z)
        elif re.search(r"[A-Za-zÄÖÜäöüß]-$", absaetze[-1]) and z[0].islower() and not re.match(r"(?:und|oder|bzw)\b", z):
            absaetze[-1] = absaetze[-1][:-1] + z          # "Unter-" + "suchung"
            aenderungen["Silbentrennungen aufgehoben"] += 1
        elif re.search(r"[A-Za-zÄÖÜäöüß]-$", absaetze[-1]) and z[0].isupper():
            absaetze[-1] += z                             # "Herz-" + "Kreislauf" behält den Bindestrich
            aenderungen["Umbrüche im Satz entfernt"] += 1
        else:
            absaetze[-1] += " " + z
            aenderungen["Umbrüche im Satz entfernt"] += 1
    return absaetze


# ---------------------------------------------------------------- gemeinsam

def _ohne_zeitmarke(text: str) -> str:
    return re.sub(rf"^\s*(?:{ZEITMARKE}\s*)+|(?:\s*{ZEITMARKE})+\s*$", "", text)


def _grund(kuerzel: str) -> str:
    return re.sub(r"[-_]?\d+$", "", kuerzel)              # P-07 -> P, B1 -> B


def _zaehle_kuerzel(absaetze: list[str]) -> Counter:
    treffer = (SPRECHER.match(_ohne_zeitmarke(a)) for a in absaetze if not a.startswith("#"))
    return Counter(_grund(m.group(1)) for m in treffer if m and m.group(1)[0].isupper())


def wandle_um(pfad: str | Path) -> Umwandlung:
    pfad = Path(pfad)
    endung = pfad.suffix.lower()
    if endung not in FORMATE:
        raise Eingabefehler(f"{pfad.name}: Format {endung or '(ohne Endung)'} wird nicht unterstützt. Möglich: {', '.join(FORMATE)}. "
                            "Alte Word-Dateien (.doc) vorher in Word als .docx speichern.")
    aenderungen: Counter = Counter()
    hinweise: list[str] = []
    werkzeug = "eingebaut"
    if endung == ".docx":
        absaetze = lies_docx(pfad)
    elif endung == ".rtf":
        absaetze = lies_rtf(pfad)
    elif endung == ".pdf":
        absaetze, werkzeug = lies_pdf(pfad, aenderungen, hinweise)
    else:
        roh = pfad.read_bytes()
        try:
            absaetze = roh.decode("utf-8-sig").splitlines()
        except UnicodeDecodeError:
            absaetze = roh.decode("cp1252", errors="replace").splitlines()
            hinweise.append("Die Datei war nicht als UTF-8 gespeichert und wurde als alter Windows-Text gelesen. Bitte Umlaute prüfen.")
    fertig = []
    for a in absaetze:
        ohne = _ohne_zeitmarke(a).strip()
        if ohne != a.strip():
            aenderungen["Zeitmarken entfernt"] += 1
        if ohne:
            fertig.append(ohne)
    u = Umwandlung(pfad.name, fertig, werkzeug, aenderungen, _zaehle_kuerzel(fertig), hinweise)
    if not fertig:
        raise Eingabefehler(f"{pfad.name} enthält keinen Text.")
    haupt = [k for k, n in u.kuerzel.most_common(2) if n >= 2] or [k for k, _ in u.kuerzel.most_common(2)]
    if not haupt:
        u.hinweise.append("Keine Sprecherkürzel gefunden. Bitte von Hand „I:“ und „B:“ an die Zeilenanfänge setzen.")
        return u
    for i, a in enumerate(fertig):                        # Vorspann bis zum ersten Redebeitrag
        m = SPRECHER.match(a)
        if m and _grund(m.group(1)) in haupt:
            break
        if not a.startswith("#"):
            fertig[i] = "# " + a
            aenderungen["Zeilen vor dem ersten Redebeitrag auskommentiert"] += 1
    u.kuerzel = _zaehle_kuerzel(fertig)
    if selten := [f"„{k}“ ({n}×)" for k, n in u.kuerzel.items() if k not in haupt]:
        u.hinweise.append("Weitere Kürzel oder nur Doppelpunkte im Text, bitte ansehen: " + ", ".join(selten[:8]))
    if u.woerter > 300 * max(1, sum(u.kuerzel.values())):
        u.hinweise.append(f"Nur {sum(u.kuerzel.values())} Redebeiträge auf {u.woerter} Wörter erkannt. Vermutlich hat das Trennen nicht geklappt. "
                          "Bei PDF-Tabellen hilft das Programm pdftotext oder die Word-Fassung.")
    mitten = sum(len(re.findall(ZEITMARKE, a)) for a in fertig if not a.startswith("#"))
    if mitten:
        u.hinweise.append(f"{mitten} Zeitmarken stehen mitten im Text und wurden nicht entfernt.")
    return u


def wandle_alle_um(eingabe: list[str | Path], ausgabe: str | Path) -> list[Umwandlung]:
    """Schreibt je Datei eine .txt und ein gemeinsames Protokoll. Vorhandene Dateien bleiben unangetastet."""
    dateien = []
    for p in map(Path, eingabe):
        dateien += sorted(d for d in p.iterdir() if d.suffix.lower() in FORMATE) if p.is_dir() else [p]
    if not dateien:
        raise Eingabefehler(f"Keine Dateien gefunden. Möglich sind: {', '.join(FORMATE)}.")
    ausgabe = Path(ausgabe)
    ziele = [ausgabe / (d.stem + ".txt") for d in dateien]
    if len(set(ziele)) != len(ziele):
        raise Eingabefehler("Zwei Dateien hätten nach der Umwandlung denselben Namen.")
    if vorhanden := [z.name for z in ziele if z.exists()]:
        raise Eingabefehler(f"Gibt es schon und wird nicht überschrieben: {', '.join(vorhanden[:5])}.")
    ergebnisse = [wandle_um(d) for d in dateien]          # erst alles lesen, dann schreiben
    ausgabe.mkdir(parents=True, exist_ok=True)
    for d, z, u in zip(dateien, ziele, ergebnisse):
        pruefsumme = hashlib.sha256(d.read_bytes()).hexdigest()[:16]
        z.write_text(f"# Umgewandelt aus {d.name} (SHA-256 {pruefsumme}…, {u.werkzeug})\n" + "\n".join(u.absaetze) + "\n", encoding="utf-8")
    (ausgabe / "umwandlung_protokoll.md").write_text(protokoll(ergebnisse), encoding="utf-8")
    return ergebnisse


def protokoll(ergebnisse: list[Umwandlung]) -> str:
    z = ["# Protokoll der Umwandlung", "", "Bitte bei jeder Datei die ersten Zeilen und eine Stelle in der Mitte mit dem Original vergleichen.", "",
         "| Datei | Redebeiträge je Kürzel | Wörter | Anpassungen der Form |", "|---|---|---:|---|"]
    for u in ergebnisse:
        z.append(f"| {u.quelle} | {', '.join(f'{k}: {n}' for k, n in u.kuerzel.most_common(4)) or '–'} | {u.woerter} | "
                 f"{'; '.join(f'{k}: {n}' for k, n in u.aenderungen.items()) or 'keine'} |")
    if hinweise := [f"- **{u.quelle}:** {h}" for u in ergebnisse for h in u.hinweise]:
        z += ["", "## Bitte ansehen", ""] + hinweise
    return "\n".join(z) + "\n"
