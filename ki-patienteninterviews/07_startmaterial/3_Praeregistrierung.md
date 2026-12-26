---
title: "Präregistrierung"
subtitle: "Entwurf zum Hinterlegen, bevor die Testinterviews codiert werden"
---

Entwurf vom 26.12.2026 · **noch nicht eingereicht** · Felder in eckigen Klammern werden nach der Abstimmungsrunde ausgefüllt, danach wird nichts mehr geändert

Wozu das gut ist: Wer vorher aufschreibt, was er prüft und wie er entscheidet, kann hinterher nicht unbemerkt das passende Ergebnis auswählen. Möglich ist das kostenlos zum Beispiel bei OSF. Dafür brauchst du ein eigenes Konto.

## 1. Angaben zur Studie

- **Titel:** Lokale offene Sprachmodelle und zwei Menschen beim Codieren deutscher Patienteninterviews: Übereinstimmung und Zitattreue
- **Beteiligte:** [Name], [Person 2], Betreuung: [Name]
- **Art:** Methodenvergleich mit vorhandenen, veröffentlichten Interviews

## 2. Fragen und Erwartungen

| Nr. | Frage | Vorab festgelegt |
|---|---|---|
| 1 | Stimmen KI und Menschen so gut überein wie zwei Menschen untereinander? | Hauptfrage mit Entscheidungsregel (Abschnitt 6) |
| 2 | Wie viele Zitate der KI sind nicht wörtlich, und woher stammen sie? | Schätzung mit 95-%-Bereich, keine Hypothese |
| 3 | Ändern Satznummern statt freier Zitate die Übereinstimmung? | Unterschied mit 95-%-Bereich, keine Hypothese |
| 4 | Bei welchen Codes irrt die KI, und wem gibt eine Fachperson recht? | nur beschreibend |

Alles Weitere gilt als Erkundung und wird so gekennzeichnet.

## 3. Daten und was schon bekannt ist

- 14 Transkripte des Projekts ChroMo ([Datensatz](https://doi.org/10.5281/zenodo.17415475)). Zwei dienen der Abstimmung, zwölf dem Test. Die Aufteilung wird mit dem Startwert [Zahl] ausgelost.
- **Vorwissen:** Artikel und Codeliste wurden gelesen. Die Transkripte wurden bis zu diesem Zeitpunkt [nicht geöffnet / nur zur Abstimmung geöffnet].
- **Einheit:** ein Redebeitrag der befragten Person, über 120 Wörtern am Satzende geteilt.
- **Ausschluss:** Abschnitte ohne eigenen Inhalt bleiben drin und werden als „kein Code“ codiert. Ein ganzes Interview fällt nur weg, wenn das ChroMo-Team darum bittet.

## 4. Modelle und Einstellungen

| | Modell 1 | Modell 2 | Modell 3 |
|---|---|---|---|
| Name und Größe | Llama 3.2 3B | Llama 3.1 8B | [größeres Modell, falls ein Rechner der Hochschule bereitsteht] |
| Prüfsumme (aus dem Bericht) | [ ] | [ ] | [ ] |
| Komprimierung, Ollama-Version | [ ] | [ ] | [ ] |

- Alle Modelle erschienen vor dem 22.10.2025. Das Ergebnis stammt aus einem Durchlauf mit Temperatur 0 und Startwert 1. Für die Stabilität kommen drei Durchläufe mit Temperatur 0,7 und den Startwerten 1 bis 3 dazu.
- Ein Abschnitt pro Anfrage, Kontext 4096 Token, Antwort höchstens 1000 Token.
- Fassung von Anweisung und Codebuch: [Kennung aus dem Bericht], Fassung des Programms: [Git-Kennung]
- **Ankerbeispiele mitschicken?** Wird je Modell an den zwei Abstimmungsinterviews entschieden: Es gilt die Variante mit dem höheren F1-Wert gegen den Konsens der Menschen (über alle Codes zusammen). Bei Gleichstand gewinnt die mit weniger falschen Zitaten.
- Jedes Modell läuft auf den Testinterviews zweimal: mit freien Zitaten (Fragen 1 und 2) und mit Satznummern (Frage 3).
- Vergleichslinie ist das Stichwortverfahren.

## 5. Kennzahlen

- **Hauptmaß:** Cohens Kappa je Code, gemittelt über alle Codes, die in der Codierung der beiden Menschen mindestens fünfmal vorkommen.
- **Nebenmaße:** Gwets AC1, Krippendorffs Alpha, F1 gegen den Konsens, KI gegen Person 2 allein, Stabilität über drei Durchläufe mit Temperatur 0,7.
- **Zitattreue:** Anteil der Zitate (jedes zählt, auch mehrere zum selben Code), die weder wörtlich sind noch nur in der Schreibweise abweichen. Dazu die Herkunft: verändert, gekürzt, falsche Stelle, aus dem Codebuch, nicht gefunden. Reine Umlautfehler zählen mit, werden aber getrennt ausgewiesen.
- **Passung der Belege:** Beide Menschen beurteilen 100 zufällige Belege (je 50 frei zitiert und per Satznummer, Herkunft verdeckt): Stützt die Stelle den Code?
- **Unsicherheit:** 95-%-Bereiche durch 2.000-faches Neuziehen ganzer Interviews.

## 6. Entscheidungsregel für Frage 1

Unterschied = Kappa KI–Mensch (Mittel aus beiden Menschen) minus Kappa Mensch–Mensch.

- Ganzer 95-%-Bereich über −0,10: „Die KI codiert ähnlich wie ein zweiter Mensch.“
- Ganzer 95-%-Bereich unter −0,10: „Die KI codiert schwächer als ein zweiter Mensch.“
- Sonst: „nicht entscheidbar“.

Hauptmodell ist [Modell mit dem höchsten F1-Wert bei der Abstimmung]. Die anderen Modelle werden berichtet, aber ohne Entscheidung.

## 7. Umgang mit Problemen

- Ungültige Antworten der KI zählen als „kein Code“ und werden gezählt berichtet.
- Erreichen die Menschen bei der Abstimmung kein Krippendorffs Alpha von 0,67 (über alle Abschnitte und Codes zusammen), wird das Codebuch vereinfacht und die Abstimmung einmal wiederholt.
- Fällt Person 2 aus, wird die Studie abgebrochen oder verschoben, nicht mit einer Person fortgesetzt.
- Jede Abweichung von diesem Plan steht mit Grund im Bericht.
