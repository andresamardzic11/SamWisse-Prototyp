# Barcelona bei Nacht – ein Flug ohne Schnitt

![Ankunft vor der Sagrada Família](vorschau/1-15_Sagrada_Familia.jpg)

Zwei Minuten, eine einzige Kamerafahrt: vom dunklen Meer über den Ciutadella‑Park durch den Arc de Triomf, den Passeig de Sant Joan entlang, die Treppe hinunter in die Metro, eine Station mitfahren, die Rolltreppe hoch – und vor einem steht die Sagrada Família. Dann die Türme hinauf und hoch über die ganze Stadt.

Alles ist echte 3D‑Geometrie, gebaut aus Karten‑ und Höhendaten. Es gibt kein Video‑ oder Bildmaterial von Dritten.

Im Ordner [`vorschau`](vorschau) liegen Standbilder in Full HD (48 Samples, die Endfassung mit 128 wird noch etwas klarer) und eine grobe Vorschau des ganzen Films.

| Zeit | Was passiert |
|---|---|
| 0:00 | Tief über dem Meer, Lichter spiegeln sich, Tibidabo am Horizont |
| 0:06 | Über den Strand, die Bahnanlagen und den Park Ciutadella |
| 0:16 | Promenade Lluís Companys, unter Leuten, auf den Arc de Triomf zu |
| 0:29 | Durch den Bogen hindurch |
| 0:31 | Passeig de Sant Joan: Taxis, Busse H12 und V19, Roller, Räder, Terrassen, Lichterketten |
| 0:54 | Plaça de Tetuan: durch einen Tunnel aus Lichterbögen, über den Zebrastreifen |
| 0:57 | Station Tetuan: Treppe, Sperren, Bahnsteig, einsteigen |
| 1:04 | Fahrt mit der L2 |
| 1:10 | Station Sagrada Família: aussteigen, Rolltreppe nach oben |
| 1:15 | Plaça de Gaudí: schwimmende Laternen auf dem Teich, Bäume voller Lichter, dahinter die Geburtsfassade |
| 1:26 | Spirale um die Türme bis über das Kreuz |
| 1:44 | Rückzug über das Eixample, Trams, Torre Glòries, Meer |

**In der Szene:** 145.000 Gebäude mit echten Grundrissen, 52.000 Bäume, 85.000 Laternen, 15.600 Fahrzeuge in der Ferne, dazu entlang der Strecke 2.000 simulierte Fahrzeuge mit Ampeln, 950 geparkte, 67 Räder und E‑Scooter, rund 1.700 Menschen draußen und 246 in der Metro.

---

## Final rendern auf einer gemieteten Grafikkarte

Du brauchst kein Blender und keine Vorkenntnisse, nur vier Befehle zum Kopieren.

### 1. Rechner mieten

Zum Beispiel bei **Vast.ai** oder **RunPod** ein Konto anlegen und 10 $ einzahlen. Dann eine Maschine auswählen:

* **1× RTX 4090** (oder 5090). Mehrere Karten gehen auch, das Skript nutzt automatisch alle. Doppelt so viele Karten bedeuten halbe Zeit bei etwa gleichem Preis.
* „On‑Demand“, nicht „Interruptible“
* mindestens **32 GB RAM**, **60 GB Festplatte**, möglichst schneller Prozessor
* Vorlage: Ubuntu mit CUDA, **mit Jupyter** (dann läuft alles im Browser)
* Falls es ein Feld für Umgebungsvariablen gibt: `NVIDIA_DRIVER_CAPABILITIES=all`. Damit läuft der schnellste Modus (OptiX). Ohne ihn nimmt das Skript automatisch CUDA.

### 2. Projekt hochladen

In Jupyter das ZIP `barcelona-render-kit.zip` hochladen, dann ein Terminal öffnen:

```bash
apt-get update && apt-get install -y unzip && unzip -q barcelona-render-kit.zip -d film && cd film
bash barcelona/gpu/setup.sh
```

Das installiert alles und baut die Szene, etwa 3 bis 5 Minuten.

### 3. Erst messen, dann entscheiden

```bash
bash barcelona/gpu/benchmark.sh 0.45
```

`0.45` durch den Stundenpreis deiner Maschine ersetzen. Nach ein paar Minuten steht da, wie viele Stunden und Dollar der ganze Film auf genau dieser Maschine kostet.

### 4. Probestück ansehen (5 Sekunden Film, wenige Cent)

```bash
START=960 END=1080 bash barcelona/gpu/render_all.sh
```

Danach liegt `output/piece_960-1080_1920x1080.mp4` bereit, mit Ton. So siehst du die echte Endqualität, bevor du den ganzen Film bezahlst. Die Bilder werden später nicht noch einmal gerechnet.

### 5. Ganzen Film rendern

```bash
nohup bash barcelona/gpu/render_all.sh > render.log 2>&1 &
tail -f render.log
```

Das Browserfenster darf danach zu. Bricht etwas ab, einfach denselben Befehl nochmal starten: fertige Bilder bleiben erhalten. Am Ende glättet das Skript das restliche Flimmern (`smooth.py`), setzt Titel, Abspann und Ton dazu und legt den Film in `output/barcelona_1920x1080.mp4`.

**Herunterladen und danach die Maschine löschen („Destroy“, nicht nur „Stop“)** – sonst läuft die Uhr weiter.

### Was kostet das?

Schätzung für **eine RTX 4090 zu 0,45 $ pro Stunde** (Preisstand Dezember 2026, schwankt täglich). Gemessen habe ich nur auf einer CPU und dann hochgerechnet, deshalb Schritt 3 nicht auslassen:

| Qualität | Rechenzeit | Kosten |
|---|---|---|
| Full HD, 128 Samples (**Empfehlung**) | 3 – 7 h | 1,50 – 3,50 $ |
| Full HD, 64 Samples (`render_all.sh 1920 1080 64`, etwas weicher) | 2 – 5 h | 1 – 2,50 $ |
| 4K, 96 Samples | 7 – 16 h | 3 – 7,50 $ |

Eine RTX 5090 ist etwa 40 % schneller, kostet aber meist mehr. Auch eine RTX 3090 funktioniert, der Benchmark zeigt, was günstiger kommt. Bei Karten ab 20 GB laufen automatisch zwei Bilder gleichzeitig, das spart Geld.

### Varianten

```bash
bash barcelona/gpu/render_all.sh 3840 2160 96                  # 4K
bash barcelona/gpu/render_all.sh 1920 1080 256                 # noch ruhigeres Bild
START=720 END=1370 bash barcelona/gpu/render_all.sh            # nur ein Stück (24 Bilder = 1 Sekunde), hier der Boulevard
```

Eigener PC mit NVIDIA‑Karte: Python 3.13 installieren, `pip install -r barcelona/requirements.txt`, dann `python barcelona/build.py` und `python barcelona/render.py --out frames/final --device AUTO`.

---

## Etwas ändern

Nach jeder Änderung `python build.py` (etwa eine Minute). Sind schon Bilder gerechnet, den Ordner `frames/final_…` vorher löschen, sonst bleiben die alten Bilder stehen. Ein einzelnes Bild zum Prüfen: `python render.py --out ../frames/test --frames 1040 --res 960 540 --spp 16`.

| Wunsch | Datei | Stelle |
|---|---|---|
| Kamerafahrt, Tempo, Brennweite, Helligkeit | `camera.py` | Liste `WAY`: Zeit, Position, Blickpunkt, Brennweite, Belichtung |
| Mehr oder weniger Leute | `crowd.py` | `walkers(n_prom, n_boul, n_sag)`, `groups` |
| Verkehrsdichte, Fahrzeugtypen, Ampeln | `traffic.py` | `lanes`, `NAMES`, `CROSS` |
| Kleidung, Frisuren, Körper | `people.py` | `WALKERS` |
| Lichterketten, Laternen, Terrassen, Bäume | `street.py` | `garlands`, `street_lights`, `TERR`, `trees` |
| Lichterbögen, Schriftzug „BARCELONA“, Platz vor der Metro | `plaza.py` | `ARCHES`, `lettering`, `TREES` |
| Laternen auf dem Teich, Lichterketten in den Bäumen, Leuchtkugeln | `plaza.py` | `gaudi` |
| Beleuchtung der Sagrada Família | `sagrada.py` | `lights` |
| Himmel, Dunst, Farblook | `city.py` `sky`, `mats.py` `fog_group`, `look.py` | |
| Musik und Geräusche | `soundtrack.py` | oder eigene Musik (120 Sekunden) als `output/soundtrack.wav` ablegen, bevor der Film gerendert wird |
| Titel und Abspann | `encode.py` | `cards`, ganz weglassen mit `--no-title` |

`check_path.py` und `check_hits.py` prüfen, ob die Kamera irgendwo durch ein Haus, ein Auto oder einen Menschen fliegt. `tidy.py` prüft, ob in ihrer Nähe Autos, Räder und Fußgänger durcheinander hindurchlaufen; beim Bauen der Szene räumt es solche Fälle selbst weg.

## Quellen

* Gebäude, Straßen, Bäume, Laternen: © OpenStreetMap contributors und Overture Maps Foundation, Open Database License (ODbL). **Der Hinweis muss beim Veröffentlichen genannt werden**; er steht bereits im Abspann.
* Gelände: Copernicus DEM, © DLR e.V. 2010–2014 und © Airbus Defence and Space GmbH 2014–2018, bereitgestellt im Rahmen von COPERNICUS durch die Europäische Union und die ESA.
* Körper‑Grundmodell: MakeHuman (CC0).
* Alles andere – Bauwerke, Fahrzeuge, Metro, Kleidung, Texturen, Musik – ist in diesem Ordner programmiert.

Die Sagrada Família ist mit Jesus‑Turm und Kreuz gezeigt, die Fassadendetails sind frei interpretiert. Werbung in Metro und Haltestellen, die Lichterbögen an der Plaça de Tetuan und die Laternen auf dem Teich sind erfunden.
