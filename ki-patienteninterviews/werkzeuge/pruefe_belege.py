#!/usr/bin/env python3
"""Prüft alle Zitate aus den Dateien belege*.csv wörtlich am Original.

Die Spalte "kennung" sagt, woher der Text kommt:
  PMC…         Volltext aus PubMed Central (offener NCBI-Datensatz bei Amazon Web Services)
  2403.06607   arXiv-Preprint (Datensatz der Cornell University bei Google Cloud)
  PMID:…       nur das Abstract aus PubMed
  PPR…         nur das Abstract eines Preprints aus Europe PMC
  zenodo:…     Beschreibung eines Zenodo-Eintrags, mit "/Dateiname" genau diese eine Datei
  https://…    Webseite oder PDF

Von Datensätzen mit Interviews wird nur die Beschreibung geladen, nie eine Datei (INTERVIEWDATEN).

Aufruf:   python pruefe_belege.py            (lädt fehlende Texte und prüft)
          python pruefe_belege.py --neu      (lädt alle Texte neu)

Für PDFs wird das Programm "pdftotext" (Poppler) benötigt.
"wörtlich" heißt hier: alle Buchstaben, Ziffern und Satzzeichen stimmen überein.
Ausgeglichen werden nur Leerzeichen, Zeilenumbrüche, Trennstriche am Zeilenende
und typografische Varianten (z. B. gerade oder geschwungene Anführungszeichen).
"""
import concurrent.futures as cf
import csv, html, io, json, pathlib, re, subprocess, sys, tempfile, threading, time, unicodedata
import urllib.parse, urllib.request, zipfile
import xml.etree.ElementTree as ET

ORDNER = pathlib.Path(__file__).resolve().parent.parent
CACHE = ORDNER / "werkzeuge" / ".volltexte"      # wird nicht mit gespeichert (siehe .gitignore)
# Zu diesen Zenodo-Einträgen gehören Interviews. Hier ist nur die Beschreibung erlaubt.
INTERVIEWDATEN = {"17415476", "17880631", "17302270", "7773846", "6673833", "8329740"}
# Diese Seiten verbieten das Speichern ihrer Inhalte. Sie werden nur im Arbeitsspeicher gelesen.
NICHT_SPEICHERN = ("krankheitserfahrungen.de",)
_ncbi = threading.Lock()


def lade(url: str, versuche: int = 4) -> bytes:
    """Lädt eine Quelle. Ist der Server überlastet oder kurz nicht erreichbar, wartet das Skript und versucht es erneut."""
    for nr in range(1, versuche + 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "belegpruefung/1.0"}), timeout=60) as antwort:
                return antwort.read()
        except OSError as e:                      # HTTPError und URLError gehören dazu
            code = getattr(e, "code", None)
            if nr == versuche or (code and code < 500 and code != 429):
                raise
            time.sleep(2 * nr)
    raise OSError("nicht erreichbar")


def pdf_text(daten: bytes) -> str:
    with tempfile.TemporaryDirectory() as t:
        pdf = pathlib.Path(t) / "datei.pdf"
        pdf.write_bytes(daten)
        return "\n".join(subprocess.run(["pdftotext", *art, str(pdf), "-"], capture_output=True, check=True)
                         .stdout.decode("utf-8", "replace") for art in ([], ["-layout"]))


def docx_text(daten: bytes) -> str:
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    baum = ET.fromstring(zipfile.ZipFile(io.BytesIO(daten)).read("word/document.xml"))
    return "\n".join("".join(t.text or "" for t in absatz.iter(w + "t")) for absatz in baum.iter(w + "p"))


def html_text(quelltext: str) -> str:
    quelltext = re.sub(r"(?is)<(script|style|noscript|svg)\b.*?</\1>", " ", quelltext)
    return html.unescape(re.sub(r"<[^>]+>", " ", quelltext))


def aus_pmc(kennung: str) -> tuple[str, str]:
    basis = "https://pmc-oa-opendata.s3.amazonaws.com/"
    liste = lade(f"{basis}?list-type=2&prefix={kennung}.&max-keys=200").decode()
    schluessel = [k for k in re.findall(r"<Key>([^<]+)</Key>", liste) if re.fullmatch(rf"({kennung}\.\d+)/\1\.txt", k)]
    if not schluessel:
        raise RuntimeError("nicht im offenen PMC-Datensatz")
    adresse = basis + urllib.parse.quote(sorted(schluessel, key=lambda k: int(k.split("/")[0].split(".")[1]))[-1])
    return lade(adresse).decode("utf-8", errors="replace"), adresse


def aus_arxiv(kennung: str) -> tuple[str, str]:
    antwort = json.loads(lade("https://storage.googleapis.com/storage/v1/b/arxiv-dataset/o"
                              f"?prefix=arxiv/arxiv/pdf/{kennung.split('.')[0]}/{kennung}&maxResults=50"))
    namen = [e["name"] for e in antwort.get("items", [])]
    if not namen:
        raise RuntimeError("nicht im arXiv-Datensatz")
    neueste = sorted(namen, key=lambda n: int(re.search(r"v(\d+)\.pdf$", n).group(1)))[-1]
    adresse = "https://storage.googleapis.com/arxiv-dataset/" + urllib.parse.quote(neueste)
    return pdf_text(lade(adresse)), adresse


def aus_pubmed(kennung: str) -> tuple[str, str]:
    nummer = kennung.split(":")[1]
    adresse = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id={nummer}&retmode=xml"
    with _ncbi:                                  # höchstens drei Anfragen je Sekunde erlaubt
        time.sleep(0.4)
        baum = ET.fromstring(lade(adresse))
    teile = [e for e in baum.iter() if e.tag in ("ArticleTitle", "AbstractText")]
    if not teile:
        raise RuntimeError("kein Abstract gefunden")
    return "\n".join("".join(e.itertext()) for e in teile), adresse


def aus_europepmc(kennung: str) -> tuple[str, str]:
    adresse = f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=EXT_ID:{kennung}&format=json&resultType=core"
    treffer = json.loads(lade(adresse))["resultList"]["result"]
    if not treffer:
        raise RuntimeError("nicht in Europe PMC")
    return html_text(html.unescape(f"{treffer[0].get('title', '')}\n{treffer[0].get('abstractText', '')}")), adresse


def aus_zenodo(kennung: str) -> tuple[str, str]:
    nummer, _, datei = kennung.split(":", 1)[1].partition("/")
    adresse = f"https://zenodo.org/api/records/{nummer}"
    if datei:
        if nummer in INTERVIEWDATEN:
            raise RuntimeError("Interviewdaten: Dateien werden grundsätzlich nicht geladen")
        adresse += f"/files/{urllib.parse.quote(datei)}/content"
        daten = lade(adresse)
        if datei.endswith(".pdf"):
            return pdf_text(daten), adresse
        return (docx_text(daten) if datei.endswith(".docx") else daten.decode("utf-8", "replace")), adresse
    eintrag = json.loads(lade(adresse))
    m = eintrag["metadata"]
    zeilen = [m.get("title", ""), f"publication_date: {m.get('publication_date')}", f"access_right: {m.get('access_right')}",
              f"license: {(m.get('license') or {}).get('id')}", f"language: {m.get('language')}",
              html_text(m.get("description") or "")]
    zeilen += [f"file: {d['key']}" for d in eintrag.get("files") or []]
    return "\n".join(zeilen), adresse


def aus_web(kennung: str) -> tuple[str, str]:
    daten = lade(kennung)
    return (pdf_text(daten) if daten[:5] == b"%PDF-" else html_text(daten.decode("utf-8", "replace"))), kennung


def volltext(kennung: str, neu: bool) -> tuple[str, str]:
    """Liefert (Text, Quelladresse) zu einer Kennung."""
    CACHE.mkdir(exist_ok=True)
    name = re.sub(r"[^\w.-]+", "_", kennung)
    datei, adresse_datei = CACHE / (name + ".txt"), CACHE / (name + ".url")
    if datei.exists() and adresse_datei.exists() and not neu:
        return datei.read_text(encoding="utf-8"), adresse_datei.read_text(encoding="utf-8")
    wege = {"PMC": aus_pmc, "PMID:": aus_pubmed, "PPR": aus_europepmc, "zenodo:": aus_zenodo, "http": aus_web}
    text, adresse = next((f for anfang, f in wege.items() if kennung.startswith(anfang)), aus_arxiv)(kennung)
    if not any(s in kennung for s in NICHT_SPEICHERN):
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
    zeilen = []
    for datei in sorted(ORDNER.glob("0*/belege*.csv")):
        with datei.open(encoding="utf-8-sig") as f:
            for z in csv.DictReader(f, delimiter=";"):
                z["datei"] = datei.name
                zeilen.append(z)

    def besorge(kennung):
        try:
            return vergleichsform(volltext(kennung, neu)[0])
        except Exception as grund:               # Netzfehler o. Ä. offen melden, nicht verschweigen
            print(f"NICHT LADBAR  {kennung}: {grund}")
            return None

    kennungen = list(dict.fromkeys(z["kennung"] for z in zeilen))
    with cf.ThreadPoolExecutor(6) as ex:
        texte = dict(zip(kennungen, ex.map(besorge, kennungen)))
    fehler, gefunden = [], {}
    for z in zeilen:
        if texte[z["kennung"]] is None:
            fehler.append((z, "Quelle nicht ladbar"))
        elif vergleichsform(z["zitat_original"]) in texte[z["kennung"]]:
            gefunden[z["datei"]] = gefunden.get(z["datei"], 0) + 1
        else:
            fehler.append((z, "Zitat nicht wörtlich gefunden"))
    for name in sorted({z["datei"] for z in zeilen}):
        gesamt = sum(1 for z in zeilen if z["datei"] == name)
        print(f"{name}: {gefunden.get(name, 0)} von {gesamt} Zitaten wörtlich gefunden")
    print(f"{len([t for t in texte.values() if t])} von {len(texte)} Quellen geöffnet, {len(fehler)} Fehler")
    for z, grund in fehler:
        print(f"FEHLER  {z['quelle']} ({z['kennung']}): {grund}: {z['zitat_original'][:90]}")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
