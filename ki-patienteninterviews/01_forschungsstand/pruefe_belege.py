#!/usr/bin/env python3
"""Prüft jedes Zitat aus belege.csv wörtlich am Original.

Die Volltexte kommen aus den offiziellen offenen Archiven:
  - PubMed Central  (NCBI-Datensatz bei Amazon Web Services)
  - arXiv           (Datensatz der Cornell University bei Google Cloud)

Aufruf:   python pruefe_belege.py            (lädt fehlende Texte und prüft)
          python pruefe_belege.py --neu      (lädt alle Texte neu)

Für arXiv-PDFs wird das Programm "pdftotext" (Poppler) benötigt.
"wörtlich" heißt hier: alle Buchstaben, Ziffern und Satzzeichen stimmen überein.
Ausgeglichen werden nur Leerzeichen, Zeilenumbrüche, Trennstriche am Zeilenende
und typografische Varianten (z. B. gerade oder geschwungene Anführungszeichen).
"""
import csv, json, pathlib, re, subprocess, sys, unicodedata, urllib.parse, urllib.request

ORDNER = pathlib.Path(__file__).resolve().parent
CACHE = ORDNER / ".volltexte"      # wird nicht mit gespeichert (siehe .gitignore)


def lade(url: str) -> bytes:
    anfrage = urllib.request.Request(url, headers={"User-Agent": "belegpruefung/1.0"})
    with urllib.request.urlopen(anfrage, timeout=120) as antwort:
        return antwort.read()


def volltext(kennung: str, neu: bool) -> tuple[str, str]:
    """Liefert (Text, Quelladresse) zu einer PMC- oder arXiv-Kennung."""
    CACHE.mkdir(exist_ok=True)
    datei = CACHE / (kennung.replace("/", "_") + ".txt")
    adresse_datei = CACHE / (kennung.replace("/", "_") + ".url")
    if datei.exists() and adresse_datei.exists() and not neu:
        return datei.read_text(encoding="utf-8"), adresse_datei.read_text(encoding="utf-8")
    if kennung.startswith("PMC"):
        basis = "https://pmc-oa-opendata.s3.amazonaws.com/"
        liste = lade(f"{basis}?list-type=2&prefix={kennung}.&max-keys=200").decode()
        schluessel = [k for k in re.findall(r"<Key>([^<]+)</Key>", liste) if re.fullmatch(rf"({kennung}\.\d+)/\1\.txt", k)]
        if not schluessel:
            raise RuntimeError("nicht im offenen PMC-Datensatz")
        adresse = basis + urllib.parse.quote(sorted(schluessel, key=lambda k: int(k.split("/")[0].split(".")[1]))[-1])
        text = lade(adresse).decode("utf-8", errors="replace")
    else:
        monat = kennung.split(".")[0]
        antwort = json.loads(lade("https://storage.googleapis.com/storage/v1/b/arxiv-dataset/o"
                                  f"?prefix=arxiv/arxiv/pdf/{monat}/{kennung}&maxResults=50"))
        namen = [e["name"] for e in antwort.get("items", [])]
        if not namen:
            raise RuntimeError("nicht im arXiv-Datensatz")
        neueste = sorted(namen, key=lambda n: int(re.search(r"v(\d+)\.pdf$", n).group(1)))[-1]
        adresse = "https://storage.googleapis.com/arxiv-dataset/" + urllib.parse.quote(neueste)
        pdf = CACHE / (kennung + ".pdf")
        pdf.write_bytes(lade(adresse))
        roh = subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
        tab = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
        text = roh + "\n" + tab
    datei.write_text(text, encoding="utf-8")
    adresse_datei.write_text(adresse, encoding="utf-8")
    return text, adresse


def vergleichsform(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    for alt, neu in {"“": '"', "”": '"', "„": '"', "’": "'", "‘": "'", "–": "-", "—": "-", "‐": "-", "‑": "-", "−": "-"}.items():
        text = text.replace(alt, neu)
    return re.sub(r"[\s\u00ad-]+", "", text)


def main() -> int:
    neu = "--neu" in sys.argv
    zeilen = list(csv.DictReader((ORDNER / "belege.csv").open(encoding="utf-8-sig"), delimiter=";"))
    texte, fehler, gefunden = {}, [], 0
    for z in zeilen:
        k = z["kennung"]
        if k not in texte:
            try:
                texte[k] = vergleichsform(volltext(k, neu)[0])
            except Exception as grund:           # Netzfehler o. Ä. offen melden, nicht verschweigen
                texte[k] = None
                print(f"NICHT LADBAR  {k}: {grund}")
        if texte[k] is None:
            fehler.append((z, "Quelle nicht ladbar"))
        elif vergleichsform(z["zitat_original"]) in texte[k]:
            gefunden += 1
        else:
            fehler.append((z, "Zitat nicht wörtlich gefunden"))
    print(f"{gefunden} von {len(zeilen)} Zitaten wörtlich gefunden; {len(texte)} Quellen geöffnet.")
    for z, grund in fehler:
        print(f"FEHLER  Studie {z['studie']} ({z['kennung']}): {grund}: {z['zitat_original'][:90]}")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
