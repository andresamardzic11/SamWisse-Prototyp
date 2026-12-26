# Prototyp: Interviews codieren, Zitate prüfen, Übereinstimmung messen

Das Programm liest ein Transkript und ein Codebuch, ordnet Codes zu, prüft **jedes Zitat wörtlich am Original** und vergleicht das Ergebnis mit zwei Menschen. Es braucht nur Python ab Version 3.11, keine weiteren Pakete.

> Alle mitgelieferten Texte und Codierungen sind **künstlich** und frei erfunden (Dateiname beginnt mit `KUENSTLICH_`). Zahlen daraus sind **kein Forschungsergebnis**.

**Gibt es so etwas nicht schon?** Doch, zum Beispiel [QualiPilot](https://zenodo.org/records/24582265) von der Universität Witten/Herdecke: kostenlos, lokal, mit Oberfläche. Dieser Prototyp soll das nicht ersetzen. Er ist die Messstrecke für die Studie: gleiche Abschnitte für alle, Prüfung jedes Zitats, Übereinstimmung mit 95-%-Bereich.

## Ausprobieren

Im Ordner `05_prototyp` eine Eingabeaufforderung öffnen:

```
python -m interviewcodierung demo
python -m unittest discover -s tests -t .
```

Der erste Befehl rechnet alles mit einem Platzhalter durch und schreibt Berichte nach `ergebnisse_kuenstlich`. Der zweite startet die 62 Tests. Einen fertigen Beispielbericht findest du in `beispiele/KUENSTLICH_beispielbericht.md`.

## Mit eigenen Texten arbeiten

**1. Transkript** als Textdatei (UTF-8), eine Datei pro Interview:

```
I: Wie läuft die Kontrolle ab?
B: Alle sechs Monate gehe ich zur Kardiologin.
```

`I` ist die interviewende, `B` oder `P` die befragte Person. Andere Kürzel gibst du mit `--befragte` oder `--interviewer` an. Zeitmarken vor dem Kürzel wie `[00:01:23] B:` sind erlaubt. Unbekannte Kürzel meldet das Programm als Fehler. PDF-Dateien vorher in Text umwandeln und kurz durchsehen.

**2. Codebuch** als CSV mit den Spalten `code;name;definition`, freiwillig auch `gehoert_dazu;gehoert_nicht_dazu;ankerbeispiel`.

**3. Codierblätter** für die Menschen erzeugen. So arbeiten alle mit denselben Abschnitten:

```
python -m interviewcodierung vorlage --transkripte transkripte --ausgabe person1.csv
```

In Excel die Spalte `codes` ausfüllen, zum Beispiel `K01, K05`. Leer heißt „geprüft, kein Code“. Fehlt eine Zeile, bricht das Programm ab.

**4. Modell laufen lassen und vergleichen:**

```
python -m interviewcodierung codieren --transkripte transkripte --codebuch codebuch.csv ^
    --modell ollama:llama3.2:3b --laeufe 3 ^
    --mensch1 person1.csv --mensch2 person2.csv --konsens konsens.csv --ausgabe ergebnisse
```

Das `^` am Zeilenende gilt für Windows, unter Linux und macOS ist es `\`. Bricht ein langer Lauf ab, einfach denselben Befehl noch einmal starten: Fertige Antworten liegen in `zwischenstand.jsonl` und werden übernommen.

## Modell austauschen

| Modell | Bedeutung |
|---|---|
| `platzhalter` | sucht Stichworte aus dem Codebuch. **Keine KI**, dient als Test und als einfache Vergleichslinie |
| `platzhalter-fehler` | baut absichtlich falsche Zitate ein und zeigt, ob die Prüfung sie findet |
| `ollama:<name>` | lokales Sprachmodell über [Ollama](https://ollama.com) |

Ein weiteres Modell braucht nur eine Klasse mit `name`, `ist_ki` und `antworte(anfrage) -> str`. Eintragen in `erzeuge_modell` in `interviewcodierung/modelle.py`.

**Datenschutz:** Die Ollama-Anbindung spricht nur mit dem eigenen Rechner. Andere Adressen sind gesperrt, bis du `--server-erlaubt` angibst. Das `.gitignore` hält `transkripte/`, `daten/` und `ergebnisse*/` aus dem Repository heraus.

## Was geprüft wird

**Zitate:** `wörtlich`, `nur Schreibweise anders`, `gekürzt`, `falsche Stelle` (anderer Abschnitt oder Interviewfrage), `verändert`, `nicht gefunden`, `kein Zitat`. Die Suche beachtet Wortgrenzen: „eine Angst“ gilt nicht als wörtlich, wenn im Text „k**eine Angst**“ steht.

**Übereinstimmung:** Cohens Kappa, Gwets AC1, Krippendorffs Alpha, F1, Prozent. Der 95-%-Bereich entsteht durch Neuziehen ganzer Interviews. Unter zehn Interviews gibt das Programm keine Entscheidung aus.

## Was getestet ist und was nicht

- ✔ 62 Tests unter Python 3.11, 3.12 und 3.13. 13 absichtlich eingebaute Programmfehler wurden alle erkannt.
- ✔ Kappa, F1, Alpha und AC1 stimmen auf Zufallsdaten mit den Paketen scikit-learn, krippendorff und irrCAC überein.
- ✘ **Nicht mit einem echten Sprachmodell getestet.** Die Ollama-Anbindung lief nur gegen einen Nachbau der Schnittstelle. Kleine Modelle werden vermutlich Anpassungen am Prompt brauchen.
- ✘ Nicht unter Windows getestet, nur unter Linux.
