# KI und deutsche Patienteninterviews: Projektvorbereitung

Stand: 26.12.2026. **Ergebnis in einem Satz:** Das Projekt lohnt sich, wenn du die Frage enger fasst und eine zweite codierende Person findest.

**Entschieden am 26.12.2026:** engere Frage mit Zusatzfrage zu Satznummern, Daten aus dem Projekt ChroMo, Suche nach zweiter Person und Betreuung an der eigenen Hochschule und in Witten/Herdecke. Was jetzt zu tun ist, steht in `07_startmaterial/0_Naechste_Schritte.docx`.

| Ordner | Inhalt |
|---|---|
| `bericht/` | **Hier anfangen:** Bericht auf zwei Seiten (PDF), Ergebnis der Linkprüfung |
| `01_forschungsstand/` | Studientabelle (Excel, CSV), wörtliche Belege, Suchprotokoll, Merkliste nicht geöffneter Hinweise |
| `02_urteil/` | Ist die Lücke offen? Belegtes, Vermutung, offene Punkte |
| `03_daten/` | Datenquellen: Was ist erlaubt, wer bekommt Zugang, was ist anzufragen? |
| `04_studienplan/` | Studienplan (Word, Markdown), Codebuch-Entwurf, Simulation zur Stichprobe |
| `05_prototyp/` | Python-Programm mit Anleitung, Tests, künstlichen Beispieltexten und Funktionstest mit echten Sprachmodellen |
| `06_mails/` | Drei Mailentwürfe, nicht abgesendet |
| `07_startmaterial/` | **Nächste Schritte** als Checkliste, dazu Entwürfe zum Loslegen: Exposé, Codieranleitung, Präregistrierung, Unterlagen für Ethik und Datenschutz (Word, Markdown) |
| `werkzeuge/` | Skripte, die Zitate und Links erneut am Original prüfen |

**Selbst nachprüfen**

```
python werkzeuge/pruefe_belege.py          # alle wörtlichen Zitate am Original (braucht pdftotext für PDFs)
python werkzeuge/pruefe_links.py --alle    # alle Links, am besten auf einem Rechner ohne Netzsperre
```

**Regeln in diesem Ordner:** Quellen sind nur Arbeiten, die geöffnet wurden. Wo nur das Abstract gelesen wurde, steht das dabei. Was nur als Suchauszug vorlag, zählt nicht als Quelle und ist markiert. Beispieltexte im Prototyp sind künstlich, ihre Zahlen sind kein Forschungsergebnis. Es wurden keine Patienteninterviews heruntergeladen.
