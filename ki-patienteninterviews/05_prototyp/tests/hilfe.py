"""Gemeinsame Hilfen für die Tests."""
import tempfile
from pathlib import Path

from interviewcodierung.daten import Code, lies_transkript

BEISPIELE = Path(__file__).resolve().parent.parent / "beispiele"


def datei(inhalt: str, name: str = "T9.txt") -> Path:
    pfad = Path(tempfile.mkdtemp()) / name
    pfad.write_text(inhalt, encoding="utf-8")
    return pfad


def transkript(inhalt: str, **kw):
    return lies_transkript(datei(inhalt), **kw)


CODEBUCH = {"K01": Code("K01", "Eins", "erste Definition", stichworte=("angst",)),
            "K02": Code("K02", "Zwei", "zweite Definition", stichworte=("tablette",))}
