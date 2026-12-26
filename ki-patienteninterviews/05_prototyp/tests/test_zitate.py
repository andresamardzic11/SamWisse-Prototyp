import unittest

from interviewcodierung.zitate import pruefe_zitat
from tests.hilfe import transkript

T = transkript("I: Hatten Sie damals vor der Operation Angst?\n"
               "B: Nein, ich habe keine Angst gehabt. Die Tabletten waren in Maßen verträglich,\naber mir war oft schwindelig (lacht).\n"
               "I: Und heute?\n"
               "B: Heute gehe ich wieder jeden Morgen um den See spazieren.")
A, B = T.abschnitte


def klasse(zitat, abschnitt=A):
    return pruefe_zitat(zitat, abschnitt, T).klasse


class Zitatklassen(unittest.TestCase):
    def test_woertlich_mit_position(self):
        p = pruefe_zitat("ich habe keine Angst gehabt", A, T)
        self.assertEqual(p.klasse, "woertlich")
        self.assertEqual(T.text[p.start:p.ende], "ich habe keine Angst gehabt")

    def test_verneinung_wird_nicht_uebersehen(self):
        # "eine Angst gehabt" steckt als Zeichenfolge in "keine Angst gehabt", bedeutet aber das Gegenteil
        self.assertIn("eine Angst gehabt", A.text)
        self.assertNotIn(klasse("eine Angst gehabt"), ("woertlich", "schreibweise"))
        self.assertEqual(klasse("ich habe Angst gehabt"), "veraendert")

    def test_ss_und_sz_sind_verschieden(self):
        self.assertEqual(klasse("Die Tabletten waren in Maßen verträglich"), "woertlich")
        self.assertEqual(klasse("Die Tabletten waren in Massen verträglich"), "veraendert")

    def test_reine_umlautfehler_werden_gekennzeichnet(self):
        for falsch in ("Die Tabletten waren in Maßen vertraglich", "Die Tabletten waren in Maßen vertröglich", "Die Tabletten wären in Maßen verträglich"):
            p = pruefe_zitat(falsch, A, T)
            self.assertEqual((p.klasse, p.fundstelle), ("veraendert", "nur Umlaute falsch"), falsch)
        self.assertEqual(pruefe_zitat("Die Tabletten woren in Maßen verträglich", A, T).fundstelle, "")      # kein Umlaut beteiligt

    def test_nur_schreibweise(self):
        self.assertEqual(klasse("„Ich habe keine Angst gehabt“"), "schreibweise")
        self.assertEqual(klasse("in Maßen verträglich, aber mir war oft schwindelig"), "schreibweise")   # Zeilenumbruch
        self.assertEqual(klasse("... ich habe keine Angst gehabt ..."), "schreibweise")

    def test_gekuerzt_nur_in_richtiger_reihenfolge(self):
        self.assertEqual(klasse("Die Tabletten […] aber mir war oft schwindelig"), "gekuerzt")
        self.assertEqual(klasse("Die Tabletten ... aber mir war oft schwindelig"), "gekuerzt")
        self.assertNotEqual(klasse("mir war oft schwindelig […] Die Tabletten waren"), "gekuerzt")

    def test_falsche_stelle(self):
        p = pruefe_zitat("wieder jeden Morgen um den See", A, T)
        self.assertEqual((p.klasse, p.fundstelle), ("falsche_stelle", B.id))
        p = pruefe_zitat("Hatten Sie damals vor der Operation Angst?", A, T)
        self.assertEqual((p.klasse, p.fundstelle), ("falsche_stelle", "Interviewfrage"))

    def test_veraendert_und_erfunden(self):
        self.assertEqual(klasse("aber mir war wirklich oft schwindelig"), "veraendert")
        self.assertEqual(klasse("Das Krankenhaus hat mich im Stich gelassen."), "nicht_gefunden")

    def test_leer(self):
        for leer in ("", "   ", None, "…", "„“"):
            self.assertEqual(klasse(leer), "kein_zitat")

    def test_kurze_zitate_werden_markiert(self):
        self.assertTrue(pruefe_zitat("schwindelig", A, T).kurz)
        self.assertFalse(pruefe_zitat("mir war oft schwindelig", A, T).kurz)

    def test_kurzes_zitat_aus_anderem_abschnitt_gilt_als_nicht_gefunden(self):
        self.assertEqual(klasse("See spazieren"), "nicht_gefunden")

    def test_jeder_satz_der_beispiele_ist_woertlich(self):
        from interviewcodierung.daten import SATZENDE, lies_transkripte
        from tests.hilfe import BEISPIELE
        for t in lies_transkripte([BEISPIELE]):
            for a in t.abschnitte:
                for satz in SATZENDE.split(a.text):
                    self.assertEqual(pruefe_zitat(satz, a, t).klasse, "woertlich", satz)


if __name__ == "__main__":
    unittest.main()
