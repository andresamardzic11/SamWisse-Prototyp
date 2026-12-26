"""Baut die Anfrage, liest die Antwort des Modells und prüft jedes Zitat."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field

from .daten import Abschnitt, Code, Transkript, teile_in_saetze
from .modelle import Anfrage, Modell
from .zitate import Zitatpruefung, pruefe_zitat

SYSTEM = """Du hilfst bei einer qualitativen Inhaltsanalyse. Du wendest ein festes Codebuch auf einen Abschnitt aus einem Interview an.

Regeln:
1. Verwende nur Codes aus dem Codebuch. Erfinde keine neuen Codes.
2. Vergib einen Code nur, wenn die Definition im Abschnitt klar erfüllt ist. Mehrere Codes sind möglich.
3. Codes stehen für Themen, nicht für Meinungen: Auch „keine Angst“ gehört zum Thema Angst. Bloße Zustimmung wie „Ja, genau.“ bekommt keinen Code.
4. Passt kein Code, gib eine leere Liste zurück.
{belege}
7. Antworte nur im vorgegebenen JSON-Format."""

BELEGE = {
    "frei": """5. Belege jeden Code mit einem Zitat. Kopiere den Wortlaut Zeichen für Zeichen aus dem ABSCHNITT. Ändere, kürze und ergänze nichts.
6. Zitiere nie aus dem Codebuch und nie aus der Interviewfrage. Die Beispiele im Codebuch stammen von anderen Personen.""",
    "satz": """5. Belege jeden Code mit der Nummer des Satzes im ABSCHNITT, der ihn am besten zeigt.
6. Die Beispiele im Codebuch stammen von anderen Personen. Entscheide nur nach dem ABSCHNITT.""",
}


@dataclass(frozen=True)
class Einstellung:
    """Was das Modell zu sehen bekommt. Gehört zum eingefrorenen Teil der Studie."""
    zitatart: str = "frei"       # "frei": Modell schreibt das Zitat selbst; "satz": es nennt nur eine Satznummer
    beispiele: bool = True       # Ankerbeispiele aus dem Codebuch mitschicken?

    def __post_init__(self) -> None:
        if self.zitatart not in BELEGE:
            raise ValueError(f"Unbekannte Zitatart „{self.zitatart}“. Möglich: {', '.join(BELEGE)}.")


STANDARD = Einstellung()


@dataclass(frozen=True)
class Codierung:
    abschnitt: str
    code: str
    zitat: str
    pruefung: Zitatpruefung


@dataclass
class Codierlauf:
    modell: str
    ist_ki: bool
    startwert: int
    prompt_kennung: str
    codierungen: list[Codierung] = field(default_factory=list)
    erfundene_codes: list[tuple[str, str]] = field(default_factory=list)     # (Abschnitt, Code)
    ungueltig: list[tuple[str, str]] = field(default_factory=list)           # (Abschnitt, Grund)
    einheiten: list[str] = field(default_factory=list)
    rohantworten: list[tuple[str, str]] = field(default_factory=list)        # (Abschnitt, unveränderte Antwort)
    einstellung: Einstellung = STANDARD
    steckbrief: dict = field(default_factory=dict)                           # genaue Modellfassung, für den Bericht

    def als_mengen(self) -> dict[str, set[str]]:
        """Codes je Abschnitt; auch Abschnitte ohne Code sind enthalten."""
        mengen: dict[str, set[str]] = {e: set() for e in self.einheiten}
        for c in self.codierungen:
            mengen[c.abschnitt].add(c.code)
        return mengen

    @property
    def codezahl(self) -> int:
        """Vergebene Codes. Ein Code zählt je Abschnitt einmal, auch wenn er mit mehreren Zitaten belegt ist."""
        return sum(len(m) for m in self.als_mengen().values())


def codebuch_als_text(codebuch: dict[str, Code], beispiele: bool = True) -> str:
    zeilen = []
    for c in codebuch.values():
        z = f"{c.code} | {c.name}: {c.definition}"
        if c.dazu:
            z += f"\n   Gehört dazu: {c.dazu}"
        if c.nicht_dazu:
            z += f"\n   Gehört nicht dazu: {c.nicht_dazu}"
        if c.beispiel and beispiele:
            z += f"\n   Beispiel einer anderen Person: „{c.beispiel}“"
        zeilen.append(z)
    return "\n".join(zeilen)


def saetze(abschnitt: Abschnitt) -> list[str]:
    return [abschnitt.text[a:b] for a, b in teile_in_saetze(abschnitt.text)]


# Kleine Modelle schreiben Umlaute gern als Zeichencode (\u00fc für "ü"). Erwischen sie einen falschen Code, können sie
# in einer Endlosschleife landen. Erlaubt sind deshalb nur ä, ö, ü, ß und übliche Satzzeichen. Ganz verbieten hilft nicht:
# Dann schreiben sie "Hausarztin" statt "Hausärztin".
ZITATMUSTER = (r'^([^"\\\x7F\x00-\x1F]|\\["]|\\u00([eE]4|[cC]4|[fF]6|[dD]6|[fF][cC]|[dD][cC]|[dD][fF])'
               r'|\\u20(1[34]|1[89]|1[cCdDeE]|26))*$')


def antwortschema(codebuch: dict[str, Code], satzzahl: int | None = None) -> dict:
    """Erlaubt dem Modell nur Codes aus dem Codebuch und höchstens so viele Einträge, wie es Codes gibt."""
    beleg = ({"zitat": {"type": "string", "pattern": ZITATMUSTER}} if satzzahl is None
             else {"satz": {"type": "integer", "enum": list(range(1, satzzahl + 1))}})
    return {"type": "object", "required": ["codes"], "properties": {"codes": {"type": "array", "maxItems": len(codebuch), "items": {
        "type": "object", "required": ["code", *beleg], "properties": {"code": {"type": "string", "enum": list(codebuch)}, **beleg}}}}}


def baue_anfrage(codebuch: dict[str, Code], abschnitt: Abschnitt, startwert: int = 1, einstellung: Einstellung = STANDARD) -> Anfrage:
    satzliste = saetze(abschnitt) if einstellung.zitatart == "satz" else None
    text = abschnitt.text if satzliste is None else "\n".join(f"[{i}] {s}" for i, s in enumerate(satzliste, 1))
    muster = '{"code": "...", "zitat": "..."}' if satzliste is None else '{"code": "...", "satz": 1}'
    nutzer = (f"CODEBUCH\n{codebuch_als_text(codebuch, einstellung.beispiele)}\n\n"
              f"INTERVIEWFRAGE (nur zum Verständnis, nicht zitieren)\n{abschnitt.frage or '(keine)'}\n\n"
              f"ABSCHNITT\n{text}\n\n"
              f'ANTWORT als JSON: {{"codes": [{muster}]}}')
    return Anfrage(SYSTEM.format(belege=BELEGE[einstellung.zitatart]), nutzer, antwortschema(codebuch, satzliste and len(satzliste)),
                   abschnitt, codebuch, startwert, tuple(satzliste or ()))


def prompt_kennung(codebuch: dict[str, Code], einstellung: Einstellung = STANDARD) -> str:
    """Kurzer Fingerabdruck von Anweisung und Codebuch. Ändert sich eines davon, ändert sich die Kennung."""
    text = SYSTEM + BELEGE[einstellung.zitatart] + codebuch_als_text(codebuch, einstellung.beispiele)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def lies_antwort(roh: str, codebuch: dict[str, Code], satzliste: tuple[str, ...] = ()) -> tuple[list[tuple[str, str]], list[str], str | None]:
    """Liefert (gültige Codes mit Zitat, erfundene Codes, Problem oder None). Satznummern werden zum Wortlaut des Satzes."""
    text = re.sub(r"^\s*```(?:json)?|```\s*$", "", roh.strip(), flags=re.IGNORECASE).strip()
    if not text.startswith("{"):
        a, b = text.find("{"), text.rfind("}")
        text = text[a:b + 1] if 0 <= a < b else text
    try:
        daten = json.loads(text)
    except ValueError:
        return [], [], "Antwort bricht mittendrin ab" if text.startswith("{") and not text.endswith("}") else "kein gültiges JSON"
    eintraege = daten.get("codes") if isinstance(daten, dict) else None
    if not isinstance(eintraege, list):
        return [], [], "Feld „codes“ fehlt"
    gueltig, erfunden, gesehen = [], [], set()
    for e in eintraege:
        if not isinstance(e, dict) or not isinstance(e.get("code"), str):
            return [], [], "Eintrag ohne Code"
        code, zitat, nummer = e["code"].strip(), e.get("zitat"), e.get("satz")
        if satzliste:
            zitat = satzliste[nummer - 1] if isinstance(nummer, int) and 1 <= nummer <= len(satzliste) else ""
        paar = (code, zitat if isinstance(zitat, str) else "")
        if code not in codebuch:
            erfunden.append(code)
        elif paar not in gesehen:                 # derselbe Code darf mehrere Zitate haben, jedes wird geprüft
            gesehen.add(paar)
            gueltig.append(paar)
    return gueltig, erfunden, None


def codiere(transkripte: list[Transkript], codebuch: dict[str, Code], modell: Modell, startwert: int = 1, fortschritt=None,
            einstellung: Einstellung = STANDARD) -> Codierlauf:
    lauf = Codierlauf(modell.name, modell.ist_ki, startwert, prompt_kennung(codebuch, einstellung), einstellung=einstellung,
                      steckbrief=dict(getattr(modell, "steckbrief", None) or {}))
    gesamt = sum(len(t.abschnitte) for t in transkripte)
    for t in transkripte:
        for a in t.abschnitte:
            lauf.einheiten.append(a.id)
            anfrage = baue_anfrage(codebuch, a, startwert, einstellung)
            roh = modell.antworte(anfrage)
            lauf.rohantworten.append((a.id, roh))
            gueltig, erfunden, problem = lies_antwort(roh, codebuch, anfrage.saetze)
            if problem:
                lauf.ungueltig.append((a.id, problem))
            lauf.erfundene_codes += [(a.id, c) for c in erfunden]
            lauf.codierungen += [Codierung(a.id, c, z, pruefe_zitat(z, a, t, codebuch)) for c, z in gueltig]
            if fortschritt:
                fortschritt(len(lauf.einheiten), gesamt)
    return lauf
