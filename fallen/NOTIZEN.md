# Fallen: Übergabe

20-Sekunden-Loop zu „Fallen“ von Jovan & EZ KAMIL (prod. baluiuiui), nach dem Prinzip des Doomsday-Loops aus `die-rille`: eine Kamerafahrt ohne Schnitt, alles auf Kick und Snare gelegt, nahtloser Loop, eigene Figur. Auftrag vom 28.12.2026: gleiches Prinzip, muss keine Stadt sein, soll zum Song passen.

## Song
- Quelle: TikTok-Clip von `@jovan_mp3` (32 s). Die ersten 16 s sind der Refrain mit Beat, danach ein Teil ohne Drums.
- Gemessen: 120 BPM, Snare auf jeder vollen Sekunde (0,757 s, 1,757 s, ...), der Loop beginnt bei 0,007 s. 8 Takte = 16,000 s = 384 Bilder bei 24 fps, ein Schlag = 12 Bilder.
- Refrain laut Spracherkennung: Ich renne, weil sie (die Welt, im Clip eingeblendet) hinter mir zerfällt. Später: Egal, wo du hingehst, dein Gepäck bist immer du selbst.
- Der Ton liegt absichtlich nicht im Repository, weil es öffentlich ist. `ton.py` schneidet ihn aus einer WAV-Datei. Der TikTok-Ton ist stark komprimiert (rund 32 kbit/s); für die Endfassung die Originaldatei nehmen.

## Idee
Eine Figur ohne Gesicht rennt mit gelbem Koffer über ein Möbiusband aus Sichtbeton. Hinter ihr bricht es im Takt weg. Durch die Verdrehung läuft sie am Ende kopfüber, die letzte Platte bricht, sie fällt auf das nächste, heile Band 92 m tiefer. Dort beginnt der Loop von vorn. Farben wie im Clip der Künstler: Schwarzweiß und Signalgelb. Gelb ist nur der Koffer.
Regeln: Die Figur stellt keinen der Künstler dar, keine Markenlogos, kein Songtext und keine Titel im Bild.

## Ablauf in Schlägen der Geschichte (0 bis 32, ein Schlag = 0,5 s im alten Tempo)
Fall 0 bis 4,5 · Landung 4,5 (Kick) · Tore und Lichtstöße auf jeder Snare ab 5,5 · Lücke reißt ab 13,5 auf · Sprung 15 bis 16,5 · Stillstand 24,5 · letzte Platte bricht 27 · Fall bis 32.

## Rückmeldungen zum Tempo (29.12.2026)
1. Erste Fassung (16 s): „Ist zu schnell, mach es langsamer.“
2. Vorschau mit halbem Tempo (32 s, `git show a463006`): Er bewegt die Beine kaum. Die erste Fassung hat gefallen, er rannte nur ein bisschen zu schnell. Wunsch: das Video schneiden, an bestimmten Stellen etwas langsamer.
3. Jetzt: Szene, Kamera und Licht der ersten Fassung. `schnitt.py` streckt nur die Zeit: Fall und Landung im alten Tempo, der Lauf rund 25 % langsamer (drei statt vier Schritte je Sekunde), Sturz etwa 15 % langsamer. 20,000 s = 10 Takte = 480 Bilder. Die Tore samt Lichtstoß rücken dabei auf den nächsten passenden Kick oder Snare (`KNOTEN`). Beim Stillstand enden die Drums, dort bleibt das Licht ruhig. Der Text endet am Loop nach „fremde Straßennamen“.

## Dateien
- `plan.py`: Takt, Band, Laufweg, Zerfall, Kamera, Haltung der Figur. `build.py`: Szene (rund 13 s). `check.py`: prüft Naht, Bildausschnitt, Sicht und Kameraabstand ohne Rendern. `render.py`: Bilder. `film.sh`: Bilder und Ton zum Film. `schnitt.py`: Zeitplan des gestreckten Films. `drehbuch.py`: Tafel mit zwölf Bildern.
- Einrichten: `uv venv -p 3.13 /root/bl && uv pip install -p /root/bl/bin/python bpy==5.3.1 numpy scipy pillow`, dann `python build.py`, `python check.py`, `python render.py --out bilder --device CPU --res 640 360 --spp 8`. Mit Grafikkarte `--device AUTO`.

## Stand (29.12.2026)
- Schneller Schnitt aus den fertigen Bildern (optischer Fluss, `python schnitt.py ALT NEU`) wurde als Tempo-Vorschau verschickt. Beine und Koffer verschmieren dabei, deshalb rechnet `render.py --schnitt` die gestreckten Zeitpunkte exakt aus der Szene (Zwischenbilder über `subframe`, Bewegungsunschärfe passend zum Tempo).
- Die gute Fassung (1280x720, 10 Strahlen je Bildpunkt) läuft in vier Etappen nach `cache/gut` (`nacht.sh`, Startbilder 1, 3, 2, 4, je rund 45 min).
- Schneller gerechnet: Wolken und Betonmaserung gelten nur noch für Kamerastrahlen, indirektes Licht nimmt Mittelwerte.
- `build.py` lässt Mauern, Blöcke und Bäume weg, die dem Kameraweg zu nahe stehen. Nach jeder Änderung an `CAM` neu bauen und `check.py` laufen lassen (`python check.py 0/4 2` prüft einen Teil, jedes zweite Bild).
- Offen: Rückmeldung zum Schnitt. Full HD mit Render-Paket für die Miet-GPU (Muster: `paket/` in `die-rille`). Hochkant braucht eigene Kamerawerte.
