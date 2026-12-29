# Fallen: Übergabe

16-Sekunden-Loop zu „Fallen“ von Jovan & EZ KAMIL (prod. baluiuiui), nach dem Prinzip des Doomsday-Loops aus `die-rille`: eine Kamerafahrt ohne Schnitt, alles auf Kick und Snare gelegt, nahtloser Loop, eigene Figur. Auftrag vom 28.12.2026: gleiches Prinzip, muss keine Stadt sein, soll zum Song passen.

## Song
- Quelle: TikTok-Clip von `@jovan_mp3` (32 s). Die ersten 16 s sind der Refrain mit Beat, danach ein Teil ohne Drums.
- Gemessen: 120 BPM, Snare auf jeder vollen Sekunde (0,757 s, 1,757 s, ...), der Loop beginnt bei 0,007 s. 8 Takte = 16,000 s = 384 Bilder bei 24 fps, ein Schlag = 12 Bilder.
- Refrain laut Spracherkennung: Ich renne, weil sie (die Welt, im Clip eingeblendet) hinter mir zerfällt. Später: Egal, wo du hingehst, dein Gepäck bist immer du selbst.
- Der Ton liegt absichtlich nicht im Repository, weil es öffentlich ist. `ton.py` schneidet ihn aus einer WAV-Datei. Der TikTok-Ton ist stark komprimiert (rund 32 kbit/s); für die Endfassung die Originaldatei nehmen.

## Idee
Eine Figur ohne Gesicht rennt mit gelbem Koffer über ein Möbiusband aus Sichtbeton. Hinter ihr bricht es im Takt weg. Durch die Verdrehung läuft sie am Ende kopfüber, die letzte Platte bricht, sie fällt auf das nächste, heile Band 92 m tiefer. Dort beginnt der Loop von vorn. Farben wie im Clip der Künstler: Schwarzweiß und Signalgelb. Gelb ist nur der Koffer.
Regeln: Die Figur stellt keinen der Künstler dar, keine Markenlogos, kein Songtext und keine Titel im Bild.

## Ablauf in Schlägen (0 bis 32, zwei Schläge = 1 s)
Fall 0 bis 4,5 · Landung 4,5 (Kick) · Tore auf den Snares · Lücke reißt ab 13,5 auf (Snare) · Sprung 15 bis 16,5 (beide Kick) · Stillstand 24,5 (Kick) · letzte Platte bricht 27 (Kick) · Fall bis 32. Die Platten brechen in Achteln, das Licht stößt auf jeder Snare.

## Dateien
- `plan.py`: Takt, Band, Laufweg, Zerfall, Kamera, Haltung der Figur. `build.py`: Szene (rund 6 s). `check.py`: prüft Naht, Bildausschnitt, Sicht und Kameraabstand ohne Rendern. `render.py`: Bilder. `film.sh`: Bilder und Ton zum Film. `drehbuch.py`: Tafel mit zwölf Bildern.
- Einrichten: `uv venv -p 3.13 /root/bl && uv pip install -p /root/bl/bin/python bpy==5.3.1 numpy scipy pillow`, dann `python build.py`, `python check.py`, `python render.py --out bilder --device CPU --res 640 360 --spp 8`. Mit Grafikkarte `--device AUTO`.

## Stand
- Szene, Bewegung und Vorschau fertig. Loop-Naht rechnerisch auf unter 0,1 mm genau.
- Offen: Rückmeldung zum Drehbuch, danach Feinschliff und Render-Paket für die Miet-GPU (Muster: `paket/` in `die-rille`).
