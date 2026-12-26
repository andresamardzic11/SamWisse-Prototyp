# Urteil zur Forschungslücke

Stand: 26.12.2026. Nummern in Klammern verweisen auf die Studientabelle. „Abstract“ heißt: nur die Kurzfassung gelesen.

## Kurz gesagt: teilweise offen

- **Geschlossen** ist die allgemeine Frage „Kann KI Interviews ähnlich codieren wie Menschen?“. Dazu gibt es Dutzende Studien und allein 2026 mindestens drei Übersichtsarbeiten.
- **Offen** ist sie für den genauen Fall: deutschsprachige **Patienten**interviews, ein festes Codebuch, zwei unabhängig codierende Menschen als Vergleich und eine gemessene Zitattreue. Dafür habe ich keine Studie gefunden, auch nicht mit drei breiten Suchen in PubMed und in Europe PMC.
- **Eng** ist die Lücke trotzdem. Weder die Sprache noch die Methode ist für sich neu. Seit September 2026 gibt es einen deutschen Preprint, der zwei Menschen und eine KI mit festem Kategoriensystem vergleicht, allerdings an kurzen Texten von Studierenden (31). Und deutsche Umfragekommentare zur häuslichen Pflege wurden schon mit KI ausgewertet, aber ohne unabhängigen menschlichen Vergleich (51).

**Mein Urteil dazu (eigene Einschätzung):** Der neue Beitrag ist klein, aber klar abgrenzbar. Für eine Abschlussarbeit oder einen kurzen Fachartikel reicht er. Ein großer Durchbruch ist es nicht.

## Was belegt ist

1. Eine Übersichtsarbeit mit Suche bis Oktober 2025 fand 16 Studien, die KI und Menschen im Gesundheitsbereich vergleichen. Zwölf nutzten englische Daten, die übrigen Hebräisch, Japanisch oder Spanisch. **Keine nutzte deutsche Daten** (28).
2. Eine zweite Übersichtsarbeit aus Witten/Herdecke nennt fehlende Belege für nicht-englische Sprachen und fehlende Vergleiche offener Modelle ausdrücklich als Forschungsbedarf (30).
3. Mit deutschen Interviews wurde der Vergleich schon gemacht, aber zu IT-Sicherheit (1) und zu Geografieunterricht (32). Deutsche Therapiegespräche und Anamnesegespräche wurden mit lokalen Modellen ausgewertet, aber mit Skalenwerten statt mit einem Codebuch (3, 4, 5). In einer sächsischen Umfrage zur häuslichen Pflege mussten Forschende 36 % der KI-Zuordnungen korrigieren (51).
4. Der engste Vergleichsfall ist eine hebräische Studie mit 70 Krebs- und Diabeteskranken: KI–Mensch κ = 0,71, Mensch–Mensch κ = 0,74 (7). Sie prüfte nur einen kleinen Teil der Interviews und maß die Zitattreue nicht.
5. Erfundene oder veränderte Zitate sind ein echtes Problem. In einer Studie waren nur 68 % der KI-Zitate wörtlich (21). Ein kleines lokales Modell erfand bei norwegischem Text sogar Seitenangaben (15). Eine chinesische Studie fand Beispiele aus dem Prompt, die die KI als Interviewbeleg ausgab (39, Abstract), und eine US-Studie beschreibt, dass Modelle an Beispielen kleben (54). In der größten Übersicht berichtet jede fünfte von 107 Studien erfundene Inhalte (52).
6. Drei Suchen in PubMed ergaben zusammen 885 verschiedene Treffer. Die engste habe ich Titel für Titel gelesen, die beiden breiteren nach einem Stichwortfilter. Danach vergleicht kein Treffer KI und Menschen mit Zahlen an deutschen Patienteninterviews.

## Was gegen das Projekt spricht

| Einwand | Beleg | Folge für das Projekt |
|---|---|---|
| Das Feld ist voll. Ein weiterer Vergleich „KI gegen Mensch“ überrascht niemanden. | 28, 29, 30, 50, 52 | Frage enger fassen, siehe unten |
| Der Kern der Methode ist auf Deutsch schon gezeigt: zwei Menschen, eine KI, festes Kategoriensystem, Kappa-Unterschied mit Bootstrap. KI und Mensch waren sich dort sogar einiger (κ = 0,71) als die beiden Menschen (0,61). Ähnlich war es bei englischen Praxisbewertungen (57, Abstract). | 31, Volltext | Neu bleiben Patienteninterviews, Zitattreue und lokale Modelle. Das offen so sagen und 31 zitieren. |
| Die Neuheit „Deutsch + Gesundheit + offene Modelle“ ist vermutlich schon vergeben: Zöllner, Mages & Maier, 13 offene Modelle an deutschen Pflegeinterviews. | nur Suchauszug, **nicht geöffnet** | Vor dem Start lesen. Patienten, zwei menschliche Codierer und Zitattreue müssen den Unterschied machen. |
| Eine Gruppe in Witten/Herdecke arbeitet sehr nah am Thema: deutsche Interviews mit KI (34), eine Berichtsleitlinie (49, Abstract) und das kostenlose lokale Programm [QualiPilot](https://zenodo.org/records/24582265). Sie könnte die Lücke schnell selbst schließen. | geöffnet | Früh Kontakt aufnehmen (Mail 2) und Zusammenarbeit anbieten |
| Mayring, der Begründer des in Deutschland verbreiteten Verfahrens, hält ChatGPT dafür für wenig geeignet. | 33, Volltext | Ernst nehmen. Er nennt aber kein Übereinstimmungsmaß und nutzte Modelle von Anfang 2024. Das spricht für eine saubere Messung. |
| 419 Forschende lehnen KI für deutende (reflexive) Verfahren ab. Kappa passt zu diesen Verfahren ohnehin nicht. | [Karhu et al. 2026](https://arxiv.org/abs/2605.00922), geöffnet; Original nicht geöffnet | Nur codebuchgestützte Inhaltsanalyse, keine reflexive Analyse |
| Übereinstimmung ist nicht dasselbe wie Qualität. Eine Fachperson bevorzugte KI- und Menschen-Codes blind etwa gleich oft, obwohl die Übereinstimmung niedrig war. | 25 | Streitfälle zusätzlich blind beurteilen lassen |
| KI-Fehler können bestimmte Gruppen stärker treffen. | 26 | Fehler nach Gruppen aufschlüsseln, soweit die Daten das erlauben |
| Kleine Modelle, die auf deinen PC passen, sind auf Deutsch vermutlich schwächer. Ein 3B-Modell erreichte ohne Beispiele κ = 0,47, GPT-4o 0,76 (2). Beim Markieren von Textstellen war das beste von drei offenen Modellen auf Deutsch höchstens halb so gut wie auf Englisch (36). Bei einer einfachen Aufgabe an übersetzten Patiententexten hielt ein 3B-Modell dagegen gut mit (κ = 0,78; 56). | 2, 36, 56 | Kleines Modell als Untergrenze testen, zusätzlich ein größeres offenes Modell |
| Ergebnisse veralten mit jeder Modellgeneration. | eigene Einschätzung | Offene Modelle mit fester Version nutzen; Messverfahren und Code als bleibenden Beitrag anlegen |

## Was Vermutung ist

- Dass deutsche Patientenerzählungen schwerer zu codieren sind als englische. Studien zu Japanisch (11) und Norwegisch (15) deuten in diese Richtung, eine zu Italienisch (18) eher nicht. Für Deutsch weiß man es nicht.
- Dass Zöllner et al. die Lücke nicht schließt. Das stützt sich nur auf Suchauszüge.
- Dass zwei Studien aus Österreich (37) und der Schweiz (38) deutsche Interviews nutzten. Ihre Abstracts nennen weder die Sprache noch ein Übereinstimmungsmaß.

## Was offen ist

- Embase, Scopus, Web of Science, LIVIVO und Google Scholar konnte ich nicht durchsuchen. Die Übersichtsarbeiten 29 und 30 schlossen nicht-englische Artikel aus. Eine deutsche Arbeit kann uns allen entgangen sein.
- Sechzehn Arbeiten der Tabelle kenne ich nur als Abstract. Elf weitere Hinweise konnte ich nicht öffnen (`01_forschungsstand/nicht_geoeffnet.csv`).
- Laut Suchauszug wurde im Oktober 2026 eine Metaanalyse zu KI und Fachleuten beim Codieren klinischer Texte registriert. Sie könnte die Lücke bald verkleinern.

## Folgerung: die Frage schärfen

Die ursprüngliche Frage ist zu breit. Drei engere Fassungen kamen infrage:

| | Frage | Neu daran | Machbar für dich? |
|---|---|---|---|
| **A** (gewählt) | Wie gut wenden lokal betriebene offene Sprachmodelle ein festes Codebuch auf deutschsprachige Patienteninterviews an, verglichen mit zwei unabhängigen Menschen, und wie oft stehen die angegebenen Zitate nicht wörtlich im Transkript? | Deutsche Patientendaten, menschlicher Vergleichswert und Zitattreue in einer Studie | ja, mit zweiter Person; offene Daten gibt es (siehe `03_daten`) |
| B | Verändert eine Übersetzung ins Englische die Codierung deutscher Patienteninterviews? | Direkter Sprachvergleich am selben Text | ja, aber Übersetzungsdienste sind ein Datenschutzproblem |
| C | Bevorzugen Fachleute blind die Codierung von Menschen oder KI, wenn beide sich widersprechen? | Qualität statt Übereinstimmung | nur mit mehreren Fachleuten; auf Chinesisch 2026 schon ähnlich gemacht (41, Abstract) |

**A** ist am besten machbar und liefert auch bei schlechtem KI-Ergebnis eine brauchbare Aussage. Aus C übernehme ich eine kleine Blindprüfung der Streitfälle. B bleibt eine mögliche Erweiterung.

**Zusatzfrage mit praktischem Nutzen:** Verhindert eine einfache Schranke falsche Zitate, ohne die Codierung zu verschlechtern? Statt ein Zitat zu schreiben, nennt das Modell nur die Nummer eines Satzes, und das Programm setzt den Wortlaut ein. **Die Technik selbst ist nicht neu.** Man kennt sie aus Frage-Antwort-Systemen (62). Eine US-Arbeit zu Gesprächen mit Eltern herzkranker Kinder lässt das Modell schon Nummern von Redebeiträgen als Beleg nennen (63), eine andere Studie verlangte Zitat und Abschnittsnummer zugleich (19). Offen ist die Wirkung: In Frage-Antwort-Systemen wurden Antworten durch den Zwang zum Beleg schlechter (62), oder die Belege passten schlechter zur Aussage (61). Ob das beim Codieren von Interviews auch so ist, hat nach meiner Suche noch niemand gemessen. Ich habe dafür fünf gezielte Suchen gemacht und alle geöffneten Volltexte durchgesehen. Anlass war der Funktionstest des Prototyps: Dort gab ein kleines Modell reihenweise Beispiele aus dem Codebuch als Interviewzitate aus (`05_prototyp/funktionstest_sprachmodelle.md`).
