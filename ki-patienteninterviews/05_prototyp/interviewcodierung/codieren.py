"""Baut die Anfrage, liest die Antwort des Modells und prüft jedes Zitat."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field

from .daten import Abschnitt, Code, Transkript
from .modelle import Anfrage, Modell
from .zitate import Zitatpruefung, pruefe_zitat

SYSTEM = """Du hilfst bei einer qualitativen Inhaltsanalyse. Du wendest ein festes Codebuch auf einen Abschnitt aus einem Interview an.

Regeln:
1. Verwende nur Codes aus dem Codebuch. Erfinde keine neuen Codes.
2. Vergib einen Code nur, wenn die Definition im Abschnitt klar erfüllt ist. Mehrere Codes sind möglich.
3. Passt kein Code, gib eine leere Liste zurück.
4. Belege jeden Code mit einem Zitat. Kopiere den Wortlaut Zeichen für Zeichen aus dem Abschnitt. Ändere, kürze und ergänze nichts.
5. Zitiere nie aus der Interviewfrage. Sie dient nur zum Verständnis.
6. Antworte nur im vorgegebenen JSON-Format."""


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

    def als_mengen(self) -> dict[str, set[str]]:
        """Codes je Abschnitt; auch Abschnitte ohne Code sind enthalten."""
        mengen: dict[str, set[str]] = {e: set() for e in self.einheiten}
        for c in self.codierungen:
            mengen[c.abschnitt].add(c.code)
        return mengen


def codebuch_als_text(codebuch: dict[str, Code]) -> str:
    zeilen = []
    for c in codebuch.values():
        z = f"{c.code} | {c.name}: {c.definition}"
        if c.dazu:
            z += f"\n   Gehört dazu: {c.dazu}"
        if c.nicht_dazu:
            z += f"\n   Gehört nicht dazu: {c.nicht_dazu}"
        if c.beispiel:
            z += f"\n   Beispiel: „{c.beispiel}“"
        zeilen.append(z)
    return "\n".join(zeilen)


def antwortschema(codebuch: dict[str, Code]) -> dict:
    return {"type": "object", "required": ["codes"], "properties": {"codes": {"type": "array", "items": {
        "type": "object", "required": ["code", "zitat"],
        "properties": {"code": {"type": "string", "enum": list(codebuch)}, "zitat": {"type": "string"}}}}}}


def baue_anfrage(codebuch: dict[str, Code], abschnitt: Abschnitt, startwert: int = 1) -> Anfrage:
    nutzer = (f"CODEBUCH\n{codebuch_als_text(codebuch)}\n\n"
              f"INTERVIEWFRAGE (nur zum Verständnis, nicht zitieren)\n{abschnitt.frage or '(keine)'}\n\n"
              f"ABSCHNITT\n{abschnitt.text}\n\n"
              'ANTWORT als JSON: {"codes": [{"code": "...", "zitat": "..."}]}')
    return Anfrage(SYSTEM, nutzer, antwortschema(codebuch), abschnitt, codebuch, startwert)


def prompt_kennung(codebuch: dict[str, Code]) -> str:
    """Kurzer Fingerabdruck von Anweisung und Codebuch. Ändert sich eines davon, ändert sich die Kennung."""
    return hashlib.sha256((SYSTEM + codebuch_als_text(codebuch)).encode("utf-8")).hexdigest()[:12]


def lies_antwort(roh: str, codebuch: dict[str, Code]) -> tuple[list[tuple[str, str]], list[str], str | None]:
    """Liefert (gültige Codes mit Zitat, erfundene Codes, Problem oder None)."""
    text = re.sub(r"^\s*```(?:json)?|```\s*$", "", roh.strip(), flags=re.IGNORECASE).strip()
    if not text.startswith("{"):
        a, b = text.find("{"), text.rfind("}")
        text = text[a:b + 1] if 0 <= a < b else text
    try:
        daten = json.loads(text)
    except ValueError:
        return [], [], "kein gültiges JSON"
    eintraege = daten.get("codes") if isinstance(daten, dict) else None
    if not isinstance(eintraege, list):
        return [], [], "Feld „codes“ fehlt"
    gueltig, erfunden, gesehen = [], [], set()
    for e in eintraege:
        if not isinstance(e, dict) or not isinstance(e.get("code"), str):
            return [], [], "Eintrag ohne Code"
        code, zitat = e["code"].strip(), e.get("zitat")
        if code not in codebuch:
            erfunden.append(code)
        elif code not in gesehen:
            gesehen.add(code)
            gueltig.append((code, zitat if isinstance(zitat, str) else ""))
    return gueltig, erfunden, None


def codiere(transkripte: list[Transkript], codebuch: dict[str, Code], modell: Modell, startwert: int = 1, fortschritt=None) -> Codierlauf:
    lauf = Codierlauf(modell.name, modell.ist_ki, startwert, prompt_kennung(codebuch))
    gesamt = sum(len(t.abschnitte) for t in transkripte)
    for t in transkripte:
        for a in t.abschnitte:
            lauf.einheiten.append(a.id)
            roh = modell.antworte(baue_anfrage(codebuch, a, startwert))
            lauf.rohantworten.append((a.id, roh))
            gueltig, erfunden, problem = lies_antwort(roh, codebuch)
            if problem:
                lauf.ungueltig.append((a.id, problem))
            lauf.erfundene_codes += [(a.id, c) for c in erfunden]
            lauf.codierungen += [Codierung(a.id, c, z, pruefe_zitat(z, a, t)) for c, z in gueltig]
            if fortschritt:
                fortschritt(len(lauf.einheiten), gesamt)
    return lauf
