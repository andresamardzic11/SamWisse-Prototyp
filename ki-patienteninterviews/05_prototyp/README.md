# Prototyp: Interviews codieren, Zitate prüfen, Übereinstimmung messen

Das Programm liest ein Transkript und ein Codebuch, ordnet Codes zu, prüft **jedes Zitat wörtlich am Original** und vergleicht das Ergebnis mit zwei Menschen. Es braucht nur Python ab Version 3.11, keine weiteren Pakete. Ausnahme: Für PDF-Dateien ist `pdftotext` oder das Paket `pypdf` nötig.

> Alle mitgelieferten Texte und Codierungen sind **künstlich** und frei erfunden (Dateiname beginnt mit `KUENSTLICH_`). Zahlen daraus sind **kein Forschungsergebnis**.

**Gibt es so etwas nicht schon?** Doch, zum Beispiel [QualiPilot](https://zenodo.org/records/24582265) von der Universität Witten/Herdecke: kostenlos, lokal, mit Oberfläche. Dieser Prototyp soll das nicht ersetzen. Er ist die Messstrecke für die Studie: gleiche Abschnitte für alle, Prüfung jedes Zitats, Übereinstimmung mit 95-%-Bereich.

## Ausprobieren

Im Ordner `05_prototyp` eine Eingabeaufforderung öffnen:

```
python -m interviewcodierung demo
python -m unittest discover -s tests -t .
```

Der erste Befehl rechnet alles mit einem Platzhalter durch und schreibt Berichte nach `ergebnisse_kuenstlich`. Der zweite startet die 125 Tests. Einen fertigen Beispielbericht findest du in `beispiele/KUENSTLICH_beispielbericht.md`.

## Mit eigenen Texten arbeiten

**1. Transkripte umwandeln.** Liest Word (.docx), RTF, PDF und Text und schreibt einfache Textdateien:

```
python -m interviewcodierung umwandeln --eingabe daten --ausgabe transkripte
```

Am Wortlaut ändert das Programm nichts. Es fügt nur umbrochene Zeilen zusammen und entfernt Seitenzahlen, Zeilennummern und Zeitmarken. Was es getan hat, steht in `umwandlung_protokoll.md`. Vergleiche bei jeder Datei ein paar Stellen mit dem Original.

Danach sieht ein Transkript so aus:

```
I: Wie läuft die Kontrolle ab?
B: Alle sechs Monate gehe ich zur Kardiologin.
```

`I` ist die interviewende, `B` oder `P` die befragte Person. Andere Kürzel gibst du mit `--befragte` oder `--interviewer` an. Unbekannte Kürzel meldet das Programm als Fehler.

**2. Codebuch** als CSV mit den Spalten `code;name;definition`, freiwillig auch `gehoert_dazu;gehoert_nicht_dazu;ankerbeispiel`.

**3. Codierblätter** für die Menschen erzeugen. So arbeiten alle mit denselben Abschnitten:

```
python -m interviewcodierung vorlage --transkripte transkripte --ausgabe person1.csv
```

In Excel die Spalte `codes` ausfüllen, zum Beispiel `K01, K05`, und wieder als CSV speichern. Leer heißt „geprüft, kein Code“. Fehlt eine Zeile, bricht das Programm ab. Regeln für schwierige Fälle stehen in der Codieranleitung (`07_startmaterial`).

**4. Die beiden Menschen vergleichen.** Zeigt, ob die Startbedingung erfüllt ist (Alpha mindestens 0,67), und schreibt eine Vorlage für den Konsens:

```
python -m interviewcodierung abstimmen --transkripte transkripte --codebuch codebuch.csv ^
    --mensch1 person1.csv --mensch2 person2.csv --ausgabe abstimmung
```

In `konsens_vorlage.csv` ist alles ausgefüllt, wo beide gleich codiert haben. Offene Stellen tragen ein `?`. Solange eines übrig ist, nimmt das Programm die Datei nicht an.

**5. Modell laufen lassen und vergleichen:**

```
python -m interviewcodierung codieren --transkripte transkripte --codebuch codebuch.csv ^
    --modell ollama:llama3.2:3b ^
    --mensch1 person1.csv --mensch2 person2.csv --konsens konsens.csv --ausgabe ergebnisse
```

Das `^` am Zeilenende gilt für Windows, unter Linux und macOS ist es `\`. Bricht ein langer Lauf ab, einfach denselben Befehl noch einmal starten: Fertige Antworten liegen in `zwischenstand.jsonl` und werden übernommen.

| Zusatz | Wirkung |
|---|---|
| `--zitate satz` | Das Modell nennt nur Satznummern, den Wortlaut setzt das Programm ein. Falsche Zitate sind damit ausgeschlossen |
| `--ohne-beispiele` | Ankerbeispiele aus dem Codebuch werden nicht mitgeschickt |
| `--laeufe 3 --temperatur 0,7` | Zeigt, wie stabil das Modell ist: drei Durchläufe, bei denen die Antworten schwanken dürfen. Bitte in einen eigenen Ordner schreiben. Für das Ergebnis genügt ein Durchlauf mit Temperatur 0 (Standard) |
| `--kontext 8192` | Mehr Platz für lange Codebücher (Standard: 4096 Token). Reicht der Platz nicht, meldet sich das Programm |

**6. Zwei Läufe gegenüberstellen,** zum Beispiel freie Zitate und Satznummern:

```
python -m interviewcodierung gegenueberstellen --a ergebnisse_frei --b ergebnisse_satz ^
    --codebuch codebuch.csv --mensch1 person1.csv --mensch2 person2.csv
```

## Modell austauschen

| Modell | Bedeutung |
|---|---|
| `platzhalter` | sucht Stichworte aus dem Codebuch. **Keine KI**, dient als Test und als einfache Vergleichslinie |
| `platzhalter-fehler` | baut absichtlich falsche Zitate ein und zeigt, ob die Prüfung sie findet |
| `ollama:<name>` | lokales Sprachmodell über [Ollama](https://ollama.com) |

Ein weiteres Modell braucht nur eine Klasse mit `name`, `ist_ki` und `antworte(anfrage) -> str`. Eintragen in `erzeuge_modell` in `interviewcodierung/modelle.py`.

Der Bericht nennt zu jedem Ollama-Modell Prüfsumme, Größe, Komprimierung und Version. So lässt sich später genau sagen, womit gerechnet wurde.

**Schutz vor Aussetzern:** Kleine Modelle schreiben Umlaute gern als Zeichencode (`\u00fc` für „ü“) und treffen dabei manchmal das falsche Zeichen. Das Programm erlaubt deshalb nur Codes für ä, ö, ü, ß und übliche Satzzeichen und begrenzt jede Antwort auf 1000 Token. Stimmen in einem Zitat nur die Umlaute nicht, steht das im Bericht dabei. Bricht eine Antwort trotzdem ab, zählt der Abschnitt als „kein Code“ und steht im Bericht. Manche Modelle „denken“ erst seitenlang laut nach. Lässt sich das nicht abschalten, bricht das Programm mit einem Hinweis ab. Nimm dann eine Instruct-Fassung.

**Datenschutz:** Die Ollama-Anbindung spricht nur mit dem eigenen Rechner. Andere Adressen sind gesperrt, bis du `--server-erlaubt` angibst. Das `.gitignore` hält alles aus dem Repository heraus, was Interviewtext enthalten kann: Transkripte, Codierblätter, Konsens und Ergebnisse. Ausgenommen sind nur die künstlichen Beispiele.

## Was geprüft wird

**Zitate:** `wörtlich`, `nur Schreibweise anders`, `gekürzt`, `aus dem Codebuch` (das Modell gibt ein Ankerbeispiel oder eine Definition als Interviewzitat aus), `falsche Stelle` (anderer Abschnitt oder Interviewfrage), `verändert`, `nicht gefunden`, `kein Zitat`. Die Suche beachtet Wortgrenzen: „eine Angst“ gilt nicht als wörtlich, wenn im Text „k**eine Angst**“ steht.

Belegt das Modell einen Code mit mehreren Zitaten, wird jedes geprüft. Für die Übereinstimmung zählt der Code je Abschnitt einmal.

**Übereinstimmung:** Cohens Kappa, Gwets AC1, Krippendorffs Alpha, F1, Prozent. Für den Kappa-Unterschied und den Anteil falscher Zitate gibt es einen 95-%-Bereich. Er entsteht durch Neuziehen ganzer Interviews. Unter zehn Interviews gibt das Programm keine Entscheidung aus.

## Was getestet ist und was nicht

- ✔ 125 Tests unter Python 3.11, 3.12 und 3.13. 48 absichtlich eingebaute Programmfehler wurden alle erkannt.
- ✔ Generalprobe in Studiengröße: 14 künstliche Interviews als PDF mit 707 Abschnitten, von der Umwandlung bis zum Bericht (mit Platzhalter).
- ✔ Kappa, F1, Alpha und AC1 stimmen auf Zufallsdaten mit den Paketen scikit-learn, krippendorff und irrCAC überein.
- ✔ Umwandlung: Zwölf mit Word-Bibliothek und LibreOffice erzeugte Dateien (mit Kopfzeilen, Zeilennummern, Zeitmarken, Tabellen) ergaben Wort für Wort den Ausgangstext.
- ✔ Läufe mit drei echten Sprachmodellen über Ollama, nur mit den künstlichen Texten: siehe [Funktionstest](funktionstest_sprachmodelle.md).
- ✘ Nicht mit den echten Transkripten getestet. Ihr genauer Aufbau ist unbekannt, solange sie nicht heruntergeladen sind.
- ✘ Nicht unter Windows und nicht auf einer Grafikkarte getestet, nur unter Linux auf dem Prozessor.
