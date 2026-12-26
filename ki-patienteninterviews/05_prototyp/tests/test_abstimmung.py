"""Vergleich der beiden Menschen und Konsens-Vorlage. Alle Daten sind künstlich."""
import contextlib
import csv
import io
import tempfile
import unittest
from pathlib import Path

from interviewcodierung.__main__ import main
from interviewcodierung.abstimmung import schreibe_abstimmung, vergleiche_menschen
from interviewcodierung.daten import Eingabefehler, lies_codebuch, lies_codierung, lies_transkripte
from tests.hilfe import BEISPIELE, CODEBUCH, transkript

BUCH = BEISPIELE / "KUENSTLICH_codebuch.csv"
MENSCHEN = [BEISPIELE / f"KUENSTLICH_mensch{n}.csv" for n in "12"]


class Rechnung(unittest.TestCase):
    def test_von_hand_gerechnet(self):
        # 4 Abschnitte x 2 Codes = 8 Entscheidungen. Paare: 2x ja/ja, 1x ja/nein, 5x nein/nein -> 16 Werte, davon 5 ja.
        m1 = {"a": {"X"}, "b": {"X", "Y"}, "c": set(), "d": set()}
        m2 = {"a": {"X"}, "b": {"Y"}, "c": set(), "d": set()}
        v = vergleiche_menschen(m1, m2, ["X", "Y"], mindesthaeufigkeit=1)
        self.assertAlmostEqual(v["alpha"], 1 - 2 / (2 * 5 * 11 / 15))
        self.assertEqual(v["verschieden"], ["b"])
        self.assertEqual((v["je_code"]["X"]["person1"], v["je_code"]["X"]["person2"], v["je_code"]["X"]["beide"]), (2, 1, 1))

    def test_startbedingung(self):
        t = transkript("I: Eins?\nB: Ja, eins.\nI: Zwei?\nB: Ja, zwei.")
        a, b = (x.id for x in t.abschnitte)
        for m2, erwartet in (({a: {"K01"}, b: set()}, ", erfüllt)"), ({a: set(), b: {"K01"}}, ", nicht erfüllt)")):
            with tempfile.TemporaryDirectory() as d:
                pfad, _ = schreibe_abstimmung(d, [t], CODEBUCH, {a: {"K01"}, b: set()}, m2)
                self.assertIn(erwartet, pfad.read_text(encoding="utf-8"))

    def test_gleich_heisst_eins(self):
        m = {"a": {"X"}, "b": set()}
        self.assertAlmostEqual(vergleiche_menschen(m, m, ["X"])["alpha"], 1)


class Befehl(unittest.TestCase):
    def setUp(self):
        self.o = Path(tempfile.mkdtemp())
        self.aufruf = ["abstimmen", "--transkripte", str(BEISPIELE), "--codebuch", str(BUCH), "--mensch1", str(MENSCHEN[0]), "--mensch2", str(MENSCHEN[1]),
                       "--ausgabe", str(self.o)]
        with contextlib.redirect_stdout(io.StringIO()) as aus:
            self.assertEqual(main(self.aufruf), 0)
        self.ausgabe = aus.getvalue()
        self.codebuch = lies_codebuch(BUCH)
        self.einheiten = [a.id for t in lies_transkripte([BEISPIELE]) for a in t.abschnitte]

    def test_bericht(self):
        text = (self.o / "bericht.md").read_text(encoding="utf-8")
        for teil in ("KEIN FORSCHUNGSERGEBNIS", "Startbedingung: mindestens 0,67", "Unterschiedlich codiert"):
            self.assertIn(teil, text)
        self.assertIn("Krippendorffs Alpha der beiden Menschen", self.ausgabe)

    def test_offene_stellen_muessen_geklaert_werden(self):
        vorlage = self.o / "konsens_vorlage.csv"
        m1, m2 = (lies_codierung(d, self.einheiten, self.codebuch) for d in MENSCHEN)
        with vorlage.open(encoding="utf-8-sig", newline="") as f:
            zeilen = list(csv.DictReader(f, delimiter=";"))
        self.assertEqual({z["abschnitt"] for z in zeilen if z["codes"] == "?"}, {e for e in self.einheiten if m1[e] != m2[e]})
        with self.assertRaisesRegex(Eingabefehler, "noch offen"):
            lies_codierung(vorlage, self.einheiten, self.codebuch)
        for z in zeilen:
            z["codes"] = z["person1"] if z["codes"] == "?" else z["codes"]      # alles zugunsten von Person 1 entschieden
        with vorlage.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, list(zeilen[0]), delimiter=";")
            w.writeheader()
            w.writerows(zeilen)
        self.assertEqual(lies_codierung(vorlage, self.einheiten, self.codebuch), m1)

    def test_vorlage_wird_nicht_ueberschrieben(self):
        with contextlib.redirect_stderr(io.StringIO()) as fehler:
            self.assertEqual(main(self.aufruf), 2)
        self.assertIn("nicht überschrieben", fehler.getvalue())


if __name__ == "__main__":
    unittest.main()
