---
title: "Studienplan"
subtitle: "Wie gut wenden lokale Sprachmodelle ein Codebuch auf deutsche Patienteninterviews an, verglichen mit zwei Menschen?"
---

Stand: 26.12.2026 · Entschieden sind Frage, Datenquelle (ChroMo) und die Suche nach einer zweiten Person. Alles andere bleibt Entwurf, bis es in Woche 6 eingefroren wird. · Nummern in Klammern verweisen auf die Studientabelle

## 1. Worum es geht

**Hauptfrage.** Wie stark stimmen lokal betriebene offene Sprachmodelle mit zwei unabhängig codierenden Menschen überein, gemessen daran, wie stark die beiden Menschen untereinander übereinstimmen?

**Nebenfragen**

1. Wie viele der von der KI angegebenen Zitate stehen nicht wörtlich im Transkript?
2. Bei welchen Codes macht die KI Fehler, und welche Art von Fehlern?
3. Wem gibt eine Fachperson recht, wenn Mensch und KI sich widersprechen und sie nicht weiß, von wem welche Codierung stammt?
4. Verhindert eine einfache Schranke falsche Zitate, ohne die Codierung zu verschlechtern? Das Modell nennt dann nur die Nummer eines Satzes, den Wortlaut setzt das Programm ein.

**Was daran neu ist.** Drei Dinge zusammen: deutschsprachige Patienteninterviews, ein menschlicher Vergleichswert aus zwei unabhängigen Codierungen und eine gemessene Zitattreue. Eine solche Studie habe ich nicht gefunden (siehe Urteil zur Forschungslücke). Dazu kommt Frage 4. Nummern als Beleg gibt es schon (62, 63), und in Frage-Antwort-Systemen litt dadurch teils die Qualität (61, 62). Für das Codieren von Interviews habe ich keinen gemessenen Vergleich gefunden. **Nicht neu** ist der Rechenweg: Eine deutsche Arbeit von 2026 nutzt ihn schon, an kurzen Texten von Studierenden (31).

## 2. Methode

- **Art der Studie:** Methodenvergleich mit vorhandenen Interviews (Sekundäranalyse).
- **Auswertungsform:** Inhaltsanalyse mit festem Codebuch. Bewusst **keine** reflexive thematische Analyse: Dort gilt Deutung als persönlich, und Übereinstimmungsmaße passen nicht ([Karhu et al. 2026](https://arxiv.org/abs/2605.00922)).
- **Grundregel:** Codebuch, Prompt, Modelle und Auswertung werden festgelegt, **bevor** jemand ein KI-Ergebnis zu den Testinterviews sieht. Empfehlung: den Plan vorab mit Datum hinterlegen, zum Beispiel bei OSF (dafür brauchst du ein Konto).

**Ablauf in fünf Schritten:**

| Schritt | Menschen | KI |
|---|---|---|
| 1 Üben | Codebuch an 2–3 Ärzteinterviews ausprobieren | Prompt an denselben Texten entwickeln |
| 2 Abstimmen | 2 Patienteninterviews codieren, vergleichen, Codebuch nachschärfen | Prompt anpassen |
| 3 Einfrieren | Codebuch Version 1.0 | Prompt, Modell und Einstellungen Version 1.0 |
| 4 Testen | 12 Interviews getrennt codieren | dieselben 12 Interviews |
| 5 Auswerten | Konsens bilden, Zitate stichprobenartig prüfen | Übereinstimmung, Zitattreue, Fehlerarten |

## 3. Material und Stichprobe

**Hauptquelle:** 14 offen veröffentlichte Interviews des Projekts ChroMo mit Menschen mit koronarer Herzkrankheit, Schlaganfall oder TIA ([Artikel](https://pmc.ncbi.nlm.nih.gov/articles/PMC12688143/), [Daten](https://doi.org/10.5281/zenodo.17415475)). Im Schnitt 32 Minuten lang.

- 2 Interviews zum Abstimmen, 12 zum Testen. Die Aufteilung wird ausgelost.
- Zum Üben dienen Ärzteinterviews desselben Projekts. So geht kein Patienteninterview verloren.

**Textabschnitte.** Eine Einheit ist ein Redebeitrag der befragten Person. Beiträge über 120 Wörter werden am Satzende geteilt. Alle codieren dieselben, vorher festgelegten Abschnitte. Der Grund: In einer niederländischen Studie konnte ein Teil der schlechten KI-Werte daran liegen, dass Mensch und KI den Text verschieden zugeschnitten hatten (17). Interviewfragen werden als Zusammenhang gezeigt, aber nicht codiert. Die Transkripte liegen als PDF vor. Das Programm wandelt sie in Text um und protokolliert jede Anpassung.

**Reicht das?** Eine Simulation mit angenommenen Werten (`simulation_stichprobe.py`) ergibt für 12 Interviews mit 40–60 Abschnitten eine Unsicherheit von etwa ±0,04 bis ±0,05 beim Unterschied der Kappa-Werte. In echt wird sie eher größer sein. Einen Abstand ab etwa 0,10 kann die Studie also erkennen, kleine Unterschiede nicht. Aussagen über „alle Patienteninterviews“ sind mit dieser Stichprobe nicht möglich.

**Reserve,** falls das ChroMo-Team Bedenken gegen die Nachnutzung hat: neun offene Interviews mit COPD-Patienten aus Zürich ([Daten](https://doi.org/10.5281/zenodo.7773846)) oder anonymisierte Interviews von DIPEx Schweiz auf Anfrage. Die Zürcher Interviews stehen schon seit April 2023 im Netz, neuere Modelle könnten sie also aus dem Training kennen. Bleibt Zeit, eignen sie sich auch als **Erweiterung** mit einem zweiten Thema.

## 4. Codebuch

Ausgangspunkt ist die veröffentlichte Codeliste des ChroMo-Projekts (18 Codes, 33 Untercodes, mit Definitionen). Für zwei Menschen und kleine Modelle ist das zu fein. Der Entwurf fasst sie zu **10 Codes** zusammen (`codebuch_entwurf.csv`).

Die Regeln für schwierige Fälle stehen in der Codieranleitung (`07_startmaterial`). Mensch und KI bekommen dieselben Regeln.

Jeder Code bekommt: Name, Definition, „gehört dazu“, „gehört nicht dazu“, ein Ankerbeispiel. Die Beispiele bleiben erfunden, auch in der Studie. So lässt sich das Codebuch ganz veröffentlichen, und kein echtes Zitat gerät über den Prompt in andere Interviews. Je Abschnitt sind mehrere Codes oder keiner möglich. Codes, die in den Testinterviews weniger als fünfmal vorkommen, werden berichtet, aber nicht in den Mittelwert gerechnet.

Der Vorteil einer fremden Codeliste: Du als Nicht-Mediziner musst die Themen nicht selbst erfinden. Eine Person mit Erfahrung in qualitativer Gesundheitsforschung sollte die deutsche Fassung gegenlesen.

## 5. Zwei menschliche Codierende

- **Person 1:** du. **Person 2:** jemand mit Erfahrung in qualitativer Forschung, möglichst aus Pflege, Medizinsoziologie oder Psychologie.
- **Training:** etwa 8 Stunden, einschließlich der Übungsinterviews.
- **Startbedingung:** Krippendorffs α von mindestens 0,67 beim Abstimmen, berechnet über alle Abschnitte und Codes zusammen (Befehl `abstimmen`). Sonst Codebuch vereinfachen und noch einmal üben. Das lohnt sich: In einer spanischen Studie stieg κ zwischen Mensch und KI in drei Runden von 0,46 auf 0,85 (53). Angepasst wird aber nur, was auch für Menschen unklar ist, nicht was der KI gefällt. Zum Vergleich: Eine Studie wertet α = 0,703 als annehmbar (17).
- **Unabhängig:** Beide codieren alle 12 Interviews ohne Absprache und ohne KI-Ergebnisse.
- **Konsens:** Erst danach werden Unterschiede besprochen. Die ursprünglichen Codierungen bleiben erhalten, denn sie liefern den menschlichen Vergleichswert.
- **Werkzeug:** Codierblätter in Excel aus dem Prototyp. Eine Alternative ist [QualiPilot](https://zenodo.org/records/24582265) aus Witten/Herdecke, kostenlos und lokal. Übereinstimmungsmaße erwähnt dessen Beschreibung nicht; ausprobiert habe ich es nicht.
- **Aufwand:** etwa 60 Stunden pro Person (14 Interviews × 3 Stunden, plus Training und Konsens). Grundlage: 56,25 Stunden je Person für 18 Interviews in einer vergleichbaren Studie (12).

## 6. Modelle

Nur offene Modelle mit fester Version, lokal betrieben, veröffentlicht **vor dem 22.10.2025**. So ist ausgeschlossen, dass sie die Transkripte im Training gesehen haben.

| Stufe | Größe | Beispiel aus der Literatur | Läuft auf deinem PC? |
|---|---|---|---|
| 1 | 3–4 Mrd. Parameter | Llama 3.2 3B: auf Deutsch ohne Beispiele κ = 0,47, mit Beispielen 0,68 (2) | vermutlich ja: belegte im Funktionstest 2,9 GB Speicher, deine Karte hat üblicherweise 4 GB |
| 2 | 7–9 Mrd. | Llama 3.1 8B: lokal mit deutschen Therapiegesprächen (3) | nur teilweise auf der Karte, also langsam: belegte im Funktionstest 5,7 GB |
| 3 | 24–70 Mrd. | Mistral 3.1 und Qwen3 auf einer 48-GB-Karte (5), Llama 3 70B: κ = 0,68 auf Niederländisch (16); zwei 32B-Modelle auf Russisch so nah an Fachleuten wie diese untereinander (46, Abstract) | nein, Rechner der Hochschule nötig |

Nimm Fassungen ohne „Thinking“ im Namen: Sie denken sonst minutenlang laut nach, ehe sie antworten. **Mindestens** Stufe 1 und 2, Stufe 3 wenn möglich. Dazu ein **Stichwort-Verfahren** als einfache Vergleichslinie: Ist die KI nicht besser als eine Stichwortliste, lohnt sie sich nicht.

**Einstellungen:** Temperatur 0, fester Startwert, Prompt auf Deutsch, ein Abschnitt pro Anfrage, festes Ausgabeformat mit Code und wörtlichem Zitat. Jedes Modell läuft zweimal: mit freien Zitaten (Hauptauswertung) und mit Satznummern (Frage 4). Bricht eine Antwort ab oder ist sie unlesbar, zählt der Abschnitt als „kein Code“, und die Anzahl wird berichtet. Für das Ergebnis genügt ein Durchlauf, denn bei Temperatur 0 kommt dieselbe Antwort immer wieder. Wie stabil ein Modell ist, zeigen drei weitere Durchläufe mit Temperatur 0,7. Ein Abschnitt pro Anfrage ist wichtig: In Studie 31 schafften drei von vier Modellen keinen vollständigen Durchgang durch das ganze Material, darunter Llama 3.1 8B (je ein Versuch). Eine andere Studie fand im Stapel ebenfalls schlechtere Ergebnisse als einzeln (58, Abstract).

**Ankerbeispiele mitschicken oder nicht?** Sie helfen beim Verstehen, verleiten Modelle aber dazu, sie nachzusprechen (39, 54). Im Funktionstest gaben kleine Modelle sie sogar als Interviewzitate aus (`05_prototyp/funktionstest_sprachmodelle.md`, künstliche Texte, kein Forschungsergebnis). Entschieden wird je Modell an den zwei Abstimmungsinterviews, nach dem F1-Wert gegen den Konsens, über alle Codes zusammen.

## 7. Kennzahlen für die Übereinstimmung

| Zweck | Kennzahl |
|---|---|
| **Hauptmaß** | Cohens κ je Code, dann Mittelwert über die Codes; für Mensch 1–Mensch 2, KI–Mensch 1, KI–Mensch 2 |
| Ergänzung bei seltenen Codes | Gwets AC1 und Prozent-Übereinstimmung. κ kann bei seltenen Codes niedrig sein, obwohl fast alles übereinstimmt: In einer Studie standen κ = 0,34 und AC1 = 0,92 nebeneinander (19) |
| **Strenger Nebenwert** | KI–Person 2 allein. Du schreibst Codebuch und Prompt und codierst selbst, das kann KI–Person 1 schönen. Diese mögliche Verzerrung räumt Studie 31 bei sich selbst ein |
| Alle drei Codierenden zusammen | Krippendorffs α |
| KI gegen Konsens | Trefferquote, Genauigkeit, F1 je Code |
| Stabilität | Übereinstimmung der KI mit sich selbst über drei Durchläufe mit Temperatur 0,7 |
| Freie Zitate gegen Satznummern | Unterschied im Kappa zwischen beiden Läufen mit 95-%-Bereich (Befehl `gegenueberstellen`) |
| Unsicherheit | 95-%-Bereiche durch Neuziehen ganzer Interviews (Cluster-Bootstrap, 2.000 Ziehungen), ähnlich wie in Studie 31 |

**Vorab festgelegte Entscheidung.** „Die KI codiert ähnlich wie ein zweiter Mensch“ gilt nur, wenn der Unterschied (KI–Mensch minus Mensch–Mensch) mit seinem ganzen 95-%-Bereich über −0,10 liegt. Liegt er ganz darunter, lautet das Ergebnis „schwächer“, sonst „nicht entscheidbar“. Die Grenze von 0,10 ist meine Setzung und sollte mit der betreuenden Person besprochen werden.

**Blindprüfung.** Bis zu 100 Abschnitte, bei denen KI und Konsens sich widersprechen, gehen an eine Fachperson. Sie sieht beide Vorschläge in zufälliger Reihenfolge ohne Herkunft und wählt: A, B, beide oder keiner. Vorbilder sind Studie 25, in der Übereinstimmung und Qualität auseinanderfielen, und Studie 41 (Abstract).

## 8. Prüfung erfundener Zitate

Jedes KI-Zitat wird automatisch mit dem Originalabschnitt verglichen. Die Klassen lehnen sich an Studie 21 an, „aus dem Codebuch“ kommt neu dazu:

| Klasse | Bedeutung | Zählt als wörtlich? |
|---|---|---|
| wörtlich | Zeichen für Zeichen gleich | ja |
| nur Schreibweise | Unterschied nur bei Leerzeichen, Anführungszeichen, Groß-/Kleinschreibung, Satzzeichen | ja, wird getrennt ausgewiesen |
| gekürzt | Teile stimmen, Auslassung ist markiert | nein |
| verändert | ähnlich, aber Wörter geändert. Reine Umlautfehler („öberwiesen“) werden gekennzeichnet | nein |
| nicht gefunden | steht so nicht im Transkript | nein |
| aus dem Codebuch | stammt aus dem Codebuch, meist ein Ankerbeispiel, nicht aus dem Interview | nein |
| falsche Stelle | wörtlich, aber aus einem anderen Abschnitt oder aus der Frage | nein |

**Hauptzahl:** Anteil der Zitate, die nicht wörtlich sind, mit 95-%-Bereich. Zitate unter drei Wörtern werden getrennt gezählt, weil sie sich leicht zufällig finden. Zusätzlich beurteilen beide Menschen bei 100 zufälligen Belegen (je 50 frei zitiert und per Satznummer, Herkunft verdeckt), ob sie den Code wirklich stützen. Denn auch wörtliche Zitate können unpassend sein (21).

**Worauf ihr achten solltet.** Eine Studie fand drei Fehlerarten: Beispiele aus dem Prompt als angebliches Zitat, verwechselte Sprecher und ins Gegenteil verkehrte Aussagen (39, Abstract). Die ersten beiden erkennt das Programm, sie landen in „aus dem Codebuch“ und „falsche Stelle“. Die dritte erkennen nur Menschen.

## 9. Ethik

- Die Originalstudie hatte zwei Ethikvoten und schriftliche Einwilligungen (laut Artikel). Ob diese die Nachnutzung mit KI umfassen, steht dort nicht. **Deshalb zuerst das ChroMo-Team fragen.**
- Die Ethikkommission deiner Hochschule um eine kurze Einschätzung bitten. Die Regeln für studentische Arbeiten unterscheiden sich je Hochschule.
- Zehn der 14 Befragten sind über 70 Jahre alt. Respektvoll zitieren, keine Urteile über einzelne Personen, keine medizinischen Schlüsse.
- Interviews über Krankheit können belasten. Pausen und Austausch einplanen.
- Das Ergebnis ist keine Freigabe, KI in der Versorgung einzusetzen.

## 10. Datenschutz

- Die offenen Transkripte werden wie Gesundheitsdaten behandelt, obwohl sie frei lizenziert sind.
- Verarbeitung nur auf einem verschlüsselten Gerät, ohne Cloud-Abgleich. Während der KI-Läufe keine Internetverbindung.
- Keine Eingabe in Online-Dienste, auch nicht zum Übersetzen.
- Person 2 unterschreibt eine Vertraulichkeitserklärung.
- Veröffentlicht werden nur Code, Codebuch, Prompts und Zahlen. Transkripte werden über ihre DOI verlinkt, nicht weitergegeben.
- Löschdatum festlegen und mit dem Datenschutz der Hochschule abstimmen.

## 11. Grenzen

- Ein Datensatz, 14 Interviews, ein enges Thema, 12 Männer und 2 Frauen. Leitfadeninterviews, keine langen freien Erzählungen.
- Zwei Menschen sind ein Vergleichswert, keine Wahrheit.
- Du bist fachlich Einsteiger. Training und Gegenlesen mildern das, beseitigen es aber nicht.
- Die Codeliste stammt aus einer reflexiven Analyse und wird hier anders verwendet als ursprünglich gedacht.
- Ergebnisse gelten für die getesteten Modelle und Prompts.
- Kein Vergleich mit den großen Cloud-Modellen, solange der Datenschutz das nicht zulässt.

## 12. Zeitplan (20 Wochen, neben dem Studium)

| Woche | Aufgabe | Ergebnis |
|---|---|---|
| 1–2 | Betreuung finden; ChroMo-Team, Datenschutz und Ethik anfragen; in Witten/Herdecke nachfragen; Zöllner et al. lesen; Suche in LIVIVO und Scopus nachholen | **Entscheidung: weiter oder umplanen** |
| 3–4 | Codebuch gegenlesen lassen, Präregistrierung vorbereiten | Codebuch 0.9 |
| 5–6 | Üben und Abstimmen, danach Präregistrierung hinterlegen | Codebuch und Prompt 1.0, eingefroren |
| 7–10 | Beide codieren 12 Interviews | zwei unabhängige Codierungen |
| 9–10 | KI-Läufe, über Nacht | Rohdaten der KI |
| 11 | Konsens bilden | Referenz |
| 12–13 | Übereinstimmung, Zitattreue, Fehlerarten | Ergebnistabellen |
| 14 | Blindprüfung durch eine Fachperson | Urteil zu Streitfällen |
| 15–18 | Schreiben | Rohfassung |
| 19–20 | Puffer | Abgabe |

## 13. Wann du umplanen solltest

| Situation | Reaktion |
|---|---|
| ChroMo-Team oder Datenschutz lehnt ab | Reserve: COPD-Interviews aus Zürich, DIPEx Schweiz, notfalls eigene Interviews |
| Die Gruppe in Witten/Herdecke plant dasselbe | Zusammenarbeit anbieten oder den Schwerpunkt auf Zitattreue legen |
| Zöllner et al. haben Patientendaten und Zitattreue bereits untersucht | Schwerpunkt auf den Vergleich mit Satznummern (Frage 4) und die Blindprüfung der Streitfälle (Frage 3) legen |
| Menschen erreichen beim Abstimmen kein α von 0,67 | Codebuch auf 6–8 Codes verkleinern |
| Keine zweite codierende Person | **Nicht starten.** Ohne menschlichen Vergleichswert fehlt der Kern der Studie |

## 14. Berichterstattung

Leitfaden ist COREQ+LLM, die Berichtsleitlinie für qualitative Studien mit Sprachmodellen. Sie ist im Oktober 2026 als [Preprint](https://doi.org/10.64898/2026.10.01.26364479) erschienen und umfasst 31 Punkte in sieben Gruppen (49, Abstract). Die Checkliste selbst konnte ich nicht öffnen, lade sie vor dem Schreiben herunter. Ergänzend hilft [TRIPOD-LLM](https://pmc.ncbi.nlm.nih.gov/articles/PMC12104976/).
