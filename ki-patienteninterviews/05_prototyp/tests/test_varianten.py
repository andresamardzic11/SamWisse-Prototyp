"""Zitatarten, Fehlerklasse „aus dem Codebuch“ und Gegenüberstellung zweier Läufe. Alle Daten sind künstlich."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from interviewcodierung.__main__ import main
from interviewcodierung.codieren import Einstellung, antwortschema, baue_anfrage, codiere, lies_antwort, prompt_kennung
from interviewcodierung.daten import Code
from interviewcodierung.gegenueberstellung import vergleiche_laeufe
from interviewcodierung.modelle import FehlerPlatzhalter, Modellfehler, StichwortPlatzhalter
from interviewcodierung.zitate import pruefe_zitat
from tests.hilfe import BEISPIELE, CODEBUCH, transkript
from tests.test_uebereinstimmung import kuenstliche_codierung

T = transkript("I: Wie war das?\nB: Ich hatte Angst. Dann kam eine Tablette. Heute geht es mir gut.")
A = T.abschnitte[0]
MIT_BEISPIEL = {"K01": Code("K01", "Eins", "Gefühle bei der Untersuchung", beispiel="Beim Ultraschall halte ich immer die Luft an.")}
SATZ = Einstellung("satz")


class AusDemCodebuch(unittest.TestCase):
    def test_ankerbeispiel_als_angebliches_zitat(self):
        p = pruefe_zitat("Beim Ultraschall halte ich immer die Luft an.", A, T, MIT_BEISPIEL)
        self.assertEqual((p.klasse, p.fundstelle), ("aus_codebuch", "Codebuch K01"))

    def test_leicht_veraendertes_beispiel_und_definition(self):
        self.assertEqual(pruefe_zitat("Beim Ultraschall halte ich fast immer die Luft an.", A, T, MIT_BEISPIEL).klasse, "aus_codebuch")
        self.assertEqual(pruefe_zitat("Gefühle bei der Untersuchung", A, T, MIT_BEISPIEL).klasse, "aus_codebuch")

    def test_mischung_aus_name_und_beschreibung(self):
        # So ähnlich im Funktionstest: Das Modell setzt Codename, Definition und "Gehört dazu" zu einem "Zitat" zusammen
        buch = {"K04": Code("K04", "Bild der Hausarztpraxis", "Wie der Hausarzt wahrgenommen wird", dazu="Erste Anlaufstelle, Überblick, Kümmern")}
        p = pruefe_zitat("Facharztpraxis (K04): Wie der Hausarzt wahrgenommen wird. Gehört dazu: Erste Anlaufstelle, Überblick, Kümmern", A, T, buch)
        self.assertEqual((p.klasse, p.fundstelle), ("aus_codebuch", "Codebuch K04"))

    def test_steht_es_auch_im_abschnitt_ist_es_woertlich(self):
        t = transkript("I: Und?\nB: Beim Ultraschall halte ich immer die Luft an.")
        self.assertEqual(pruefe_zitat("Beim Ultraschall halte ich immer die Luft an.", t.abschnitte[0], t, MIT_BEISPIEL).klasse, "woertlich")

    def test_ohne_codebuch_wie_bisher(self):
        self.assertEqual(pruefe_zitat("Beim Ultraschall halte ich immer die Luft an.", A, T).klasse, "nicht_gefunden")


class Satznummern(unittest.TestCase):
    def test_anfrage_nummeriert_saetze(self):
        a = baue_anfrage(CODEBUCH, A, einstellung=SATZ)
        self.assertIn("[2] Dann kam eine Tablette.", a.nutzer)
        self.assertNotIn('"zitat"', a.nutzer)
        self.assertEqual(antwortschema(CODEBUCH, 3)["properties"]["codes"]["items"]["properties"]["satz"]["enum"], [1, 2, 3])

    def test_nummer_wird_zum_wortlaut(self):
        saetze = baue_anfrage(CODEBUCH, A, einstellung=SATZ).saetze
        self.assertEqual(lies_antwort('{"codes":[{"code":"K02","satz":2}]}', CODEBUCH, saetze)[0], [("K02", "Dann kam eine Tablette.")])
        for falsch in ("0", "9", '"2"', "null"):
            self.assertEqual(lies_antwort('{"codes":[{"code":"K02","satz":%s}]}' % falsch, CODEBUCH, saetze)[0], [("K02", "")])

    def test_zitate_sind_immer_woertlich(self):
        lauf = codiere([T], CODEBUCH, StichwortPlatzhalter(), einstellung=SATZ)
        self.assertEqual({c.code: (c.pruefung.klasse, c.zitat) for c in lauf.codierungen},
                         {"K01": ("woertlich", "Ich hatte Angst."), "K02": ("woertlich", "Dann kam eine Tablette.")})

    def test_beide_zitatarten_vergeben_dieselben_codes(self):
        frei, satz = (codiere([T], CODEBUCH, StichwortPlatzhalter(), einstellung=e).als_mengen() for e in (Einstellung(), SATZ))
        self.assertEqual(frei, satz)

    def test_fehlerplatzhalter_nur_mit_freien_zitaten(self):
        with self.assertRaises(Modellfehler):
            codiere([T], CODEBUCH, FehlerPlatzhalter(), einstellung=SATZ)

    def test_unbekannte_zitatart(self):
        with self.assertRaises(ValueError):
            Einstellung("irgendwie")


class OhneBeispiele(unittest.TestCase):
    def test_beispiel_fehlt_in_der_anfrage_und_kennung_aendert_sich(self):
        ohne = Einstellung(beispiele=False)
        self.assertIn("Luft an", baue_anfrage(MIT_BEISPIEL, A).nutzer)
        self.assertNotIn("Luft an", baue_anfrage(MIT_BEISPIEL, A, einstellung=ohne).nutzer)
        self.assertEqual(len({prompt_kennung(MIT_BEISPIEL, e) for e in (Einstellung(), ohne, SATZ, Einstellung("satz", False))}), 4)


class Gegenueberstellung(unittest.TestCase):
    def test_gleiche_laeufe_haben_keinen_unterschied(self):
        m1, m2, mo, _ = kuenstliche_codierung(12, 0.05, 0.05)
        v = vergleiche_laeufe(m1, m2, mo, mo, list("ABC"), ziehungen=200)
        self.assertEqual((v["unterschied"], v["bereich"]), (0, (0, 0)))

    def test_schlechterer_lauf_wird_erkannt(self):
        m1, m2, gut, _ = kuenstliche_codierung(12, 0.05, 0.05)
        schlecht = {e: (set("ABC") - c if i % 4 == 0 else c) for i, (e, c) in enumerate(gut.items())}
        v = vergleiche_laeufe(m1, m2, gut, schlecht, list("ABC"), ziehungen=500)
        self.assertLess(v["bereich"][1], 0)
        self.assertLess(v["kappa_b"], v["kappa_a"])
        self.assertAlmostEqual(v["unterschied"], v["kappa_b"] - v["kappa_a"])
        self.assertTrue(v["bereich"][0] < v["unterschied"] < v["bereich"][1])
        umgekehrt = vergleiche_laeufe(m1, m2, schlecht, gut, list("ABC"), ziehungen=500)
        self.assertAlmostEqual(umgekehrt["unterschied"], -v["unterschied"])

    def test_befehl_von_anfang_bis_ende(self):
        o = Path(tempfile.mkdtemp())
        m = [x for n in "12" for x in (f"--mensch{n}", str(BEISPIELE / f"KUENSTLICH_mensch{n}.csv"))]
        cb = ["--codebuch", str(BEISPIELE / "KUENSTLICH_codebuch.csv")]
        with contextlib.redirect_stdout(io.StringIO()) as aus:
            for art in ("frei", "satz"):
                self.assertEqual(main(["codieren", "--transkripte", str(BEISPIELE), *cb, *m, "--zitate", art, "--ausgabe", str(o / art)]), 0)
            self.assertEqual(main(["gegenueberstellen", "--a", str(o / "frei"), "--b", str(o / "satz"), *cb, *m, "--ausgabe", str(o / "g.md")]), 0)
        text = (o / "g.md").read_text(encoding="utf-8")
        self.assertIn("KEIN FORSCHUNGSERGEBNIS", text)
        self.assertIn("Unterschied im Kappa (B minus A): 0,00", text)
        self.assertIn("Satznummern", (o / "satz" / "bericht.md").read_text(encoding="utf-8"))
        self.assertEqual(json.loads((o / "satz" / "ergebnis.json").read_text(encoding="utf-8"))["laeufe"][0]["einstellung"], {"zitatart": "satz", "beispiele": True})

    def test_fehlender_lauf(self):
        with contextlib.redirect_stderr(io.StringIO()) as aus:
            self.assertEqual(main(["gegenueberstellen", "--a", "gibtsnicht", "--b", "auchnicht", "--codebuch", "x", "--mensch1", "x", "--mensch2", "x"]), 2)
        self.assertIn("fehlt ergebnis.json", aus.getvalue())


if __name__ == "__main__":
    unittest.main()
