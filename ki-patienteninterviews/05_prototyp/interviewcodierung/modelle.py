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
from functools import cached_property
from pathlib import Path
from typing import Protocol

from .daten import Abschnitt, Code, teile_in_saetze


@dataclass(frozen=True)
class Anfrage:
    system: str                  # Anweisung für das Sprachmodell
    nutzer: str                  # Codebuch, Frage und Abschnitt als Text
    schema: dict                 # gewünschtes Antwortformat (JSON-Schema)
    abschnitt: Abschnitt         # nur für regelbasierte Verfahren
    codebuch: dict[str, Code]
    startwert: int = 1
    saetze: tuple[str, ...] = ()  # gefüllt, wenn das Modell Satznummern statt Zitate nennen soll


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
        treffer = self._treffer(anfrage)
        if anfrage.saetze:
            treffer = [{"code": t["code"], "satz": anfrage.saetze.index(t["zitat"]) + 1} for t in treffer]
        return json.dumps({"codes": treffer}, ensure_ascii=False)

    @staticmethod
    def _treffer(anfrage: Anfrage) -> list[dict]:
        text = anfrage.abschnitt.text
        saetze, liste = [text[a:b] for a, b in teile_in_saetze(text)], []
        for code in anfrage.codebuch.values():
            satz = next((s for s in saetze for w in code.stichworte if w in s.lower()), None)
            if satz:
                liste.append({"code": code.code, "zitat": satz})
        return liste


class FehlerPlatzhalter(StichwortPlatzhalter):
    """Baut der Reihe nach bekannte Fehler ein. So lässt sich zählen, ob die Zitatprüfung alle findet."""
    name = "platzhalter-fehler"
    ARTEN = ("nicht_gefunden", "veraendert", "gekuerzt", "falsche_stelle", "kein_zitat", "aus_codebuch")

    def __init__(self) -> None:
        self.eingebaut: list[tuple[str, str, str]] = []     # (Abschnitt, Code, erwartete Klasse)
        self._n = 0

    def antworte(self, anfrage: Anfrage) -> str:
        if anfrage.saetze:
            raise Modellfehler("„platzhalter-fehler“ baut falsche Zitate ein. Das geht nur mit --zitate frei.")
        liste = self._treffer(anfrage)
        for eintrag in liste:
            self._n += 1
            if self._n % 2:                                 # jedes zweite Zitat bleibt richtig
                continue
            art = self.ARTEN[(self._n // 2 - 1) % len(self.ARTEN)]
            neu = self._verfaelsche(eintrag["zitat"], art, anfrage, eintrag["code"])
            if neu is not None:
                eintrag["zitat"] = neu
                self.eingebaut.append((anfrage.abschnitt.id, eintrag["code"], art))
        return json.dumps({"codes": liste}, ensure_ascii=False)

    @staticmethod
    def _verfaelsche(zitat: str, art: str, anfrage: Anfrage, code: str) -> str | None:
        w = zitat.split()
        if art == "aus_codebuch":
            return anfrage.codebuch[code].beispiel or None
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
    kontext: int = 4096          # so viel Text (in Token) sieht das Modell höchstens, Anfrage und Antwort zusammen
    antwortlaenge: int = 1000    # Obergrenze in Token, damit eine Endlosschleife nicht den ganzen Lauf aufhält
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
            "think": False,              # manche Modelle "denken" sonst erst seitenlang laut nach
            "format": anfrage.schema,
            "options": {"temperature": self.temperatur, "seed": anfrage.startwert, "num_ctx": self.kontext,
                        "num_predict": self.antwortlaenge},
        }
        try:
            antwort = self._frage("/api/chat", inhalt)
            text, laenge = antwort["message"]["content"], int(antwort.get("prompt_eval_count") or 0)
            gedacht = antwort["message"].get("thinking")
        except urllib.error.HTTPError as e:
            raise Modellfehler(self._erklaere(e.code, e.read().decode("utf-8", errors="replace")[:300])) from e
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise Modellfehler(f"Ollama ist unter {self.adresse} nicht erreichbar: {e}") from e
        except (KeyError, TypeError, ValueError) as e:
            raise Modellfehler("Ollama hat unerwartet geantwortet.") from e
        if laenge + self.antwortlaenge > self.kontext:       # sonst fällt der Anfang der Anfrage womöglich unbemerkt weg
            raise Modellfehler(f"Codebuch und Abschnitt brauchen {laenge} Token, für die Antwort sind {self.antwortlaenge} reserviert. "
                               f"Das passt nicht in den Kontext von {self.kontext}. Bitte --kontext erhöhen oder das Codebuch kürzen.")
        if gedacht and not text.strip():
            raise Modellfehler(f"„{self.modell}“ denkt erst lange laut nach und kam dabei nicht zu einer Antwort. Bei diesem Modell lässt sich das nicht "
                               "abschalten. Bitte eine Fassung ohne Denkmodus wählen, oft an „instruct“ im Namen zu erkennen.")
        return text

    def _erklaere(self, code: int, meldung: str) -> str:
        if code == 404:
            return f"Ollama kennt das Modell „{self.modell}“ nicht (Fehler 404). Erst laden mit: ollama pull {self.modell}"
        if "context" in meldung.lower():
            return f"Codebuch und Abschnitt passen nicht in den Kontext von {self.kontext} Token. Bitte --kontext erhöhen oder das Codebuch kürzen."
        return f"Ollama meldet Fehler {code}: {meldung}"

    def _frage(self, pfad: str, inhalt: dict | None = None) -> dict:
        req = urllib.request.Request(self.adresse.rstrip("/") + pfad, json.dumps(inhalt).encode("utf-8") if inhalt else None,
                                     {"Content-Type": "application/json"})
        # Kein Proxy: Anfragen an den eigenen Rechner dürfen nicht über fremde Server laufen.
        oeffner = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with oeffner.open(req, timeout=self.zeitlimit) as antwort:
            return json.loads(antwort.read().decode("utf-8"))

    @cached_property
    def steckbrief(self) -> dict:
        """Genaue Fassung des Modells. Der Name allein reicht nicht: „llama3.2:3b“ kann sich nach einem Update ändern."""
        try:
            name = self.modell if ":" in self.modell else self.modell + ":latest"
            eintrag = next(m for m in self._frage("/api/tags")["models"] if m.get("name") == name)
            d = eintrag.get("details", {})
            return {"pruefsumme": eintrag["digest"][:16], "groesse": d.get("parameter_size"), "komprimierung": d.get("quantization_level"),
                    "ollama": self._frage("/api/version").get("version"), "temperatur": self.temperatur, "kontext": self.kontext,
                    "antwortlaenge": self.antwortlaenge}
        except (urllib.error.URLError, OSError, KeyError, TypeError, ValueError, StopIteration):
            return {}                    # fehlt der Steckbrief, soll der Lauf trotzdem gehen


class MitZwischenstand:
    """Merkt sich jede Antwort in einer Datei. Bricht ein langer Lauf ab, geht es beim nächsten Start dort weiter.

    Eine gespeicherte Antwort gilt nur für genau dieselbe Anfrage: gleiches Modell, gleicher Startwert, gleicher Text.
    """

    def __init__(self, modell: Modell, datei: str | Path) -> None:
        self.modell, self.datei = modell, Path(datei)
        self.name, self.ist_ki = modell.name, modell.ist_ki
        self.steckbrief = getattr(modell, "steckbrief", {})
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
        fassung = [self.name, self.steckbrief.get("pruefsumme"), *(getattr(self.modell, x, None) for x in ("temperatur", "kontext", "antwortlaenge"))]
        inhalt = json.dumps([*fassung, anfrage.startwert, anfrage.system, anfrage.nutzer, anfrage.schema], sort_keys=True)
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


def erzeuge_modell(bezeichnung: str, *, adresse: str | None = None, server_erlaubt: bool = False, kontext: int | None = None,
                   temperatur: float = 0.0) -> Modell:
    if bezeichnung == "platzhalter":
        return StichwortPlatzhalter()
    if bezeichnung == "platzhalter-fehler":
        return FehlerPlatzhalter()
    if re.fullmatch(r"ollama:.+", bezeichnung):
        extra = {k: w for k, w in (("adresse", adresse), ("kontext", kontext), ("temperatur", temperatur)) if w}
        return OllamaModell(bezeichnung.split(":", 1)[1], server_erlaubt=server_erlaubt, **extra)
    raise Modellfehler(f"Unbekanntes Modell „{bezeichnung}“. Möglich: platzhalter, platzhalter-fehler, ollama:<name>.")
