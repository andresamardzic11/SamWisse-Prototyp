# Funktionstest mit echten Sprachmodellen

> **KÜNSTLICHE TEXTE. KEIN FORSCHUNGSERGEBNIS.** Grundlage sind drei frei erfundene Kurzinterviews mit 27 Abschnitten. Der Test zeigt nur, ob das Programm mit echten Modellen läuft und ob die Zitatprüfung echte Fehler findet. Er sagt nichts darüber, wie gut KI codiert oder welches Modell besser ist.

Stand: 26.12.2026

## Kurz gesagt

- **Die Anbindung funktioniert** mit drei echten Modellen: 189 Anfragen, 0 unlesbare Antworten, 0 erfundene Codes. Ein viertes Modell war ungeeignet (siehe Punkt 3).
- **Die Zitatprüfung findet echte Fehler,** nicht nur eingebaute. Mit Ankerbeispielen in der Anfrage waren falsch: 10 von 28 Zitaten bei Llama 3.2 3B (9 davon aus dem Codebuch), 3 von 29 Zitaten bei Gemma 3 4B (2 davon aus dem Codebuch) und 0 von 29 Zitaten bei Llama 3.1 8B.
- **Fünf Dinge zeigten sich erst mit echten Modellen.** Programm und Studienplan sind angepasst (siehe unten). Mit dem Platzhalter allein wären sie erst mitten in der Studie aufgefallen.

## Aufbau

- **Rechner:** 4 Prozessorkerne (Intel Xeon, 2,1 GHz), keine Grafikkarte. Dieser Prozessor hat Spezialbefehle für solche Berechnungen (AMX). Ein normaler PC-Prozessor ist vermutlich langsamer, eine Grafikkarte vermutlich schneller.
- **Einstellungen:** Ollama 0.40.26, Temperatur 0, Startwert 1, ein Durchlauf, ein Abschnitt pro Anfrage, Kontext 4096 Token, Antwort höchstens 1000 Token.
- **Modelle:** aus dem Verzeichnis `ai/` bei Docker Hub geladen, Prüfsummen verglichen. Die Modelldateien liegen nicht in diesem Ordner.

| Modell | Name in Ollama | Prüfsumme | Komprimierung | belegter Speicher |
|---|---|---|---|---:|
| Llama 3.2 3B | `llama3.2:3b` | `bb61985618a1` | Q4_K_M | 2,9 GB |
| Gemma 3 4B | `gemma3:4b` | `6dc3cb186bac` | Q4_K_M | 3,4 GB |
| Llama 3.1 8B | `llama3.1:8b` | `f03de64f6613` | Q4_K_M | 5,7 GB |

## Ergebnis

| Modell | Variante | Codes | Zitate | falsch | davon aus dem Codebuch | andere Fehler | Sekunden je Abschnitt |
|---|---|---:|---:|---:|---:|---|---:|
| Llama 3.2 3B | freie Zitate, mit Beispielen | 27 | 28 | 10 | 9 | verändert 1 | 9,4 |
| Llama 3.2 3B | freie Zitate, ohne Beispiele | 28 | 28 | 5 | 2 | verändert 2, nicht gefunden 1 | 7,0 |
| Llama 3.2 3B | Satznummern, ohne Beispiele | 31 | 32 | entfällt | entfällt | – | 6,0 |
| Gemma 3 4B | freie Zitate, mit Beispielen | 28 | 29 | 3 | 2 | verändert 1 | 9,9 |
| Gemma 3 4B | freie Zitate, ohne Beispiele | 27 | 29 | 0 | 0 | – | 12,9 |
| Gemma 3 4B | Satznummern, ohne Beispiele | 27 | 29 | entfällt | entfällt | – | 10,1 |
| Llama 3.1 8B | freie Zitate, mit Beispielen | 25 | 29 | 0 | 0 | – | 23,9 |

„Falsch“ heißt: nicht wörtlich und nicht nur in der Schreibweise anders. Es gibt mehr Zitate als Codes, weil Modelle einen Code manchmal zweimal belegen. Bei Satznummern setzt das Programm den Wortlaut ein, falsche Zitate sind dann ausgeschlossen. Ob der Satz passt, muss trotzdem ein Mensch prüfen. Die Zeiten sind grob, nebenbei liefen andere kleine Aufgaben.

**Warum hier keine Kappa-Werte stehen:** Das Programm berechnet sie. Aber Texte, Codebuch und „menschliche“ Codierungen sind alle von derselben Hand erfunden. Eine Zahl dazu würde nur falsch verstanden.

## Was der Test gezeigt hat

**1. Modelle geben Beispiele aus dem Codebuch als Interviewzitat aus.** Ein Fall aus dem Test (Llama 3.2 3B, erfundener Text):

| | |
|---|---|
| Im erfundenen Interview steht | „Ich entscheide mit, das ist schließlich mein Körper.“ |
| Angebliches Zitat der KI | „Ob das nötig ist, soll der Arzt entscheiden, dafür hat er studiert.“ |
| Woher es stammt | Ankerbeispiel im Codebuch. Es sagt das Gegenteil |

*Abhilfe:* eigene Fehlerklasse „aus dem Codebuch“, ein ausdrückliches Verbot in der Anweisung und die Zusätze `--ohne-beispiele` und `--zitate satz`. Das Verbot allein reichte nicht. Ohne Beispiele in der Anfrage waren noch falsch: 5 von 28 Zitaten bei Llama 3.2 3B und 0 von 29 Zitaten bei Gemma 3 4B. Llama 3.2 3B schrieb dann zweimal Definitionen aus dem Codebuch ab, und ein Satz war frei erfunden („Ich hatte keine Angst, dass es etwas mit meiner Gesundheit zu tun hat.“).

**2. Umlaute können ein Modell in eine Endlosschleife schicken.** Llama 3.2 3B schrieb das „ü“ in „überwiesen“ als falschen Zeichencode und wiederholte das Wort dann ohne Ende. *Abhilfe:* Erlaubt sind nur noch Codes für ä, ö, ü, ß und übliche Satzzeichen, und jede Antwort hat eine Höchstlänge. Zeichencodes ganz zu verbieten war keine Lösung, dann schrieb das Modell „Hausarztin“. Stimmen in einem Zitat nur die Umlaute nicht, steht das jetzt im Bericht. So wird ein technischer Fehler nicht mit einem erfundenen Zitat verwechselt.

**3. Manche Modelle denken nur laut nach.** Die Fassung „Qwen3 4B Thinking 2507“ schrieb über 400 Wortteile Vorüberlegung für den ersten kurzen Abschnitt und war noch nicht fertig. Ich habe den Lauf abgebrochen. *Abhilfe:* Das Programm erkennt das und bricht mit einem Hinweis ab. Für die Studie eignen sich Instruct-Fassungen.

**4. Ein zu langes Codebuch fiel nicht klar auf.** Die Fehlermeldung war irreführend. *Abhilfe:* Das Programm nennt jetzt den Grund und den passenden Zusatz `--kontext`.

**5. Wiederholungen bei Temperatur 0 bringen nichts.** Bei sechs Abschnitten mit anderem Startwert kam sechsmal genau dieselbe Antwort (Llama 3.2 3B). Bei Temperatur 0,7 wechselten dagegen bei mindestens zwei der sechs Abschnitte die Codes. *Folge für den Plan:* Für das Ergebnis genügt ein Durchlauf. Die Stabilität wird mit Temperatur 0,7 gemessen.

## Hochrechnung für die Studie

Der Studienplan rechnet mit 40 bis 60 Abschnitten je Interview, bei 14 Interviews also mit rund 700. Mit den hier gemessenen Zeiten braucht ein Durchlauf über 700 Abschnitte etwa 1,8 Stunden mit Llama 3.2 3B, 1,9 Stunden mit Gemma 3 4B und 4,6 Stunden mit Llama 3.1 8B. Zwei Varianten und drei Durchläufe für die Stabilität ergeben zusammen etwa das Fünffache. Auf deinem PC kann es deutlich anders sein. Miss deshalb zuerst mit den künstlichen Texten: Das Programm nennt am Ende die Rechenzeit je Abschnitt.

## Grenzen

- Drei erfundene Texte sind kein Maßstab. Die Texte und die Beispiele im Codebuch ähneln sich stärker als in echten Interviews. Das kann das Abschreiben aus dem Codebuch begünstigen. Bei einzelnen Zitaten lässt sich deshalb nicht sicher sagen, ob das Modell abgeschrieben oder den Interviewtext verändert hat.
- Die Anweisung an das Modell wurde an genau diesen Texten verbessert. Auf neuen Texten kann sie schlechter wirken.
- Nicht getestet: Windows, Grafikkarte, größere Modelle, echte Transkripte. Llama 3.1 8B lief aus Zeitgründen nur in einer Variante.

## Selbst wiederholen

Mit installiertem Ollama, im Ordner `05_prototyp`:

```
ollama pull llama3.2:3b
python -m interviewcodierung codieren --transkripte beispiele --codebuch beispiele/KUENSTLICH_codebuch.csv ^
    --modell ollama:llama3.2:3b --mensch1 beispiele/KUENSTLICH_mensch1.csv --mensch2 beispiele/KUENSTLICH_mensch2.csv ^
    --ausgabe ergebnisse_kuenstlich/llama
```

Der Befehl `ollama ps` zeigt danach, wie viel Speicher das Modell belegt und ob es auf der Grafikkarte läuft. Das Modell aus der Ollama-Bibliothek kann eine andere Prüfsumme haben als hier. Dann können auch die Ergebnisse etwas abweichen.
