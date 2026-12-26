#!/usr/bin/env python3
"""Sammelt alle Links aus den Dokumenten und prüft PMC- und arXiv-Links am offiziellen Archiv.

Andere Adressen werden nur aufgelistet. Mit --alle versucht das Skript, auch sie zu öffnen
(sinnvoll auf einem Rechner ohne Netzsperre).
"""
import concurrent.futures as cf, csv, json, pathlib, re, sys, urllib.error, urllib.request

ORDNER = pathlib.Path(__file__).resolve().parent.parent
URL = re.compile(r"https?://[^\s)>|;\"'“”]+")


def hole(url: str, zeit: int = 60) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "linkpruefung/1.0"}), timeout=zeit) as r:
        return r.read(200_000)


def pruefe(url: str, alle: bool) -> tuple[str, str]:
    try:
        if m := re.search(r"/articles/(PMC\d+)", url):
            liste = hole(f"https://pmc-oa-opendata.s3.amazonaws.com/?list-type=2&prefix={m[1]}.&max-keys=50").decode()
            k = re.findall(rf"<Key>({m[1]}\.\d+/{m[1]}\.\d+\.json)</Key>", liste)
            if not k:
                return "nicht im offenen Archiv", ""
            return "geprüft", json.loads(hole("https://pmc-oa-opendata.s3.amazonaws.com/" + k[-1])).get("title", "")
        if m := re.search(r"arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5})", url):
            d = json.loads(hole(f"https://storage.googleapis.com/storage/v1/b/arxiv-dataset/o?prefix=arxiv/arxiv/pdf/{m[1][:4]}/{m[1]}&maxResults=5"))
            return ("geprüft", "PDF vorhanden") if d.get("items") else ("nicht im Archiv", "")
        if not alle:
            return "nicht geprüft", ""
        hole(url, 30)
        return "erreichbar", ""
    except (urllib.error.URLError, OSError, ValueError) as e:
        return "Fehler", str(e)[:80]


def main() -> int:
    fundorte: dict[str, set[str]] = {}
    for muster in ("*.md", "0*/*.md", "0*/*.csv", "05_prototyp/*.md", "bericht/*.md", "bericht/*.html"):
        for datei in ORDNER.glob(muster):
            if datei.name == "linkpruefung.csv":
                continue
            for u in URL.findall(datei.read_text(encoding="utf-8-sig")):
                fundorte.setdefault(u.rstrip(".,:*`"), set()).add(str(datei.relative_to(ORDNER)))
    alle = "--alle" in sys.argv
    with cf.ThreadPoolExecutor(6) as ex:
        ergebnis = dict(zip(fundorte, ex.map(lambda u: pruefe(u, alle), fundorte)))
    ziel = ORDNER / "bericht" / "linkpruefung.csv"
    with ziel.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["link", "ergebnis", "titel_oder_hinweis", "kommt_vor_in"])
        for u in sorted(fundorte, key=lambda u: (ergebnis[u][0], u)):
            w.writerow([u, *ergebnis[u], ", ".join(sorted(fundorte[u]))])
    for art in sorted({e[0] for e in ergebnis.values()}):
        print(f"{art}: {sum(e[0] == art for e in ergebnis.values())}")
    return 1 if any(e[0] in ("Fehler", "nicht im Archiv") for e in ergebnis.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
