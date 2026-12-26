"""Austauschbare Modellanbindung.

Jedes Modell hat einen Namen und eine Methode `antworte(anfrage) -> str`. Mehr braucht es nicht.
Ein neues Modell einbinden: Klasse schreiben und in `erzeuge_modell` eintragen.

Vorhanden:
    platzhalter          sucht Stichworte, ist KEINE KI; für Tests und als einfache Vergleichslinie
    platzhalter-fehler   wie oben, baut aber absichtlich falsche Zitate ein (testet die Zitatprüfung)
    ollama:<modellname>  lokales Sprachmodell über Ollama, z. B. ollama:llama3.2:3b
"""
from __future__ import annotations

import hashlib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from .daten import SATZENDE, Abschnitt, Code


@dataclass(frozen=True)
class Anfrage:
    system: str                  # Anweisung für das Sprachmodell
    nutzer: str                  # Codebuch, Frage und Abschnitt als Text
    schema: dict                 # gewünschtes Antwortformat (JSON-Schema)
    abschnitt: Abschnitt         # nur für regelbasierte Verfahren
    codebuch: dict[str, Code]
    startwert: int = 1


class Modell(Protocol):
    name: str
    ist_ki: bool

    def antworte(self, anfrage: Anfrage) -> str: ...


class Modellfehler(RuntimeError):
    """Das Modell ist nicht erreichbar oder antwortet nicht wie erwartet."""


class StichwortPlatzhalter:
    """Vergibt einen Code, wenn eines seiner Stichworte vorkommt. Zitat ist der Satz mit dem Stichwort."""
    name = "platzhalter"
    ist_ki = False

    def antworte(self, anfrage: Anfrage) -> str:
        return json.dumps({"codes": self._treffer(anfrage)}, ensure_ascii=False)

    @staticmethod
    def _treffer(anfrage: Anfrage) -> list[dict]:
        saetze, liste = SATZENDE.split(anfrage.abschnitt.text), []
        for code in anfrage.codebuch.values():
            satz = next((s for s in saetze for w in code.stichworte if w in s.lower()), None)
            if satz:
                liste.append({"code": code.code, "zitat": satz})
        return liste


class FehlerPlatzhalter(StichwortPlatzhalter):
    """Baut der Reihe nach bekannte Fehler ein. So lässt sich zählen, ob die Zitatprüfung alle findet."""
    name = "platzhalter-fehler"
    ARTEN = ("nicht_gefunden", "veraendert", "gekuerzt", "falsche_stelle", "kein_zitat")

    def __init__(self) -> None:
        self.eingebaut: list[tuple[str, str, str]] = []     # (Abschnitt, Code, erwartete Klasse)
        self._n = 0

    def antworte(self, anfrage: Anfrage) -> str:
        liste = self._treffer(anfrage)
        for eintrag in liste:
            self._n += 1
            if self._n % 2:                                 # jedes zweite Zitat bleibt richtig
                continue
            art = self.ARTEN[(self._n // 2 - 1) % len(self.ARTEN)]
            neu = self._verfaelsche(eintrag["zitat"], art, anfrage)
            if neu is not None:
                eintrag["zitat"] = neu
                self.eingebaut.append((anfrage.abschnitt.id, eintrag["code"], art))
        return json.dumps({"codes": liste}, ensure_ascii=False)

    @staticmethod
    def _verfaelsche(zitat: str, art: str, anfrage: Anfrage) -> str | None:
        w = zitat.split()
        if art == "nicht_gefunden":
            return "Das ganze Verfahren fand ich damals würdelos und viel zu teuer."
        if art == "kein_zitat":
            return ""
        if art == "falsche_stelle":
            return anfrage.abschnitt.frage if len(anfrage.abschnitt.frage.split()) >= 3 else None
        if len(w) < 6:
            return None
        if art == "veraendert":
            return " ".join(w[:2] + ["wirklich"] + w[2:])
        return " ".join(w[:2]) + " […] " + " ".join(w[-2:])


@dataclass
class OllamaModell:
    """Lokales Sprachmodell über die Schnittstelle von Ollama (https://ollama.com).

    Aus Datenschutzgründen sind nur Adressen auf dem eigenen Rechner erlaubt. Ein Rechner der
    Hochschule muss mit `server_erlaubt=True` bewusst freigegeben werden.
    """
    modell: str
    adresse: str = "http://127.0.0.1:11434"
    server_erlaubt: bool = False
    temperatur: float = 0.0
    kontext: int = 4096
    zeitlimit: int = 600
    ist_ki: bool = field(default=True, init=False)

    def __post_init__(self) -> None:
        rechner = urllib.parse.urlparse(self.adresse).hostname or ""
        if rechner not in ("localhost", "127.0.0.1", "::1") and not self.server_erlaubt:
            raise Modellfehler(f"„{rechner}“ ist nicht dein eigener Rechner. Interviewdaten würden ihn verlassen. "
                               "Nur nach Freigabe durch den Datenschutz mit --server-erlaubt verwenden.")

    @property
    def name(self) -> str:
        return f"ollama:{self.modell}"

    def antworte(self, anfrage: Anfrage) -> str:
        inhalt = {
            "model": self.modell,
            "messages": [{"role": "system", "content": anfrage.system}, {"role": "user", "content": anfrage.nutzer}],
            "stream": False,
            "format": anfrage.schema,
            "options": {"temperature": self.temperatur, "seed": anfrage.startwert, "num_ctx": self.kontext},
        }
        req = urllib.request.Request(self.adresse.rstrip("/") + "/api/chat", json.dumps(inhalt).encode("utf-8"),
                                     {"Content-Type": "application/json"})
        # Kein Proxy: Anfragen an den eigenen Rechner dürfen nicht über fremde Server laufen.
        oeffner = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with oeffner.open(req, timeout=self.zeitlimit) as antwort:
                daten = json.loads(antwort.read().decode("utf-8"))
            return daten["message"]["content"]
        except urllib.error.HTTPError as e:
            raise Modellfehler(f"Ollama meldet Fehler {e.code}. Ist das Modell „{self.modell}“ installiert?") from e
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise Modellfehler(f"Ollama ist unter {self.adresse} nicht erreichbar: {e}") from e
        except (KeyError, TypeError, ValueError) as e:
            raise Modellfehler("Ollama hat unerwartet geantwortet.") from e


class MitZwischenstand:
    """Merkt sich jede Antwort in einer Datei. Bricht ein langer Lauf ab, geht es beim nächsten Start dort weiter.

    Eine gespeicherte Antwort gilt nur für genau dieselbe Anfrage: gleiches Modell, gleicher Startwert, gleicher Text.
    """

    def __init__(self, modell: Modell, datei: str | Path) -> None:
        self.modell, self.datei = modell, Path(datei)
        self.name, self.ist_ki = modell.name, modell.ist_ki
        self.uebernommen = 0
        self._bekannt: dict[str, str] = {}
        if self.datei.exists():
            for zeile in self.datei.read_text(encoding="utf-8").splitlines():
                try:
                    eintrag = json.loads(zeile)
                    self._bekannt[eintrag["anfrage"]] = eintrag["antwort"]
                except (ValueError, KeyError, TypeError):
                    continue                                  # halb geschriebene letzte Zeile nach einem Abbruch

    def antworte(self, anfrage: Anfrage) -> str:
        inhalt = json.dumps([self.name, getattr(self.modell, "temperatur", None), anfrage.startwert, anfrage.system, anfrage.nutzer])
        kennung = hashlib.sha256(inhalt.encode("utf-8")).hexdigest()
        if kennung in self._bekannt:
            self.uebernommen += 1
            return self._bekannt[kennung]
        antwort = self.modell.antworte(anfrage)
        self.datei.parent.mkdir(parents=True, exist_ok=True)
        with self.datei.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"abschnitt": anfrage.abschnitt.id, "anfrage": kennung, "antwort": antwort}, ensure_ascii=False) + "\n")
        self._bekannt[kennung] = antwort
        return antwort


def erzeuge_modell(bezeichnung: str, *, adresse: str | None = None, server_erlaubt: bool = False) -> Modell:
    if bezeichnung == "platzhalter":
        return StichwortPlatzhalter()
    if bezeichnung == "platzhalter-fehler":
        return FehlerPlatzhalter()
    if re.fullmatch(r"ollama:.+", bezeichnung):
        extra = {"adresse": adresse} if adresse else {}
        return OllamaModell(bezeichnung.split(":", 1)[1], server_erlaubt=server_erlaubt, **extra)
    raise Modellfehler(f"Unbekanntes Modell „{bezeichnung}“. Möglich: platzhalter, platzhalter-fehler, ollama:<name>.")
