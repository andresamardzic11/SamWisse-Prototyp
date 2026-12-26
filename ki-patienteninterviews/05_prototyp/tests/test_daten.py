import unittest

from interviewcodierung.daten import Eingabefehler, lies_codebuch, lies_codierung, lies_transkript, lies_transkripte, schreibe_vorlage, teile_in_saetze
from tests.hilfe import BEISPIELE, CODEBUCH, datei, transkript


class Transkripte(unittest.TestCase):
    def test_positionen_zeigen_auf_den_originaltext(self):
        for t in lies_transkripte([BEISPIELE]):
            for a in t.abschnitte:
                self.assertEqual(t.text[a.start:a.ende], a.text)

    def test_beispiele_sind_als_kuenstlich_erkannt(self):
        self.assertTrue(all(t.kuenstlich for t in lies_transkripte([BEISPIELE])))
        self.assertFalse(transkript("I: Frage?\nB: Antwort.").kuenstlich)

    def test_frage_wird_zugeordnet_und_nicht_codiert(self):
        t = transkript("I: Wie geht es?\nB: Gut.\nI: Und sonst?\nB: Auch.")
        self.assertEqual([(a.frage, a.text) for a in t.abschnitte], [("Wie geht es?", "Gut."), ("Und sonst?", "Auch.")])

    def test_folgezeilen_gehoeren_zum_beitrag(self):
        t = transkript("I: Frage?\nB: Erste Zeile\nzweite Zeile.\n\nI: Ende?")
        self.assertEqual(t.abschnitte[0].text, "Erste Zeile\nzweite Zeile.")

    def test_lange_beitraege_werden_am_satzende_geteilt(self):
        satz = "Das ist ein Satz mit genau neun Wörtern hier. "
        t = transkript("I: Frage?\nB: " + satz * 10, max_woerter=30)
        self.assertGreater(len(t.abschnitte), 1)
        self.assertTrue(all(len(a.text.split()) <= 30 and a.text.endswith(".") for a in t.abschnitte))
        self.assertEqual(" ".join(a.text for a in t.abschnitte).split(), (satz * 10).split())

    def test_einzelner_ueberlanger_satz_bleibt_ganz(self):
        t = transkript("I: Frage?\nB: " + "wort " * 200, max_woerter=50)
        self.assertEqual(len(t.abschnitte), 1)

    def test_nummerierte_kuerzel(self):
        self.assertEqual(transkript("I: Frage?\nP-07: Antwort.").abschnitte[0].text, "Antwort.")

    def test_eingerueckte_zeilen_und_zeitmarken(self):
        t = transkript("\tI: Frage eins?\n   B: Antwort eins.\n[00:01:23] I: Frage zwei?\n00:01:30 B: Antwort zwei.\n#00:02:01-5# B: Antwort drei.")
        self.assertEqual([(a.frage, a.text) for a in t.abschnitte],
                         [("Frage eins?", "Antwort eins."), ("Frage zwei?", "Antwort zwei."), ("Frage zwei?", "Antwort drei.")])
        self.assertTrue(all(t.text[a.start:a.ende] == a.text for a in t.abschnitte))

    def test_doppelpunkt_im_satz_ist_kein_sprecher(self):
        t = transkript("I: Frage?\nB: Er hat gesagt: nichts.\nund dann war es so: vorbei.")
        self.assertEqual(len(t.abschnitte), 1)

    def test_unbekannte_sprecher_sind_ein_fehler(self):
        for zeile in ("A: Zwischenruf", "Ehefrau: Zwischenruf", "Frau C.: Zwischenruf"):
            with self.assertRaisesRegex(Eingabefehler, "unbekannte Sprecherkürzel"):
                transkript(f"I: Frage?\nB: Antwort.\n{zeile}")

    def test_windows_zeilenenden(self):
        pfad = datei("")
        pfad.write_bytes("I: Frage?\r\nB: Müde.\r\n".encode("utf-8-sig"))
        self.assertEqual(lies_transkript(pfad).abschnitte[0].text, "Müde.")

    def test_leeres_transkript(self):
        with self.assertRaises(Eingabefehler):
            transkript("I: Nur eine Frage?")


class Codebuch(unittest.TestCase):
    def test_beispiel(self):
        c = lies_codebuch(BEISPIELE / "KUENSTLICH_codebuch.csv")
        self.assertEqual(len(c), 10)
        self.assertIn("angst", c["K09"].stichworte)

    def test_entwurf_aus_dem_studienplan_ist_lesbar(self):
        self.assertEqual(len(lies_codebuch(BEISPIELE.parent.parent / "04_studienplan" / "codebuch_entwurf.csv")), 10)

    def test_doppelter_code_und_fehlende_definition(self):
        for inhalt in ("code;name;definition\nK1;A;x\nK1;B;y", "code;name;definition\nK1;A;"):
            with self.assertRaises(Eingabefehler):
                lies_codebuch(datei(inhalt, "c.csv"))


class Codierblatt(unittest.TestCase):
    def test_leeres_feld_heisst_kein_code(self):
        c = lies_codierung(datei("abschnitt;codes\nA;K01, K02\nB;", "m.csv"), ["A", "B"], CODEBUCH)
        self.assertEqual(c, {"A": {"K01", "K02"}, "B": set()})

    def test_vergessene_zeile_ist_ein_fehler(self):
        with self.assertRaisesRegex(Eingabefehler, "fehlen"):
            lies_codierung(datei("abschnitt;codes\nA;K01", "m.csv"), ["A", "B"], CODEBUCH)

    def test_tippfehler_im_code_ist_ein_fehler(self):
        with self.assertRaisesRegex(Eingabefehler, "unbekannte Codes"):
            lies_codierung(datei("abschnitt;codes\nA;K99", "m.csv"), ["A"], CODEBUCH)

    def test_vorlage_laesst_sich_wieder_einlesen(self):
        t = lies_transkripte([BEISPIELE])
        pfad = datei("", "v.csv")
        self.assertEqual(schreibe_vorlage(pfad, t), 27)
        einheiten = [a.id for x in t for a in x.abschnitte]
        self.assertEqual(lies_codierung(pfad, einheiten, CODEBUCH), {e: set() for e in einheiten})


class Saetze(unittest.TestCase):
    def test_abkuerzungen_beenden_keinen_satz(self):
        text = "Der Dr. Müller kam am 3. Mai. Ich nehme z. B. Tabletten, ca. 2 Stück! Gut? Ja … Das war 2019. Dann kam die Reha."
        self.assertEqual([text[a:b] for a, b in teile_in_saetze(text)],
                         ["Der Dr. Müller kam am 3. Mai.", "Ich nehme z. B. Tabletten, ca. 2 Stück!", "Gut?", "Ja …", "Das war 2019.", "Dann kam die Reha."])

    def test_nichts_geht_verloren(self):
        for text in ("", "Ohne Punkt", "Eins.  Zwei.\nDrei"):
            self.assertEqual("".join(text[a:b] for a, b in teile_in_saetze(text)).replace(" ", ""), text.replace(" ", "").replace("\n", ""))


if __name__ == "__main__":
    unittest.main()
