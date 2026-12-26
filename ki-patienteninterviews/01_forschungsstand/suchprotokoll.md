# Suchprotokoll

Stand: 26.12.2026. Alle Suchen fanden an diesem Tag statt.

## Womit gesucht wurde

| Weg | Genutzt für | Grenze |
|---|---|---|
| Allgemeine Websuche, teils auf Domains beschränkt (PubMed/PMC, arXiv, medRxiv, JMIR, Springer/BMC, Zenodo, GitHub u. a.) | Finden | Liefert nur wenige Treffer je Anfrage. Nicht so reproduzierbar wie eine Datenbanksuche. |
| PubMed Central, offener Datensatz des NCBI bei AWS | Öffnen im Volltext | Enthält nur frei lizenzierte Artikel |
| arXiv, Datensatz der Cornell University bei Google Cloud | Öffnen im Volltext | Nur arXiv-Preprints |
| Literaturlisten der geöffneten PMC-Artikel (Schneeballverfahren) | Finden | 256 verschiedene Einträge zu KI und qualitativer Auswertung per Skript gesammelt, alle nach Sprach- und Länderbegriffen durchsucht, rund 130 davon einzeln gelesen; keine zusätzliche Studie mit deutschen Patienteninterviews |

**Nicht möglich:** direkte Suche in PubMed (Schnittstelle), Europe PMC, Embase, Scopus, Web of Science, LIVIVO und Google Scholar. Die Netzfreigabe der Arbeitsumgebung oder fehlende Lizenzen standen dem entgegen. Deshalb ist dies **keine systematische Übersicht**, sondern eine gezielte Suche. Unten stehen fertige Suchbefehle zum Nachholen.

## Ergebnis in Zahlen

- 93 Suchanfragen: 56 zum Forschungsstand, 4 zusätzlich zu Gegenargumenten, 33 zu Datenquellen
- 115 Arbeiten im Volltext geöffnet (70 aus PMC, 45 von arXiv), davon 92 bei der Suche zum Forschungsstand
- 30 davon in die Studientabelle aufgenommen
- 13 Hinweise, die nicht geöffnet werden konnten (`nicht_geoeffnet.csv`)

**Aufgenommen**, wenn mindestens eines zutraf: deutschsprachige Daten; andere nicht-englische Daten aus dem Gesundheitsbereich; Vergleich KI–Mensch mit Kennzahlen; Prüfung erfundener Zitate; Übersichtsarbeit zum Thema.

**Geöffnet, aber nicht aufgenommen** (Auswahl mit Grund): Lalk et al. 2025 (PMC12098529; Gefühlserkennung in deutschen Therapietranskripten, keine Codierung) · Hallmen u. a. 2026 (arXiv 2610.08055; simulierte deutsche Beratungsgespräche, Notenvergabe) · MedQADE 2026 (arXiv 2607.01103; deutsche Prüfungsfragen) · Kondo et al. 2024 (PMC11704766) und PMC11716517 (japanische Gruppen, Sprache der Daten im Text nicht genannt) · PMC13695002 (Uganda, ins Englische übersetzt) · Bijker et al. 2024 (PMC11310599; Forenbeiträge) · Kirsten et al. 2025 (arXiv 2501.19275; Befragung von Forschenden) · reine Werkzeug- und Methodenbeiträge.

## Suchbegriffe

Deutsch:

1. ChatGPT qualitative Inhaltsanalyse deutschsprachige Interviews Gesundheitsforschung Vergleich menschliche Codierung Intercoder-Reliabilität
2. KI-gestützte qualitative Inhaltsanalyse Patienteninterviews Sprachmodelle Versorgungsforschung Studie 2025 2026
3. Künstliche Intelligenz qualitative Forschung Gesundheitswissenschaften Interviews Codierung MAXQDA AI Assist Vergleich Evaluation
4. Ullrich Gesundheitswesen Kodierung Interviewdaten Versorgungsforschung ChatGPT Zeitaufwand
5. Pflegeinterviews LLM Mayring Kodierung „open-weight“ Modelle Cohens Kappa
6. Sprachmodelle Leitfadeninterviews Pflege OR Medizin OR Reha „qualitative Inhaltsanalyse“ LLM Codierung Kappa
7. Patienteninterviews KI Sprachmodell thematische Analyse Long COVID OR Krebs OR Diabetes OR Rheuma OR Depression
8. Freitextkommentare Patientenbefragung deutsch large language model Klassifikation Codierung
9. narrative Interviews Krankheitserfahrungen Künstliche Intelligenz Auswertung Sprachmodell
10. lokales Sprachmodell datenschutzkonform Auswertung qualitativer Interviews Gesundheitsforschung
11. DKVF / DEGAM / GMDS / DGSMP Kongress Abstract LLM qualitative Interviews
12. „Qualitative Forschung mit KI“ Zenodo

Englisch (Auswahl, jeweils mit Varianten):

13. large language model qualitative content analysis German patient interviews comparison human coders
14. LLM thematic analysis healthcare interviews non-English transcripts deductive coding Cohen's kappa
15. „German“ interview transcripts LLM Mayring Kuckartz open-weight local model
16. „interviews were conducted in German“ large language model coding human coders
17. DIPEx / healthtalk / krankheitserfahrungen.de large language model illness narratives
18. DIPEx Switzerland patient narratives natural language processing
19. German psychotherapy transcripts large language model local Llama
20. LLM coding German open-ended survey responses
21. LLM thematic analysis interviews Dutch / Danish / Swedish / Norwegian / Finnish
22. … French / Italian / Spanish / Portuguese, original language versus English translation
23. … Chinese / Korean / Arabic / Turkish / Persian
24. fabricated quotes hallucinated quotations LLM thematic analysis verbatim check
25. COREQ+LLM reporting guideline
26. gezielte Suchen nach einzelnen Arbeiten und Gruppen (Zöllner/Mages/Maier, Mayring, Wosny/Hastings, Grespan/Stamm, Forster/Donsa, Fischer/Biemann, Fedosov u. a., Kivity, Butler)

## Fertige Suchbefehle zum Nachholen

**PubMed**

```
("large language model*"[tiab] OR LLM[tiab] OR ChatGPT[tiab] OR "GPT-4*"[tiab] OR "generative AI"[tiab] OR "generative artificial intelligence"[tiab])
AND ("qualitative content analysis"[tiab] OR "thematic analysis"[tiab] OR "qualitative analysis"[tiab] OR "qualitative coding"[tiab] OR codebook[tiab])
AND (German*[tiab] OR Swiss[tiab] OR Austria*[tiab] OR Germany[ad] OR Switzerland[ad] OR Austria[ad])
AND 2023:2026[dp]
```

**LIVIVO und Google Scholar**

```
("Sprachmodell" OR "ChatGPT" OR "Large Language Model" OR "Künstliche Intelligenz")
AND ("qualitative Inhaltsanalyse" OR "thematische Analyse" OR Kodierung OR Codierung)
AND (Patient* OR Erkrankte OR Krankheitserfahrung*) AND Interview*
```

Vor einer Veröffentlichung sollte eine Person mit Bibliothekszugang diese Suche in mindestens PubMed, Scopus oder Web of Science und LIVIVO wiederholen.
