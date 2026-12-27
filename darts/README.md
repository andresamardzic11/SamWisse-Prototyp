# Dart-Zähler

Zählt Steeldarts automatisch mit einer Handykamera. Läuft komplett im Browser, ohne Abo, ohne Server und ohne fremde KI-Modelle. Das Kamerabild verlässt das Handy nicht.

## Benutzen

1. Seite in **Safari oder Chrome** öffnen. In der Claude-App ist die Kamera gesperrt.
2. Handy auf ein Stativ stellen: 60 bis 100 cm von der Scheibe, 30 bis 45 Grad von der Seite, außerhalb der Wurfbahn.
3. Alle Pfeile ziehen, „Kamera starten“, Gitter prüfen, „Passt“.
4. Werfen. Rote Treffer sind unsicher: antippen und prüfen. Nach drei Pfeilen ziehen, dann ist der nächste Spieler dran.

Lokal am PC: `python3 -m http.server` in diesem Ordner, dann `http://localhost:8000`. Auf dem Handy braucht die Kamera eine https-Adresse.

## So funktioniert es

- **Scheibe finden:** Das bekannte Muster aus Rot, Grün, Schwarz und Hell wird über das Bild gelegt, bis es passt.
- **Pfeil finden:** Bild vor und nach dem Wurf werden genau ausgerichtet und verglichen. Aus der Kameralage folgt, in welche Richtung der Pfeil ragt, und damit, welches Ende die Spitze ist.
- **Ziehen erkennen:** Sieht die Scheibe wieder leer aus, ist die Aufnahme zu Ende.

| Datei | Inhalt |
|---|---|
| `vision.js` | Bilderkennung |
| `game.js` | Regeln für 301, 501, 701, Checkout-Vorschläge |
| `app.js`, `index.html` | Oberfläche |
| `test/` | Regeltests, Simulator, Genauigkeitsmessung |

## Stand der Genauigkeit

An einer echten Scheibe wurde die App **noch nicht gespielt**. Bisher geprüft:

- Scheibe automatisch gefunden: 10 von 10 echten Fotos (Beispielbilder aus dem Projekt `bnww/dart-sense`, liegen nicht in diesem Repo).
- Einzelner Pfeil auf einem echten Foto: 1 von 1 richtig.
- Simulator, neue Szenen, Kamera 25 bis 50 Grad schräg: 65 von 75 Würfen richtig (87 %), keiner übersehen, keiner doppelt.
- Simulator, fast frontal: 12 von 15 richtig, Fehler werden dort nicht als unsicher markiert. Deshalb schräg aufstellen.

Bekannte Schwächen: Spitze hinter einem anderen Pfeil verdeckt, Treffer direkt am Draht, harter Schlagschatten.

## Verbessern

Falsche Treffer in der App korrigieren, dann Menü, „Fehlerbilder speichern“. Die Datei enthält die Bilder vor und nach dem Wurf und den richtigen Wert.

```
node --test test/game.test.js
SEED=900 node test/throws.js 5
```
