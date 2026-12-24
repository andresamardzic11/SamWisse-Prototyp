# Barcelona bei Nacht: Jagd auf eine Sternschnuppe

![Torre Glòries mit Feuerwerk](vorschau/bild_7_Torre_Glories.jpg)

Zwei Minuten, eine einzige Kamerafahrt ohne Schnitt. Eine Sternschnuppe fällt aus dem All auf Barcelona, und die Kamera jagt ihr hinterher: in Schwüngen über die Promenade, an Balkonen entlang, durch einen Funkenregen, in die Metro, senkrecht an der Sagrada Família hoch, kopfüber wieder hinunter, neben einer Straßenbahn her, um die Torre Glòries herum und zurück ins All.

Alles ist echte 3D‑Geometrie, gebaut aus Karten‑ und Höhendaten. Es gibt kein Bild‑ oder Videomaterial von Dritten, und über dem Bild liegt keine Schrift.

---

## Film rendern, nur mit dem Handy

Du brauchst zwei Dateien: **`barcelona-render-kit.zip`** und **`START.ipynb`**. Speichere beide auf dem Handy.

### 1. Grafikkarte mieten

1. Im Handy‑Browser **vast.ai** öffnen, Konto anlegen, 10 $ einzahlen (Minimum sind 5 $).
2. Bei den Vorlagen („Templates“) **NVIDIA CUDA** nehmen, und zwar mit **Jupyter**. Dann läuft alles im Browser.
3. Eine Maschine aussuchen:
   * **1× RTX 4090** (oder 5090)
   * „On‑Demand“, nicht „Interruptible“
   * mindestens **32 GB RAM**
   * Festplatte („Disk“) auf **60 GB** stellen
4. **Rent** antippen und warten, bis die Maschine bereit ist. Das dauert meist einige Minuten, manchmal länger.

### 2. Hochladen und starten

1. Bei der Maschine auf **Open** oder **Jupyter** tippen. Warnt der Browser vor dem Zertifikat, ist das hier normal: trotzdem fortfahren.
2. Auf das **Hochladen‑Symbol** (Pfeil nach oben) tippen und `barcelona-render-kit.zip` auswählen. Fragt Jupyter wegen der Größe nach („Large file size warning“), auf **Upload** tippen. Danach genauso `START.ipynb` hochladen.
3. **START.ipynb** öffnen: antippen, dann oben auf **Open**. In manchen Versionen öffnet sie sich nach dem Hochladen von selbst.
4. Ist links die Dateiliste im Weg, ganz links auf das **Ordner‑Symbol** tippen, dann klappt sie zu.
5. In das graue Feld tippen und bei `PREIS` den Stundenpreis deiner Maschine eintragen. Dann oben auf **▶**.

Das war's. Die Maschine richtet sich ein, rechnet ein paar Testbilder, bestimmt daraus Zeit und Kosten, wählt die beste Qualität, die in deine Grenze passt (voreingestellt höchstens 6 $ und 11 Stunden), und rendert los. Du kannst den Browser schließen.

**Nachsehen:** START.ipynb wieder öffnen, in das graue Feld tippen und noch einmal auf ▶. Darunter stehen dann Fortschritt, Restzeit, Kosten und das zuletzt gerechnete Bild. Das stört das Rendern nicht.

### 3. Film holen, Maschine löschen

Steht dort **FERTIG!**, erscheinen zwei Knöpfe: der Film in bester Qualität und eine kleine Fassung zum Verschicken. Antippen, herunterladen, kurz ansehen, und danach bei vast.ai die Maschine **löschen („Destroy“)**. „Stop“ reicht nicht, dann kostet der Speicher weiter.

### Falls ▶ nicht geht

In Jupyter ein **Terminal** öffnen und diese Zeile einfügen. Sie macht genau dasselbe, und man darf sie jederzeit wieder einfügen, auch zum Nachsehen:

```bash
cd "$(dirname "$(find / -name 'barcelona-render-kit*.zip' 2>/dev/null | head -n 1)")"; [ -d film ] || python3 -m zipfile -e barcelona-render-kit*.zip film; bash film/barcelona/start.sh 0.45 6
```

`0.45` ist der Preis pro Stunde, `6` die Obergrenze in Dollar. Anhalten: `bash film/barcelona/start.sh stop`. Der Stand steht auch in `film/STATUS.txt`, der fertige Film heißt `film/FERTIG_barcelona.mp4`.

Hat das Handy die Datei beim Speichern in `START.ipynb.json` oder `START.ipynb.txt` umbenannt: nach dem Hochladen antippen, **Rename**, und die zusätzliche Endung löschen.

### Was kostet das?

Schätzung für **eine RTX 4090 zu 0,45 $ pro Stunde** (Preisstand Dezember 2026, schwankt täglich). Gemessen habe ich nur auf einem normalen Prozessor und dann hochgerechnet. Die echten Zahlen für deine Maschine stehen nach den Testbildern in `STATUS.txt`.

| Qualität | Rechenzeit | Kosten |
|---|---|---|
| Full HD, 128 Samples | 3 – 8 h | 1,50 – 4 $ |
| Full HD, 64 Samples (etwas weicher) | 2 – 6 h | 1 – 3 $ |
| 4K, 96 Samples | 7 – 18 h | 3 – 8 $ |

4K geht über das Terminal: `W=3840 H=2160 MAXH=20 bash film/barcelona/start.sh 0.45 9`, und dazu 120 GB Festplatte mieten.

---

## Der Film

| Zeit | Was passiert |
|---|---|
| 0:00 | Im All über der Erde bei Nacht, die Sternschnuppe schießt am Objektiv vorbei |
| 0:07 | Sturz durch die Wolken auf Barcelona |
| 0:13 | Promenade Lluís Companys: dicht über den Köpfen, hoch über die Laternen, durch den Arc de Triomf |
| 0:23 | Passeig de Sant Joan: gekippt an den Balkonen entlang |
| 0:27 | Nachtbaustelle: großes Rohr, Schweißer, Funkenregen, riesige Lüfter, unter der Rohrbrücke durch |
| 0:33 | Über die Baumkronen, durch die Lichterbögen, kopfüber die Metrotreppe hinunter |
| 0:41 | Metro: Bahnhof, Fahrt mit der L2, Rolltreppe |
| 0:52 | Über den Teich, senkrecht an der Sagrada Família hoch, zwischen den Türmen durch |
| 1:02 | Die Sternschnuppe zündet den Stern auf dem Marienturm an |
| 1:06 | Kopfsprung hinunter in den Carrer de la Marina, unter Lichterketten und Leuchtsternen |
| 1:20 | Avinguda Diagonal: Nachtmarkt, Überholmanöver neben der Straßenbahn, wieder unter die Bäume |
| 1:27 | Torre Glòries: im Korkenzieher um den Turm, Feuerwerk |
| 1:40 | Zurück ins All, an einem Flugzeug vorbei |
| 1:55 | Die Sternschnuppe verschwindet hinter der Erde, die Sonne geht auf |

---

## Etwas ändern

Eigener PC mit NVIDIA‑Karte: Python 3.13 installieren, `pip install -r barcelona/requirements.txt`, dann `python barcelona/build.py` und `python barcelona/render.py --out frames/final --device AUTO`.

Nach jeder Änderung `python build.py` (etwa zwei Minuten). Sind schon Bilder gerechnet, den Ordner `frames/final_…` vorher löschen, sonst bleiben die alten Bilder stehen. Ein einzelnes Bild zum Prüfen: `python render.py --out ../frames/test --frames 700 --res 960 540 --spp 16`.

| Wunsch | Datei | Stelle |
|---|---|---|
| Kamerafahrt, Tempo, Neigung, Helligkeit | `camera.py` | `WAY` (Zeit, Position, Brennweite, Belichtung), `LEAN`, `SPIN`, `LOOK` |
| Sternschnuppe: Weg, Schweif, Glitzer | `camera.py`, `star.py` | `LEAD`, `WIND`, `DART`, `STAR`; `TAIL`, `GLITTER` |
| Baustelle, Schweißer, Funken | `worksite.py` | `WELD`, `GRIND`, `particles` |
| Straßenbahn, Nachtmarkt, Lichterketten, Kran, Feuerwerk | `details.py` | `TRAMS`, `STALL_S`, `chains`, `crane`, `bursts` |
| Erde, Wolken, Sonnenaufgang | `orbit.py` | |
| Mehr oder weniger Leute, Bewegung | `crowd.py`, `alive.py` | `walkers`, `groups` |
| Verkehr, Ampeln | `traffic.py` | `lanes`, `NAMES`, `CROSS` |
| Lichterketten am Boulevard, Laternen, Terrassen, Bäume | `street.py` | `garlands`, `street_lights`, `TERR`, `trees` |
| Sagrada Família | `sagrada.py` | `lights` |
| Himmel, Dunst, Farblook | `city.py` `sky`, `mats.py` `fog_group`, `look.py` | |
| Musik und Geräusche | `soundtrack.py` | macht `barcelona_ton.m4a`; eigene Musik (120 Sekunden) einfach unter diesem Namen ablegen |

Nach jeder Änderung an der Kamera `check_path.py` und `check_hits.py` laufen lassen: Sie zeigen genau, wo die Kamera durch ein Haus, eine Lampe, ein Auto oder einen Menschen fliegen würde. `tidy.py` räumt beim Bauen Autos, Räder und Fußgänger weg, die durcheinander hindurchlaufen würden.

## Quellen

Diese Angaben gehören beim Veröffentlichen in die **Videobeschreibung** (im Film selbst steht absichtlich nichts):

> Map data © OpenStreetMap contributors, Overture Maps Foundation (ODbL). Terrain: Copernicus DEM © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA. City lights: GeoNames (CC BY 4.0), Natural Earth. Human base mesh: MakeHuman (CC0). Made with Blender.

Die Sagrada Família ist mit Jesus‑Turm und Kreuz gezeigt, die Fassadendetails sind frei interpretiert. Baustelle, Nachtmarkt, Lichterbögen, Leuchtsterne, Laternen auf dem Teich, Feuerwerk und die Werbung in Metro und Haltestellen sind erfunden.
