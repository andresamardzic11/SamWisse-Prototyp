# Urteil zur Forschungslücke

Stand: 26.12.2026. Nummern in Klammern verweisen auf die Studientabelle.

## Kurz gesagt: teilweise offen

- **Geschlossen** ist die allgemeine Frage „Kann KI Interviews ähnlich codieren wie Menschen?“. Dazu gibt es Dutzende Studien und allein 2026 mindestens drei Übersichtsarbeiten.
- **Offen** ist sie für den genauen Fall: deutschsprachige **Patienten**interviews, ein festes Codebuch, zwei unabhängig codierende Menschen als Vergleich und eine gemessene Zitattreue. Dafür habe ich keine Studie gefunden.
- **Eng** ist die Lücke trotzdem: Deutsch allein ist kein neuer Beitrag mehr. Es gibt schon Arbeiten mit deutschen Interviews und sehr wahrscheinlich auch eine mit deutschen **Pflege**interviews.

## Was belegt ist

1. Eine Übersichtsarbeit mit Suche bis Oktober 2025 fand 16 Studien, die KI und Menschen im Gesundheitsbereich vergleichen. Zwölf nutzten englische Daten, die übrigen Hebräisch, Japanisch oder Spanisch. **Keine nutzte deutsche Daten** (28).
2. Eine zweite Übersichtsarbeit aus Witten/Herdecke nennt fehlende Belege für nicht-englische Sprachen und fehlende Vergleiche offener Modelle ausdrücklich als Forschungsbedarf (30).
3. Mit deutschen Interviews wurde der Vergleich schon gemacht, aber zu IT-Sicherheit (1). Deutsche Therapiegespräche und Anamnesegespräche wurden mit lokalen Modellen ausgewertet, aber mit Skalenwerten statt mit einem Codebuch (3, 4, 5).
4. Der engste Vergleichsfall ist eine hebräische Studie mit 70 Krebs- und Diabeteskranken: KI–Mensch κ = 0,71, Mensch–Mensch κ = 0,74 (7). Sie prüfte nur einen kleinen Teil der Interviews und maß die Zitattreue nicht.
5. Erfundene oder veränderte Zitate sind ein echtes Problem. In einer Studie waren nur 68 % der KI-Zitate wörtlich (21). Ein kleines lokales Modell erfand bei norwegischem Text sogar Seitenangaben (15).

## Was gegen das Projekt spricht

| Einwand | Beleg | Folge für das Projekt |
|---|---|---|
| Das Feld ist voll. Ein weiterer Vergleich „KI gegen Mensch“ überrascht niemanden. | 28, 29, 30 | Frage enger fassen, siehe unten |
| Die Neuheit „Deutsch + Gesundheit + offene Modelle“ ist vermutlich schon vergeben: Zöllner, Mages & Maier, 13 offene Modelle an deutschen Pflegeinterviews. | nur Suchauszug, **nicht geöffnet** | Vor dem Start lesen. Patienten, zwei menschliche Codierer und Zitattreue müssen den Unterschied machen. |
| 419 Forschende lehnen KI für deutende (reflexive) Verfahren ab. Kappa passt zu diesen Verfahren ohnehin nicht. | [Karhu et al. 2026](https://arxiv.org/abs/2605.00922), geöffnet; Original nicht geöffnet | Nur codebuchgestützte Inhaltsanalyse, keine reflexive Analyse |
| Übereinstimmung ist nicht dasselbe wie Qualität. Eine Fachperson bevorzugte KI- und Menschen-Codes blind etwa gleich oft, obwohl die Übereinstimmung niedrig war. | 25 | Streitfälle zusätzlich blind beurteilen lassen |
| KI-Fehler können bestimmte Gruppen stärker treffen. | 26 | Fehler nach Gruppen aufschlüsseln, soweit die Daten das erlauben |
| Kleine Modelle, die auf deinen PC passen, sind auf Deutsch vermutlich schwächer. In einer Studie mit kurzen Umfrageantworten erreichte ein 3B-Modell ohne Beispiele κ = 0,47, GPT-4o 0,76. | 2 | Kleines Modell als Untergrenze testen, zusätzlich ein größeres offenes Modell |
| Ergebnisse veralten mit jeder Modellgeneration. | eigene Einschätzung | Offene Modelle mit fester Version nutzen; Messverfahren und Code als bleibenden Beitrag anlegen |

## Was Vermutung ist

- Dass deutsche Patientenerzählungen schwerer zu codieren sind als englische. Studien zu Japanisch (11) und Norwegisch (15) deuten in diese Richtung, eine zu Italienisch (18) eher nicht. Für Deutsch weiß man es nicht.
- Dass Zöllner et al. die Lücke nicht schließt. Das stützt sich nur auf Suchauszüge.
- Dass eine österreichische Studie zu Gesundheitsdatenspende (Forster et al. 2026) deutsche Interviews nutzte. Laut Suchauszug wurde dort kein formales Übereinstimmungsmaß berechnet.

## Was offen ist

- PubMed, Embase, Scopus, Web of Science, LIVIVO und Google Scholar konnte ich nicht direkt durchsuchen. Die Übersichtsarbeiten 29 und 30 schlossen nicht-englische Artikel aus. Eine deutsche Arbeit kann uns allen entgangen sein.
- 13 Hinweise ließen sich nicht öffnen (`01_forschungsstand/nicht_geoeffnet.csv`).
- Laut Suchauszug wurde im Oktober 2026 eine Metaanalyse zu KI und Fachleuten beim Codieren klinischer Texte registriert. Sie könnte die Lücke bald verkleinern.

## Folgerung: die Frage schärfen

Die ursprüngliche Frage ist zu breit. Drei engere Fassungen kamen infrage:

| | Frage | Neu daran | Machbar für dich? |
|---|---|---|---|
| **A** (gewählt) | Wie gut wenden lokal betriebene offene Sprachmodelle ein festes Codebuch auf deutschsprachige Patienteninterviews an, verglichen mit zwei unabhängigen Menschen, und wie oft stehen die angegebenen Zitate nicht wörtlich im Transkript? | Deutsche Patientendaten, menschlicher Vergleichswert und Zitattreue in einer Studie | ja, mit zweiter Person; offene Daten gibt es (siehe `03_daten`) |
| B | Verändert eine Übersetzung ins Englische die Codierung deutscher Patienteninterviews? | Direkter Sprachvergleich am selben Text | ja, aber Übersetzungsdienste sind ein Datenschutzproblem |
| C | Bevorzugen Fachleute blind die Codierung von Menschen oder KI, wenn beide sich widersprechen? | Qualität statt Übereinstimmung | nur mit mehreren Fachleuten |

**A** ist am besten machbar und liefert auch bei schlechtem KI-Ergebnis eine brauchbare Aussage. Aus C übernehme ich eine kleine Blindprüfung der Streitfälle. B bleibt eine mögliche Erweiterung.
