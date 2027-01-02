# SamWisse-Prototyp – Taktiktafel aus Veo-Panoramavideos

Lokales Tool, das aus einem Veo-Panoramavideo (feste Kamera) eine abspielbare
2D-Taktiktafel erzeugt: Draufsicht 105 × 68 m, Spieler nach Team getrennt,
Torwart und Schiedsrichter markiert. Ball, Heatmaps und ganzes Spiel folgen.

```
Video ─► detect (YOLO + ByteTrack, Kacheln, 5 fps) ─► calibrate (Feldpunkte klicken)
      ─► analyze (Homographie → Meter, Teams per Trikotfarbe) ─► viewer (HTML-Taktiktafel)
```

## 1. Einrichten (Windows, einmalig)

Voraussetzungen: NVIDIA-Treiber (aktuell), Python 3.11 oder 3.12 von python.org.

```powershell
python check_system.py                                  # System prüfen -> system_report.txt
powershell -ExecutionPolicy Bypass -File setup_env.ps1  # .venv + PyTorch (CUDA) + Pakete
.\.venv\Scripts\Activate.ps1
```

Unter Linux: `bash setup_env.sh` und `source .venv/bin/activate`.
Am Ende muss `CUDA verfügbar: True` und dein GPU-Name erscheinen.

## 2. Ablauf für einen Clip

```powershell
python -m taktik detect videos\clip.mp4 --run runs\clip1 --duration 120   # 2 min ab Anfang
python -m taktik calibrate --run runs\clip1
python -m taktik analyze   --run runs\clip1
python -m taktik viewer    --run runs\clip1
```

Danach `runs\clip1\tactics_board.html` im Browser öffnen (offline, Daten eingebettet).

**Veo-Panorama-Download (Rohformat):** Die Datei ist 2048 × 2048 groß und enthält **zwei
Linsenbilder übereinander** (oben linke, unten rechte Feldhälfte). `detect` erkennt das
automatisch (`--layout stacked`) und trackt je Linse. Kalibriert wird jede Linse einzeln:

```powershell
python -m taktik calibrate --run runs\spiel --time 60 --view 0   # oben = linke Hälfte
python -m taktik calibrate --run runs\spiel --time 60 --view 1   # unten = rechte Hälfte
```

Tipp: einen Zeitpunkt vor Anpfiff wählen (`--time`), wenn das Feld leer ist. `analyze`
rechnet jede Linse mit ihrer eigenen Kalibrierung um und entfernt Doppelte im Überlappungsbereich.

| Schritt | Kontrolle (im Run-Ordner) |
|---|---|
| detect | `detect_preview.mp4` (Boxen + Track-IDs), `detections.csv`, `crops/` |
| calibrate | `calibration_check.jpg`: gelbe Linien müssen auf den Feldlinien liegen |
| analyze | `teams_preview.mp4`, `teams_crops.jpg` (Spieler je Team), `board.png`, `tracks.csv` |
| viewer | `tactics_board.html`: Play/Pause, Zeitleiste, Tempo, Laufwege, IDs |

### Kalibrierung – was du tun musst

Es öffnen sich zwei Fenster: das Videobild und eine Feldskizze. In der Skizze ist
der gesuchte Punkt **rot markiert**, der Name steht auch unten im Videobild.

- **Linksklick** auf genau diesen Punkt im Video → weiter zum nächsten Punkt
- **Leertaste**: Punkt ist nicht sichtbar → überspringen · **p** zurück · **x** Klick löschen
- **Enter**: fertig · **Esc**: abbrechen
- Die **Lupe** zeigt die Umgebung des Mauszeigers vergrößert: auf die Linien-*Schnittpunkte* klicken.

Mindestens 4 Punkte, **für das Veo-Panorama 12+ Punkte, über das ganze Feld verteilt**
(Ecken, Mittellinie, Mittelkreis, Strafraum- und Torraumecken links und rechts).
Das Tool gibt den erwarteten Fehler pro Punkt in Metern aus. Werte unter ~1 m sind gut.
Korrigieren: `--edit`.

**Warum kein reine Homographie?** Das Veo-Panorama ist zylindrisch projiziert (horizontale
Bildposition ∝ Blickwinkel, ~210° Bildwinkel), die nahe Seitenlinie erscheint als „V“.
Getestet an einem Veo-Screenshot mit 30 Punkten: Homographie 8,6 m Fehler, Panorama-Kameramodell
0,9 m. Ab 8 Punkten passt das Tool daher zusätzlich ein Kameramodell an (Position, Höhe,
Neigung, Brennweite) und wählt per Kreuzvalidierung das beste Modell. Ab 10 Punkten wird auch
die Feldgröße geschätzt. Kennst du die echten Maße, nimm lieber `--length 100 --width 64 --fixed-size`.

## 3. Ausgabeformat

`tracks.csv`: `frame, time_s, track_id, team (A/B/leer), role (player/goalkeeper/referee/unknown), x, y`
in Metern. Ursprung ist die Ecke oben links (Torlinie links, Seitenlinie weit weg von der Kamera),
x läuft entlang der Länge, y entlang der Breite. Team **A** ist das Team, das zu Spielbeginn
links verteidigt. `teams.json` enthält Trikotfarben und die Zuordnung pro Track.

### Analyse-Viewer: pitch-replay

Für Statistiken und einen ausgebauten Viewer lassen sich die Ergebnisse ins Format von
[pitch-replay](https://github.com/Sujar-Henry/pitch-replay) (MIT) exportieren:

```powershell
python -m taktik export --run runs\clip1          # -> runs\clip1\pitch_replay\
```

pitch-replay in einer **eigenen** Umgebung installieren (es pinnt `supervision<0.31`,
wir brauchen das neuere `trackers`), z. B. im Nachbarordner:

```powershell
git clone https://github.com/Sujar-Henry/pitch-replay.git ..\pitch-replay
py -3.12 -m venv ..\pitch-replay\.venv
..\pitch-replay\.venv\Scripts\pip install -e "..\pitch-replay"
..\pitch-replay\.venv\Scripts\pitch-replay view  runs\clip1\pitch_replay --trails --control --lines --labels speed
..\pitch-replay\.venv\Scripts\pitch-replay stats runs\clip1\pitch_replay
..\pitch-replay\.venv\Scripts\pitch-replay render runs\clip1\pitch_replay -o runs\clip1\board.mp4 --trails --shape --control --lines --labels speed
```

Damit gibt es: Laufwege, Heatmaps (Taste H), Raumkontrolle (C), Abwehrlinien (D), Teamform (S),
Tempo/Distanz/Sprints je Track und MP4-Export. Für `render --side-by-side` (Video | Tafel)
verlangt pitch-replay zusätzlich `[extract]` (PyTorch + RF-DETR, ca. 3 GB) und ein Video mit
derselben Bildrate wie die Tracking-Daten – dafür schreibt der Export `source.mp4` (5 fps).
`analyze` fügt abgerissene Tracks zusammen (Idee aus pitch-replay): im Testclip 44 -> 29 IDs,
11 je Team. Hinweise: Die Statistiken gelten trotzdem je Track, nicht garantiert je Spieler. Ballbesitz und
Pässe brauchen den Ball (kommt noch). Die Spielrichtung gilt für den ganzen Export,
deshalb Halbzeiten getrennt exportieren.

## 4. Wichtige Optionen (`detect`)

| Option | Standard | Hinweis |
|---|---|---|
| `--fps` | 5 | Abtastrate. Bei vielen ID-Wechseln 8–10 probieren. |
| `--model` | `yolo11s.pt` | `yolo11n.pt` ist ca. 2× schneller, findet aber weniger weit entfernte Spieler |
| `--tiles` | `auto` | Kacheln in ~Originalauflösung. Im Test: 84 statt 48 Personen gefunden vs. `1x1` |
| `--imgsz` | 1280 | Kachelgröße. Passt in 4 GB VRAM |
| `--half` | aus | FP16. Auf GTX-16xx-Karten gab es früher NaN-Probleme, erst testen |
| `--start/--duration` | ganzes Video | in Sekunden |

## Hardware-Einschätzung (GTX 1650 Super, 4 GB)

- YOLO11s bei 1280 px mit 2–3 Kacheln pro Bild ist realistisch. Geschätzt (noch nicht auf
  deiner Karte gemessen): ca. 4–8 Bilder/s, also 2 min Clip ≈ 2–3 min, 90 min Spiel
  (27 000 Bilder bei 5 fps) ≈ 1–2 h. Gut machbar über Nacht.
- Größere Modelle (m/l/x) oder Training lokal sind mit 4 GB knapp. Training des
  Ballmodells daher in Google Colab.

## Bekannte Grenzen des Prototyps

- Standardmodell ist COCO „person“: Es erkennt auch Betreuer und Ersatzspieler am Spielfeldrand.
  Personen außerhalb des Feldes werden über die Kalibrierung herausgefiltert, direkt an
  der Seitenlinie Stehende können aber als „Schiedsrichter“ erscheinen.
- Teams werden per Trikotfarbe (Median-Lab-Farbe des Oberkörpers, Rasen ausgeblendet) und
  KMeans getrennt. Torwart und Schiedsrichter sind Farb-Ausreißer und werden über die
  Position eingeordnet. Bei ID-Wechseln zwischen nahen Spielern kann ein Track falsch liegen.
- Seitenwechsel zur Halbzeit ist noch nicht berücksichtigt (wichtig fürs ganze Spiel).
- Ein Spezialmodell (Spieler/Torwart/Schiedsrichter/Ball, z. B. in Colab feinjustiert)
  würde Erkennung und Rollen deutlich verbessern.

## Projektstruktur

```
check_system.py      System-Check (nur Standardbibliothek)
setup_env.ps1/.sh    virtuelle Umgebung einrichten
taktik/
  __main__.py        Kommandozeile (detect | calibrate | analyze | viewer | export)
  video.py           Video lesen, Frame-Sampling
  detect_track.py    YOLO mit Kacheln + ByteTrack (Paket `trackers`)
  colors.py          Trikotfarbe je Box
  pitch.py           Spielfeldmaße, Kalibrierpunkte, Linien
  mapper.py          Homographie (+ Krümmungskorrektur) Bild <-> Meter
  calibrate.py       Klick-Werkzeug + Kontrollbild
  analyze.py         Projektion, Teamtrennung, Glättung, Kontrollbilder
  render.py          2D-Tafel mit OpenCV (PNG)
  viewer.py          HTML-Taktiktafel
  cleanup.py         Track-Stücke zusammenfügen (nach pitch-replay, MIT)
  export_pitch_replay.py  Export ins pitch-replay-Format (Parquet + source.mp4)
```

## Nächste Schritte

1. Ball: Kachel-Inferenz mit kleinem Ballmodell, Interpolation von Lücken, Ballspur im Viewer
2. Ganzes Spiel: Halbzeit-Seitenwechsel, Speicher/Laufzeit prüfen
3. Viewer: Heatmaps und Durchschnittspositionen pro Team/Spieler
