"""Stolperstellen mit Excel und alten Windows-Dateien. Alle Daten sind künstlich."""
import contextlib
import csv
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from interviewcodierung.__main__ import main
from interviewcodierung.daten import Eingabefehler, lies_codebuch, lies_codierung, lies_transkript, schreibe_vorlage
from interviewcodierung.umwandeln import wandle_um
from tests.hilfe import CODEBUCH


class Excel(unittest.TestCase):
    def setUp(self):
        self.o = Path(tempfile.mkdtemp())

    def test_deutsches_excel_im_alten_zeichensatz(self):
        d = self.o / "mensch.csv"
        d.write_bytes('abschnitt;frage;text;codes;notiz\r\nT1-001;Wie wär\'s?;Schön – „gut“;"k01; K02";für später\r\nT1-002;;Übrigens;;\r\n'.encode("cp1252"))
        self.assertEqual(lies_codierung(d, ["T1-001", "T1-002"], CODEBUCH), {"T1-001": {"K01", "K02"}, "T1-002": set()})

    def test_codebuch_im_alten_zeichensatz_behaelt_umlaute(self):
        d = self.o / "buch.csv"
        d.write_bytes("code;name;definition\r\nK01;Gefühl;Ängste und „Größe“ – alles\r\n".encode("cp1252"))
        self.assertEqual(lies_codebuch(d)["K01"].definition, "Ängste und „Größe“ – alles")

    def test_unbekannter_code_bleibt_ein_fehler(self):
        d = self.o / "mensch.csv"
        d.write_text("abschnitt;codes\nT1-001;K1\n", encoding="utf-8")
        with self.assertRaisesRegex(Eingabefehler, "unbekannte Codes"):
            lies_codierung(d, ["T1-001"], CODEBUCH)

    def test_dateiname_mit_zahl_wird_kein_datum(self):
        d = self.o / "3.txt"
        d.write_text("I: Wie geht es?\nB: - ähm, gut.", encoding="utf-8")
        t = lies_transkript(d)
        self.assertEqual([a.id for a in t.abschnitte], ["T3-001"])
        schreibe_vorlage(self.o / "blatt.csv", [t])
        with (self.o / "blatt.csv").open(encoding="utf-8-sig", newline="") as f:
            self.assertEqual(next(csv.DictReader(f, delimiter=";"))["text"], "'- ähm, gut.")      # sonst zeigt Excel #NAME?
        self.assertEqual(t.abschnitte[0].text, "- ähm, gut.")                                      # die KI bekommt das Original

    def test_alter_windows_text(self):
        d = self.o / "P1.txt"
        d.write_bytes("I: Wie war's?\r\nB: Schön und gut.\r\nI: Ja?\r\nB: Größtenteils.".encode("cp1252"))
        with self.assertRaisesRegex(Eingabefehler, "umwandeln"):
            lies_transkript(d)
        u = wandle_um(d)
        self.assertEqual(u.absaetze[3], "B: Größtenteils.")
        self.assertTrue(any("alter Windows-Text" in h for h in u.hinweise))

    def test_datei_noch_in_excel_offen(self):
        (self.o / "P1.txt").write_text("I: Eins?\nB: Ja.", encoding="utf-8")
        fehler = io.StringIO()
        with mock.patch("interviewcodierung.__main__.schreibe_vorlage", side_effect=PermissionError(13, "gesperrt", "blatt.csv")), contextlib.redirect_stderr(fehler):
            self.assertEqual(main(["vorlage", "--transkripte", str(self.o / "P1.txt"), "--ausgabe", str(self.o / "blatt.csv")]), 2)
        self.assertIn("noch in Excel", fehler.getvalue())


if __name__ == "__main__":
    unittest.main()
