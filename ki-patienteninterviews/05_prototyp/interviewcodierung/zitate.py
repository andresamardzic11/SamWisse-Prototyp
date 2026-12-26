"""Prüft, ob ein angegebenes Zitat wirklich so im Transkript steht.

Klassen (angelehnt an Bang et al. 2026, JAMIA):
    woertlich       Zeichen für Zeichen gleich
    schreibweise    Unterschied nur bei Leerzeichen, Anführungszeichen, Satzzeichen, Groß/klein
    gekuerzt        alle Teile vorhanden, Auslassung ist mit ... oder […] markiert
    aus_codebuch    stammt aus dem Codebuch, meist ein Ankerbeispiel, nicht aus dem Interview
    falsche_stelle  steht wörtlich da, aber in einem anderen Abschnitt oder in der Interviewfrage
    veraendert      ähnlich, aber Wörter wurden geändert, ergänzt oder weggelassen
    nicht_gefunden  steht so nicht im Transkript
    kein_zitat      es wurde kein Zitat angegeben
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

from .daten import Abschnitt, Code, Transkript

KLASSEN = ("woertlich", "schreibweise", "gekuerzt", "aus_codebuch", "falsche_stelle", "veraendert", "nicht_gefunden", "kein_zitat")
GELTEN_ALS_WOERTLICH = ("woertlich", "schreibweise")
AUSLASSUNG = re.compile(r"[\[(]\s*(?:\.{2,}|…)\s*[\])]|\.{3,}|…")
AEHNLICH_AB = 0.60      # darunter gilt ein Zitat als nicht gefunden
CODEBUCH_AB = 0.80      # so ähnlich muss ein leicht verändertes Zitat einem Text im Codebuch sein
UMLAUTE = "nur Umlaute falsch"
MINDESTWOERTER = 3      # kürzere Zitate finden sich zufällig überall und werden markiert


@dataclass(frozen=True)
class Zitatpruefung:
    klasse: str
    aehnlichkeit: float          # 0 bis 1, beste Übereinstimmung mit dem Abschnitt
    start: int | None = None     # Position im Original, nur bei "woertlich"
    ende: int | None = None
    kurz: bool = False
    fundstelle: str = ""         # woher der Text wirklich stammt oder was genau falsch ist


def woerter(text: str) -> list[str]:
    """Nur die Wörter, klein geschrieben. ß bleibt ß, damit "Maße" und "Masse" verschieden sind."""
    return re.findall(r"\w+", unicodedata.normalize("NFKC", text).lower())


def _finde_genau(zitat: str, text: str) -> int | None:
    """Position des Zitats, aber nur an Wortgrenzen: "eine Angst" steckt nicht in "keine Angst"."""
    pos = text.find(zitat)
    while pos >= 0:
        ende = pos + len(zitat)
        davor_ok = pos == 0 or not (text[pos - 1].isalnum() and zitat[0].isalnum())
        danach_ok = ende == len(text) or not (text[ende].isalnum() and zitat[-1].isalnum())
        if davor_ok and danach_ok:
            return pos
        pos = text.find(zitat, pos + 1)
    return None


def _finde_folge(teil: list[str], ganz: list[str], ab: int = 0) -> int | None:
    n = len(teil)
    if not n:
        return None
    for i in range(ab, len(ganz) - n + 1):
        if ganz[i:i + n] == teil:
            return i
    return None


def _aehnlichkeit(teil: list[str], ganz: list[str]) -> float:
    if not teil or not ganz:
        return 0.0
    n, bester = len(teil), 0.0
    for laenge in {n, max(1, round(n * 0.75)), round(n * 1.25)}:
        for i in range(0, max(1, len(ganz) - laenge + 1)):
            m = SequenceMatcher(None, teil, ganz[i:i + laenge], autojunk=False)
            if m.real_quick_ratio() > bester and m.quick_ratio() > bester:
                bester = max(bester, m.ratio())
    return bester


def _aus_codebuch(z: list[str], codebuch: dict[str, Code], aehnlich_im_abschnitt: float) -> str | None:
    """Kennung des Codes, aus dessen Beschreibung das Zitat stammt. Das Modell sieht das Codebuch in jeder Anfrage."""
    # Modelle mischen auch Name, Definition und "Gehört dazu" zu einem angeblichen Zitat. Deshalb zählt der ganze Eintrag.
    eintraege = {c.code: (woerter(c.beispiel), woerter(f"{c.code} {c.name} {c.definition} Gehört dazu {c.dazu} Gehört nicht dazu {c.nicht_dazu}"))
                 for c in codebuch.values()}
    for code, texte in eintraege.items():
        if any(_finde_folge(z, t) is not None for t in texte):
            return code
    beste, code = max((max(_aehnlichkeit(z, t) for t in texte), code) for code, texte in eintraege.items())
    return code if beste >= CODEBUCH_AB and beste > aehnlich_im_abschnitt else None


_BLIND = str.maketrans("aouäöü", "******")


def _nur_umlaute_falsch(z: list[str], a: list[str]) -> bool:
    """„öberwiesen“ statt „überwiesen“: Alles stimmt Wort für Wort, nur bei Umlauten steht der falsche Buchstabe."""
    i = _finde_folge([w.translate(_BLIND) for w in z], [w.translate(_BLIND) for w in a])
    return i is not None and all(x == y or x in "äöü" or y in "äöü" for w, v in zip(z, a[i:]) for x, y in zip(w, v))


def pruefe_zitat(zitat: str | None, abschnitt: Abschnitt, transkript: Transkript, codebuch: dict[str, Code] | None = None) -> Zitatpruefung:
    zitat = (zitat or "").strip()
    z = woerter(zitat)
    if not z:
        return Zitatpruefung("kein_zitat", 0.0)
    kurz = len(z) < MINDESTWOERTER
    pos = _finde_genau(zitat, abschnitt.text)
    if pos is not None:
        return Zitatpruefung("woertlich", 1.0, abschnitt.start + pos, abschnitt.start + pos + len(zitat), kurz)
    a = woerter(abschnitt.text)
    if _finde_folge(z, a) is not None:
        return Zitatpruefung("schreibweise", 1.0, kurz=kurz)
    teile = [t for t in (woerter(x) for x in AUSLASSUNG.split(zitat)) if t]
    if len(teile) > 1:
        ab, alle = 0, True
        for t in teile:
            i = _finde_folge(t, a, ab)
            if i is None:
                alle = False
                break
            ab = i + len(t)
        if alle:
            return Zitatpruefung("gekuerzt", 1.0, kurz=kurz)
    s = _aehnlichkeit(z, a)
    if not kurz:
        if _nur_umlaute_falsch(z, a):        # zählt als verändert, wird aber als eher technischer Fehler gekennzeichnet
            return Zitatpruefung("veraendert", round(s, 3), fundstelle=UMLAUTE)
        if codebuch and (herkunft := _aus_codebuch(z, codebuch, s)):
            return Zitatpruefung("aus_codebuch", round(s, 3), fundstelle=f"Codebuch {herkunft}")
        for f in transkript.fragen:
            if _finde_folge(z, woerter(f)) is not None:
                return Zitatpruefung("falsche_stelle", 0.0, fundstelle="Interviewfrage")
        for anderer in transkript.abschnitte:
            if anderer.id != abschnitt.id and _finde_folge(z, woerter(anderer.text)) is not None:
                return Zitatpruefung("falsche_stelle", 0.0, fundstelle=anderer.id)
    return Zitatpruefung("veraendert" if s >= AEHNLICH_AB else "nicht_gefunden", round(s, 3), kurz=kurz)
