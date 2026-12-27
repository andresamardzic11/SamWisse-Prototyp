# Barcelona bei Nacht

![Gran Via als Graben](vorschau/bild_8_Gran_Via.jpg)

Zwei Minuten, eine einzige Kamerafahrt ohne Schnitt, gebaut nach dem Ablauf der Todesstern‑Vorlage: ein ruhiger Blick aus dem All, Sturz auf die Stadt, tief und rasend schnell durch die Straßen, Vollbremsung an Rohren, Lüftern und Funken, durch die Metro, an der Sagrada Família hoch und kopfüber wieder hinunter, über die Kante in den Graben der Gran Via mit Brücken, Lichtringen und Dampf, dicht am Flugzeug vorbei und zurück ins All.

Alles ist echte 3D‑Geometrie, gebaut aus Karten‑ und Höhendaten. Körper, Haut, Haare und Kleidung der Menschen stammen aus dem freien Projekt MakeHuman (CC0, darf ohne Bedingungen benutzt werden). Sonst gibt es kein Bild‑ oder Videomaterial von Dritten, und über dem Bild liegt keine Schrift.

---

## Film rendern, nur mit dem Handy

Du brauchst zwei Dateien: **`barcelona-render-kit.zip`** und **`START.ipynb`**. Speichere beide auf dem Handy.

### 1. Grafikkarte mieten

1. Im Handy‑Browser **vast.ai** öffnen, Konto anlegen, E‑Mail bestätigen und Guthaben einzahlen: 10 $ für Full HD, 20 $ für 4K (Minimum sind 5 $). Das Guthaben muss deutlich höher sein als die `GRENZE` in START.ipynb, denn die Maschine kostet auch beim Einrichten, beim Zusammensetzen und beim Herunterladen Geld. Ist es leer, hält sie an und kann mitsamt den Bildern gelöscht werden.
2. Bei den Vorlagen („Templates“) **NVIDIA CUDA** nehmen, und zwar mit **Jupyter**. Dann läuft alles im Browser.
3. Eine Maschine aussuchen:
   * **1× RTX 4090** (oder 5090)
   * „On‑Demand“, nicht „Interruptible“
   * mindestens **32 GB RAM**
   * Festplatte („Disk“) auf **60 GB** stellen, und zwar **vor** dem Mieten, später lässt sie sich nicht mehr ändern
4. **Rent** antippen und warten, bis die Maschine bereit ist. Das dauert meist einige Minuten, manchmal länger.

### 2. Hochladen und starten

1. Bei der Maschine auf **Open** oder **Jupyter** tippen. Warnt der Browser vor dem Zertifikat, ist das hier normal: trotzdem fortfahren.
2. Auf das **Hochladen‑Symbol** (Pfeil nach oben) tippen und **nur `START.ipynb`** auswählen. Das ZIP kommt gleich auf einem anderen Weg.
3. **START.ipynb** öffnen: antippen, dann oben auf **Open**. In manchen Versionen öffnet sie sich nach dem Hochladen von selbst.
4. Ist links die Dateiliste im Weg, ganz links auf das **Ordner‑Symbol** tippen, dann klappt sie zu.
5. In das graue Feld tippen und bei `PREIS` den Stundenpreis deiner Maschine eintragen (mit Punkt, nicht mit Komma). Für 4K bei `SCHAERFE` `'4K'` hinschreiben und die `GRENZE` auf 10 setzen. Dann oben auf **▶**.
6. Unter dem Feld erscheint ein orangefarbener Knopf **ZIP auswählen**: antippen und `barcelona-render-kit.zip` auswählen. Er überträgt die Datei in kleinen Teilen und macht nach Hängern selbst weiter. Die Seite offen lassen, bis dort „Schritt 1 von 4“ steht. Reißt es doch einmal ganz ab: noch einmal auf ▶ und das ZIP neu auswählen, dann geht es an derselben Stelle weiter.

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

Schätzung für **eine RTX 4090 zu 0,45 $ pro Stunde** (Preisstand Dezember 2026, schwankt täglich). Für 4K stammen die Zahlen aus den Testbildern eines echten Laufs am 25. Dezember 2026: 22 Sekunden pro Bild und Karte, auf zwei RTX 4090 zu 0,987 $ pro Stunde also 8,8 Stunden und 8,70 $. Full HD ist nur auf einem normalen Prozessor gemessen und hochgerechnet. Die Zahlen für deine Maschine stehen nach den Testbildern in `STATUS.txt`.

| Qualität | Rechenzeit | Kosten |
|---|---|---|
| Full HD, 128 Samples | 3 – 8 h | 1,50 – 4 $ |
| Full HD, 64 Samples (etwas weicher) | 2 – 6 h | 1 – 3 $ |
| 4K, 96 Samples | etwa 18 h (mit zwei Karten 9 h) | etwa 8 $ |

4K stellst du in `START.ipynb` bei `SCHAERFE` ein. Mit 60 GB Festplatte speichert die Maschine die Bilder platzsparend, mit 120 GB in voller Qualität. Im Terminal geht es so: `W=3840 H=2160 MAXH=24 bash film/barcelona/start.sh 0.45 10`.

---

## Der Film

| Zeit | Was passiert |
|---|---|
| 0:00 | Ruhiger Blick auf Europa bei Nacht, eine Raumstation zieht vorbei |
| 0:05 | Sturz durch die Wolken auf Barcelona, dicht an einem Flugzeug vorbei |
| 0:13 | Promenade Lluís Companys: knapp über den Köpfen, an den Laternen entlang, durch den Arc de Triomf |
| 0:22 | Passeig de Sant Joan: an den Balkonen entlang |
| 0:27 | Nachtbaustelle: Vollbremsung an Rohr, Lüftern und Schweißfunken, dann Vollgas unter der Rohrbrücke durch |
| 0:32 | Tief über den Boulevard, durch die Lichterbögen, die Metrotreppe hinunter |
| 0:37 | Metro: Bahnhof, Fahrt mit der L2, Rolltreppe |
| 0:46 | Über den Teich, senkrecht an der Sagrada Família hoch, zwischen den Türmen durch, um das Kreuz herum |
| 0:58 | Kopfsprung hinunter in den Carrer de la Marina, unter Lichterketten und Leuchtsternen |
| 1:06 | Im Bogen um einen großen Lichterbaum auf die Avinguda Diagonal: Nachtmarkt, neben der Straßenbahn her, wieder unter die Bäume |
| 1:17 | Zwischen den Häusern auf die Torre Glòries zu, Feuerwerk, eng um den Turm |
| 1:25 | Über die Kante in den Graben der Gran Via: Brücken, Schienen, tausende Lichter, drei Lichtringe, Dampfwolke |
| 1:39 | Aus dem Graben heraus, unter einem Flugzeug durch und daran vorbei |
| 1:42 | Zurück ins All |
| 1:54 | Hinter der Erde geht die Sonne auf |

---

## Etwas ändern

Eigener PC mit NVIDIA‑Karte: Python 3.13 installieren, `pip install -r barcelona/requirements.txt`, dann `python barcelona/build.py` und `python barcelona/render.py --out frames/final --device AUTO`.

Nach jeder Änderung `python build.py` (etwa zwei Minuten). Sind schon Bilder gerechnet, den Ordner `frames/final_…` vorher löschen, sonst bleiben die alten Bilder stehen. Ein einzelnes Bild zum Prüfen: `python render.py --out ../frames/test --frames 700 --res 960 540 --spp 16`.

| Wunsch | Datei | Stelle |
|---|---|---|
| Kamerafahrt, Tempo, Neigung, Helligkeit | `camera.py` | `WAY` (Zeit, Position, Brennweite, Belichtung), `LEAN`, `SPIN`, `LOOK` |
| Graben der Gran Via: Wände, Brücken, Ringe, Dampf, Drohnen | `trench.py` | `RINGS`, `GANTRY`, `TRUSS`, `STEAM`, `DRONES` |
| Raumstation, Flugzeuge | `station.py`, `extras.py` | `T0`, `T1`; `AIR_2`, in `camera.py` `airliner` |
| Baustelle, Schweißer, Funken | `worksite.py` | `WELD`, `GRIND`, `particles` |
| Straßenbahn, Nachtmarkt, Lichterbaum, Lichterketten, Kran, Feuerwerk | `details.py` | `TRAMS`, `STALL_S`, `CONE`, `chains`, `crane`, `bursts` |
| Erde, Wolken, Sonnenaufgang | `orbit.py` | |
| Mehr oder weniger Leute, Bewegung | `crowd.py`, `alive.py` | `walkers`, `groups` |
| Aussehen der Menschen: Kleiderfarben, Haarfarben, Taschen, Brillen | `people.py` | `PAL`, `HAIR`, `WALKERS` |
| Neue Gesichter, Frisuren, Kleidung | `prep_people.py` | `CH` (braucht das freie npm‑Paket `ara3d-data`) |
| Verkehr, Ampeln | `traffic.py` | `lanes`, `NAMES`, `CROSS` |
| Lichterketten am Boulevard, Laternen, Terrassen, Bäume | `street.py` | `garlands`, `street_lights`, `TERR`, `trees` |
| Sagrada Família | `sagrada.py` | `lights` |
| Himmel, Dunst, Farblook | `city.py` `sky`, `mats.py` `fog_group`, `look.py` | |
| Musik und Geräusche | `soundtrack.py` | macht `barcelona_ton.m4a`; eigene Musik (120 Sekunden) einfach unter diesem Namen ablegen |

Nach jeder Änderung an der Kamera `check_path.py` und `check_hits.py` laufen lassen: Sie zeigen genau, wo die Kamera durch ein Haus, eine Lampe, ein Auto oder einen Menschen fliegen würde. `tidy.py` räumt beim Bauen Autos, Räder und Fußgänger weg, die durcheinander hindurchlaufen würden.

## Hochkant für TikTok und Instagram

`bash barcelona/hochkant.sh FERTIG_barcelona.mp4` macht aus dem 4K‑Film eine Fassung in 1080×1920. Der Ausschnitt wandert mit, damit Schweißer, Turmspitze, Lichterbaum, Torre Glòries und Flugzeug im Bild bleiben. Das Schwarz am Anfang fällt weg.

## Quellen

Diese Angaben gehören beim Veröffentlichen in die **Videobeschreibung** (im Film selbst steht absichtlich nichts):

> Map data © OpenStreetMap contributors, Overture Maps Foundation (ODbL). Terrain: Copernicus DEM © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA. City lights: GeoNames (CC BY 4.0), Natural Earth. People: MakeHuman and its community (CC0). Made with Blender.

Die Sagrada Família ist mit Jesus‑Turm und Kreuz gezeigt, die Fassadendetails sind frei interpretiert. Baustelle, Nachtmarkt, Lichterbaum, Lichterbögen, Leuchtsterne, Laternen auf dem Teich, Feuerwerk und die Werbung in Metro und Haltestellen sind erfunden. Der Graben der Gran Via liegt an der echten Stelle, mit den echten Brücken, ist aber tiefer als in Wirklichkeit und frei ausgestattet.
