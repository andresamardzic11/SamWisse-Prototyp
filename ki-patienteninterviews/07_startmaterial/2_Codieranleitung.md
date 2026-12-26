---
title: "Codieranleitung"
subtitle: "Für die beiden Menschen, die unabhängig voneinander codieren"
---

Entwurf vom 26.12.2026 · gehört zum Codebuch (`04_studienplan/codebuch_entwurf.csv`) · wird nach der Abstimmungsrunde eingefroren

## Deine Aufgabe in einem Satz

Du liest jeden Textabschnitt und entscheidest, welche Codes aus dem Codebuch darauf zutreffen.

## So gehst du vor

1. Lies das ganze Interview einmal durch, ohne zu codieren.
2. Lies den ersten Abschnitt und die Frage davor. Die Frage hilft nur beim Verstehen.
3. Geh die zehn Codes der Reihe nach durch. Passt die Definition? Dann trage die Kennung in die Spalte `codes` ein, zum Beispiel `K01, K05`.
4. Passt nichts, lass das Feld leer. Leer heißt: „geprüft, kein Code“.
5. Bist du unsicher, entscheide dich trotzdem und schreib den Grund in die Spalte `notiz`.
6. Ändere nichts an den Spalten `abschnitt`, `frage` und `text`.

## Regeln für schwierige Fälle

| Situation | Regel |
|---|---|
| Mehrere Themen in einem Abschnitt | Alle passenden Codes vergeben |
| Zwei Codes liegen nah beieinander | Spalte „gehört nicht dazu“ im Codebuch lesen. Sind beide Definitionen klar erfüllt, beide vergeben |
| Verneinung („Angst habe ich keine“) | Codes stehen für Themen, nicht für Meinungen. Auch „keine Angst“ gehört zum Thema |
| Nur angedeutet | Codieren, wenn auch eine andere Person es ohne Raten herauslesen würde. Sonst nicht |
| Thema steht nur in der Frage | Nicht codieren |
| Bloße Zustimmung („Ja, genau.“) | Nicht codieren |
| Aussage über andere Menschen | Nur codieren, wenn sie das Erleben oder die Versorgung der befragten Person betrifft |
| Bezug auf etwas früher Gesagtes („wie vorhin gesagt“) | Nur codieren, was in diesem Abschnitt steht |

Dieselben Regeln gelten für die KI. Sie sieht ebenfalls nur Codebuch, Frage und Abschnitt.

## Was du nicht tun darfst

- **Nicht absprechen.** Bis beide Codierungen abgegeben sind, sprecht ihr nicht über einzelne Stellen.
- **Keine KI benutzen** und keine KI-Ergebnisse ansehen. Sonst ist der Vergleich wertlos.
- **Nichts hochladen, weiterleiten oder ausdrucken.** Die Texte bleiben auf dem verschlüsselten Rechner.

## Zeit und Pausen

- Höchstens zwei Stunden am Stück, denn Müdigkeit verändert die Entscheidungen.
- Schreib für jedes Interview auf, wie lange du gebraucht hast.
- Manche Stellen handeln von Angst, Schlaganfall oder Tod. Mach Pausen. Wird es zu viel, sag Bescheid. Niemand muss ein Interview zu Ende codieren.

## Übung mit künstlichen Beispielen

Alle Sätze sind frei erfunden. Decke die rechte Spalte erst ab.

| Abschnitt | Lösung und Grund |
|---|---|
| „Alle sechs Monate zur Kardiologin. Solange sie nichts sagt, halte ich innerlich die Luft an.“ | **K01**: Gefühl während der Untersuchung. Nicht K05, denn ein Grund für die Kontrolle wird nicht genannt |
| „Wenn die mir den Termin streichen, wäre mir das egal.“ | **K02**: Reaktion auf weniger Kontrollen. Auch Desinteresse zählt |
| „Mein Hausarzt schreibt nur Rezepte. Ob ich noch zum Neurologen gehe, entscheide ich selbst.“ | **K04** und **K08**: Bild der Hausarztpraxis und Mitbestimmung |
| „Ja, genau.“ (Frage: Macht Ihnen das Angst?) | **Kein Code**: bloße Zustimmung, das Thema steht nur in der Frage |
| „Danach hat er nichts geändert, alles blieb wie vorher.“ | **K07**: Auch „keine Folge“ gehört ausdrücklich dazu |

## Abgabe und Konsens

1. Speichere die Datei als CSV mit deinem Kürzel im Namen und schick sie nicht per Mail, sondern lege sie am vereinbarten Ort ab.
2. Nach der Abgabe wird an deiner Datei nichts mehr geändert. Sie ist der menschliche Vergleichswert.
3. Erst wenn **beide** abgegeben haben, besprecht ihr nur die Unterschiede. Das Programm schreibt dafür eine neue Datei (`konsens_vorlage.csv`). Offene Stellen tragen ein Fragezeichen.
4. Notiert dort zu jedem Unterschied einen von drei Gründen: *übersehen*, *Regel falsch verstanden* oder *wirklich mehrdeutig*. Diese Liste ist später ein eigenes Ergebnis.
