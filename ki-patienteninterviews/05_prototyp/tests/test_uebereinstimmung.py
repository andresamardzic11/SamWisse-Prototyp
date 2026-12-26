import random
import unittest

from interviewcodierung.uebereinstimmung import (alle_codes_zusammen, anteil_bereich, cohen_kappa, gegen_konsens, gwet_ac1, krippendorff_alpha, prozent, stabilitaet,
                                                 treffer_genauigkeit_f1, vergleiche, vierfelder)


class Kennzahlen(unittest.TestCase):
    def test_kappa_von_hand_gerechnet(self):
        # 50 Fälle: 20 beide ja, 5 nur A, 10 nur B, 15 beide nein -> po 0,7; pe 0,5; Kappa 0,4
        self.assertAlmostEqual(prozent((20, 5, 10, 15)), 0.7)
        self.assertAlmostEqual(cohen_kappa((20, 5, 10, 15)), 0.4)

    def test_ac1_von_hand_gerechnet(self):
        # mittlerer Ja-Anteil 0,55 -> pe 0,495 -> (0,7-0,495)/(1-0,495)
        self.assertAlmostEqual(gwet_ac1((20, 5, 10, 15)), 0.205 / 0.505)

    def test_seltene_codes_kappa_niedrig_ac1_hoch(self):
        v = (1, 4, 4, 91)
        self.assertGreater(prozent(v), 0.9)
        self.assertLess(cohen_kappa(v), 0.2)
        self.assertGreater(gwet_ac1(v), 0.85)

    def test_nicht_berechenbar(self):
        self.assertIsNone(cohen_kappa((0, 0, 0, 10)))
        self.assertIsNone(cohen_kappa((0, 0, 0, 0)))
        self.assertIsNone(krippendorff_alpha([[False, False]] * 5))
        self.assertEqual(treffer_genauigkeit_f1((0, 0, 0, 5)), (None, None, None))

    def test_treffer_und_genauigkeit(self):
        t, g, f = treffer_genauigkeit_f1((6, 2, 4, 88))
        self.assertAlmostEqual(t, 0.75)
        self.assertAlmostEqual(g, 0.6)
        self.assertAlmostEqual(f, 2 * 0.75 * 0.6 / (0.75 + 0.6))

    def test_alpha_lehrbuchbeispiel(self):
        # Bekanntes Beispiel von Krippendorff: 4 Codierende, 12 Einheiten, fehlende Werte; Alpha (nominal) = 0,743
        x = None
        a = [1, 2, 3, 3, 2, 1, 4, 1, 2, x, x, x]
        b = [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, x, 3]
        c = [x, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, x]
        d = [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, x]
        self.assertAlmostEqual(krippendorff_alpha([list(z) for z in zip(a, b, c, d)]), 0.743, places=3)

    def test_perfekt_und_symmetrisch(self):
        self.assertEqual(cohen_kappa((5, 0, 0, 5)), 1)
        self.assertAlmostEqual(krippendorff_alpha([[1, 1], [0, 0], [1, 1]]), 1)
        self.assertAlmostEqual(cohen_kappa((3, 1, 6, 9)), cohen_kappa((3, 6, 1, 9)))


def kuenstliche_codierung(n_interviews, fehler_mensch, fehler_modell, saat=3):
    z = random.Random(saat)
    gruppen, m1, m2, mo = {}, {}, {}, {}
    for i in range(n_interviews):
        for k in range(50):
            e = f"T{i}-{k}"
            gruppen[e] = f"T{i}"
            wahr = {c for c in "ABC" if z.random() < 0.3}
            def kopie(q, wahr=wahr):
                return {c for c in "ABC" if (c in wahr) != (z.random() < q)}
            m1[e], m2[e], mo[e] = kopie(fehler_mensch), kopie(fehler_mensch), kopie(fehler_modell)
    return m1, m2, mo, gruppen


class Gesamtvergleich(unittest.TestCase):
    def test_gleich_gutes_modell(self):
        v = vergleiche(*kuenstliche_codierung(14, 0.05, 0.05), list("ABC"), ziehungen=300)
        self.assertEqual(v.entscheidung, "ähnlich wie ein zweiter Mensch")
        self.assertLess(abs(v.unterschied), 0.06)
        self.assertTrue(v.bereich[0] <= v.unterschied <= v.bereich[1])

    def test_deutlich_schlechteres_modell(self):
        v = vergleiche(*kuenstliche_codierung(14, 0.03, 0.30), list("ABC"), ziehungen=300)
        self.assertEqual(v.entscheidung, "schwächer als ein zweiter Mensch")

    def test_wenige_interviews_keine_entscheidung(self):
        v = vergleiche(*kuenstliche_codierung(4, 0.03, 0.03), list("ABC"), ziehungen=200)
        self.assertEqual(v.entscheidung, "nicht entscheidbar")
        self.assertTrue(any("Nur 4 Interview" in h for h in v.hinweise))

    def test_reproduzierbar(self):
        d = kuenstliche_codierung(12, 0.05, 0.1)
        self.assertEqual(vergleiche(*d, list("ABC"), ziehungen=200).bereich, vergleiche(*d, list("ABC"), ziehungen=200).bereich)

    def test_seltene_codes_zaehlen_nicht_im_mittel(self):
        m1, m2, mo, g = kuenstliche_codierung(12, 0.05, 0.05)
        m1["T0-0"] = m1["T0-0"] | {"SELTEN"}
        v = vergleiche(m1, m2, mo, g, ["A", "B", "C", "SELTEN"], ziehungen=100)
        self.assertNotIn("SELTEN", v.haeufige)
        self.assertEqual(v.je_code["SELTEN"]["vorkommen"], 1)

    def test_nur_seltene_codes_fuehren_nicht_zum_absturz(self):
        v = vergleiche({"a": {"X"}}, {"a": set()}, {"a": set()}, {"a": "T1"}, ["X"], ziehungen=10)
        self.assertEqual(v.entscheidung, "nicht entscheidbar")
        self.assertIsNone(v.unterschied)

    def test_bereich_fuer_den_anteil_falscher_zitate(self):
        self.assertEqual(anteil_bereich([(5, 10)] * 12), (0.5, 0.5))                 # überall gleich viele Fehler
        self.assertEqual(anteil_bereich([(0, 10), (10, 10)]), (0.0, 1.0))            # alles bei einer Person
        self.assertIsNone(anteil_bereich([(3, 10)]))
        self.assertIsNone(anteil_bereich([(0, 0), (0, 0)]))
        verteilt = anteil_bereich([(2, 10)] * 6 + [(4, 10)] * 6)
        gehaeuft = anteil_bereich([(0, 10)] * 8 + [(9, 10)] * 4)                     # gleicher Anteil von 0,3, aber gehäuft
        self.assertTrue(verteilt[0] < 0.3 < verteilt[1])
        self.assertGreater(gehaeuft[1] - gehaeuft[0], 2 * (verteilt[1] - verteilt[0]))

    def test_tafel_konsens_stabilitaet(self):
        a, b = {"1": {"X"}, "2": set(), "3": {"X"}}, {"1": {"X"}, "2": {"X"}, "3": set()}
        self.assertEqual(vierfelder(a, b, "X", ["1", "2", "3"]), (1, 1, 1, 0))
        self.assertEqual(gegen_konsens(a, b, ["X"])["X"]["treffer"], 0.5)
        self.assertEqual(stabilitaet([a, a, a], ["X"]), 1)

    def test_gesamtwert_gegen_konsens(self):
        konsens = {"1": {"X", "Y"}, "2": {"X"}, "3": {"X"}, "4": set()}
        modell = {"1": {"X"}, "2": {"X", "Y"}, "3": set(), "4": {"Y"}}      # 2 gemeinsam, Konsens 4, Modell 4
        g = alle_codes_zusammen(gegen_konsens(konsens, modell, ["X", "Y"]))
        self.assertEqual((g["treffer"], g["genauigkeit"], g["f1"]), (0.5, 0.5, 0.5))
        self.assertIsNone(alle_codes_zusammen(gegen_konsens({"1": set()}, {"1": set()}, ["X"]))["f1"])


if __name__ == "__main__":
    unittest.main()
