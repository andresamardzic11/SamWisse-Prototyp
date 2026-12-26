import contextlib
import io
import json
import re
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from interviewcodierung.__main__ import main
from interviewcodierung.bericht import schreibe
from interviewcodierung.codieren import antwortschema, baue_anfrage, codiere, lies_antwort, prompt_kennung
from interviewcodierung.daten import lies_codebuch, lies_transkripte
from interviewcodierung.modelle import FehlerPlatzhalter, MitZwischenstand, Modellfehler, OllamaModell, StichwortPlatzhalter, erzeuge_modell
from tests.hilfe import BEISPIELE, CODEBUCH, transkript

T = transkript("I: Wie war das?\nB: Ich hatte Angst. Dann kam eine Tablette.")


class Antworten(unittest.TestCase):
    def test_normale_antwort(self):
        self.assertEqual(lies_antwort('{"codes":[{"code":"K01","zitat":"x"}]}', CODEBUCH), ([("K01", "x")], [], None))

    def test_leere_liste_ist_gueltig(self):
        self.assertEqual(lies_antwort('{"codes": []}', CODEBUCH), ([], [], None))

    def test_text_um_das_json(self):
        for roh in ('```json\n{"codes":[{"code":"K01","zitat":"x"}]}\n```', 'Gern! {"codes":[{"code":"K01","zitat":"x"}]} Bitte.'):
            self.assertEqual(lies_antwort(roh, CODEBUCH)[0], [("K01", "x")])

    def test_unbrauchbare_antworten_werden_gemeldet(self):
        for roh in ("keine Ahnung", "", '{"codes": "K01"}', "[1,2]", '{"codes":["K01"]}'):
            self.assertIsNotNone(lies_antwort(roh, CODEBUCH)[2], roh)

    def test_erfundene_und_doppelte_codes(self):
        roh = '{"codes":[{"code":"K99","zitat":"a"},{"code":"K01","zitat":"b"},{"code":"K01","zitat":"c"},{"code":"K02"}]}'
        self.assertEqual(lies_antwort(roh, CODEBUCH), ([("K01", "b"), ("K01", "c"), ("K02", "")], ["K99"], None))
        self.assertEqual(lies_antwort('{"codes":[{"code":"K01","zitat":"b"},{"code":"K01","zitat":"b"}]}', CODEBUCH)[0], [("K01", "b")])

    def test_mehrere_zitate_je_code_werden_alle_geprueft(self):
        class Modell:
            name, ist_ki = "m", False

            def antworte(self, anfrage):
                return '{"codes":[{"code":"K01","zitat":"Ich hatte Angst."},{"code":"K01","zitat":"Ich war beim Mond."}]}'
        lauf = codiere([T], CODEBUCH, Modell())
        self.assertEqual((lauf.codezahl, [c.pruefung.klasse for c in lauf.codierungen]), (1, ["woertlich", "nicht_gefunden"]))
        with tempfile.TemporaryDirectory() as d:
            text = schreibe(d, [T], CODEBUCH, [lauf]).read_text(encoding="utf-8")
        self.assertIn("Vergebene Codes: 1, Zitate: 2", text)
        self.assertIn("1-mal hat das Modell einen Code im selben Abschnitt mit einem weiteren Zitat belegt", text)
        self.assertIn("Nicht wörtlich: 1 von 2", text)


class Anfragen(unittest.TestCase):
    def test_enthaelt_abschnitt_frage_und_codebuch(self):
        a = baue_anfrage(CODEBUCH, T.abschnitte[0])
        for teil in (T.abschnitte[0].text, "Wie war das?", "erste Definition", "K02"):
            self.assertIn(teil, a.nutzer)
        self.assertEqual(antwortschema(CODEBUCH)["properties"]["codes"]["items"]["properties"]["code"]["enum"], ["K01", "K02"])

    def test_kennung_aendert_sich_mit_dem_codebuch(self):
        self.assertNotEqual(prompt_kennung(CODEBUCH), prompt_kennung({"K01": CODEBUCH["K01"]}))


class Platzhalter(unittest.TestCase):
    def test_findet_stichworte_und_zitiert_woertlich(self):
        lauf = codiere([T], CODEBUCH, StichwortPlatzhalter())
        self.assertEqual({c.code: c.pruefung.klasse for c in lauf.codierungen}, {"K01": "woertlich", "K02": "woertlich"})
        self.assertFalse(lauf.ist_ki)

    def test_alle_eingebauten_zitatfehler_werden_erkannt(self):
        transkripte, codebuch, modell = lies_transkripte([BEISPIELE]), lies_codebuch(BEISPIELE / "KUENSTLICH_codebuch.csv"), FehlerPlatzhalter()
        klassen = {(c.abschnitt, c.code): c.pruefung.klasse for c in codiere(transkripte, codebuch, modell).codierungen}
        self.assertGreaterEqual(len(modell.eingebaut), 10)
        self.assertEqual({art for *_, art in modell.eingebaut}, set(FehlerPlatzhalter.ARTEN))
        for abschnitt, code, art in modell.eingebaut:
            self.assertEqual(klassen.pop((abschnitt, code)), art)
        self.assertEqual(set(klassen.values()), {"woertlich"})      # kein Fehlalarm

    def test_unbekanntes_modell(self):
        with self.assertRaises(Modellfehler):
            erzeuge_modell("chatgpt")


class Zwischenstand(unittest.TestCase):
    class Zaehler(StichwortPlatzhalter):
        name, ist_ki = "zaehler", True

        def __init__(self, abbruch_nach=None):
            self.n, self.abbruch_nach = 0, abbruch_nach

        def antworte(self, anfrage):
            if self.abbruch_nach is not None and self.n >= self.abbruch_nach:
                raise Modellfehler("Strom weg")
            self.n += 1
            return super().antworte(anfrage)

    def test_abgebrochener_lauf_wird_fortgesetzt(self):
        transkripte, codebuch = lies_transkripte([BEISPIELE]), lies_codebuch(BEISPIELE / "KUENSTLICH_codebuch.csv")
        with tempfile.TemporaryDirectory() as d:
            datei = Path(d) / "neu" / "zwischenstand.jsonl"
            with self.assertRaises(Modellfehler):
                codiere(transkripte, codebuch, MitZwischenstand(self.Zaehler(abbruch_nach=10), datei))
            with datei.open("a", encoding="utf-8") as f:
                f.write('{"anfrage": "halb')                      # abgeschnittene Zeile
            zaehler = self.Zaehler()
            fortsetzung = MitZwischenstand(zaehler, datei)
            lauf = codiere(transkripte, codebuch, fortsetzung)
            self.assertEqual((fortsetzung.uebernommen, zaehler.n), (10, 17))
            self.assertEqual(lauf.als_mengen(), codiere(transkripte, codebuch, StichwortPlatzhalter()).als_mengen())
            self.assertEqual(len(lauf.rohantworten), 27)

    def test_anderer_startwert_oder_anderes_codebuch_wird_neu_gefragt(self):
        with tempfile.TemporaryDirectory() as d:
            datei, zaehler = Path(d) / "z.jsonl", self.Zaehler()
            for codebuch, startwert in ((CODEBUCH, 1), (CODEBUCH, 1), (CODEBUCH, 2), ({"K01": CODEBUCH["K01"]}, 1)):
                codiere([T], codebuch, MitZwischenstand(zaehler, datei), startwert=startwert)
            self.assertEqual(zaehler.n, 3)


class _Nachbau(BaseHTTPRequestHandler):
    """Ahmt die Antwort von Ollama nach. Kein echtes Sprachmodell."""
    empfangen: list = []
    antwort: object = None
    status = 200
    auskunft: dict = {}          # Antworten auf /api/tags und /api/version

    def do_GET(self):
        self._sende(_Nachbau.auskunft.get(self.path, {}))

    def do_POST(self):
        _Nachbau.empfangen.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
        self._sende(_Nachbau.antwort)

    def _sende(self, inhalt):
        daten = json.dumps(inhalt).encode()
        self.send_response(_Nachbau.status)
        self.send_header("Content-Length", str(len(daten)))
        self.end_headers()
        self.wfile.write(daten)

    def log_message(self, *a):
        pass


class Ollama(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(("127.0.0.1", 0), _Nachbau)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.modell = OllamaModell("testmodell", adresse=f"http://127.0.0.1:{self.server.server_port}", zeitlimit=5)
        _Nachbau.empfangen, _Nachbau.status, _Nachbau.auskunft = [], 200, {}

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def test_steckbrief_steht_im_ergebnis_und_modell_denkt_nicht_laut(self):
        details = {"parameter_size": "3.2B", "quantization_level": "Q4_K_M"}
        _Nachbau.auskunft = {"/api/tags": {"models": [{"name": "anderes:latest", "digest": "f" * 64}, {"name": "testmodell:latest", "digest": "abc123" * 10, "details": details}]},
                             "/api/version": {"version": "9.9"}}
        _Nachbau.antwort = {"message": {"content": '{"codes": []}'}}
        with tempfile.TemporaryDirectory() as d:
            lauf = codiere([T], CODEBUCH, MitZwischenstand(self.modell, Path(d) / "z.jsonl"))
            text = schreibe(d, [T], CODEBUCH, [lauf]).read_text(encoding="utf-8")
        self.assertEqual(lauf.steckbrief, {"pruefsumme": "abc123abc123abc1", "groesse": "3.2B", "komprimierung": "Q4_K_M", "ollama": "9.9", "temperatur": 0.0, "kontext": 4096,
                                           "antwortlaenge": 1000})
        self.assertIn("Prüfsumme `abc123abc123abc1`, 3.2B Parameter, Komprimierung Q4_K_M, Ollama 9.9", text)
        self.assertIs(_Nachbau.empfangen[0][1]["think"], False)

    def test_hoechstlaenge_und_keine_zeichencodes(self):
        _Nachbau.antwort = {"message": {"content": '{"codes": [{"code": "K01", "zitat": "Ich hatte'}, "done_reason": "length"}
        lauf = codiere([T], CODEBUCH, self.modell)
        self.assertEqual(lauf.ungueltig, [(T.abschnitte[0].id, "Antwort bricht mittendrin ab")])
        gesendet = _Nachbau.empfangen[0][1]
        self.assertEqual(gesendet["options"]["num_predict"], 1000)
        liste = gesendet["format"]["properties"]["codes"]
        self.assertEqual(liste["maxItems"], len(CODEBUCH))
        muster = liste["items"]["properties"]["zitat"]["pattern"]
        for gut in ("Ich wurde überwiesen – „sofort“, 100 %.", "\\u00fcberwiesen", "Haus\\u00E4rztin", "\\u201eJa\\u201c \\u2013 gut\\u2026", 'Sie sagte \\"ja\\".'):
            self.assertTrue(re.search(muster, gut), gut)
        for schlecht in ("\\u246bberwiesen", "\\u00e5", 'mit " Zeichen', "zwei\nZeilen", "zwei\\nZeilen"):
            self.assertIsNone(re.search(muster, schlecht), schlecht)

    def test_modell_das_nur_nachdenkt(self):
        _Nachbau.antwort = {"message": {"content": "", "thinking": "Okay, the user wants"}, "done_reason": "length"}
        with self.assertRaisesRegex(Modellfehler, "Fassung ohne Denkmodus"):
            codiere([T], CODEBUCH, self.modell)

    def test_temperatur(self):
        _Nachbau.antwort = {"message": {"content": '{"codes": []}'}}
        for wert in ("0", "0,7"):
            with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(["codieren", "--transkripte", str(BEISPIELE), "--codebuch", str(BEISPIELE / "KUENSTLICH_codebuch.csv"), "--modell",
                                       "ollama:testmodell", "--adresse", self.modell.adresse, "--laeufe", "2", "--temperatur", wert, "--ausgabe", d]), 0)
        self.assertEqual({a["options"]["temperature"] for _, a in _Nachbau.empfangen}, {0.0, 0.7})
        with contextlib.redirect_stderr(io.StringIO()) as fehler, self.assertRaises(SystemExit):
            main(["codieren", "--transkripte", "x", "--codebuch", "y", "--ausgabe", "z", "--temperatur", "heiß"])
        self.assertIn("Zahl von 0 bis 2", fehler.getvalue())

    def test_hinweis_zur_stabilitaet(self):
        lauf = codiere([T], CODEBUCH, StichwortPlatzhalter())
        lauf.ist_ki = True
        for temperatur, erwartet in ((0.0, True), (0.7, False)):
            lauf.steckbrief = {"temperatur": temperatur}
            with tempfile.TemporaryDirectory() as d:
                text = schreibe(d, [T], CODEBUCH, [lauf, lauf], stabil=1.0).read_text(encoding="utf-8")      # auch ohne Vergleich mit Menschen
            self.assertIn("mit sich selbst über 2 Durchläufe (Kappa): 1,00", text)
            self.assertEqual("Bei Temperatur 0 sind Wiederholungen fast immer gleich" in text, erwartet)

    def test_zu_langes_codebuch_wird_gemeldet(self):
        _Nachbau.antwort = {"message": {"content": '{"codes": []}'}, "prompt_eval_count": 3200}
        with self.assertRaisesRegex(Modellfehler, "3200 Token.*--kontext"):
            codiere([T], CODEBUCH, self.modell)
        self.assertEqual(codiere([T], CODEBUCH, OllamaModell("x", adresse=self.modell.adresse, kontext=8192)).ungueltig, [])

    def test_ohne_steckbrief_laeuft_es_trotzdem(self):
        _Nachbau.antwort = {"message": {"content": '{"codes": []}'}}
        self.assertEqual(codiere([T], CODEBUCH, self.modell).steckbrief, {})

    def test_anfrage_und_antwort(self):
        inhalt = '{"codes":[{"code":"K01","zitat":"Ich hatte Angst."},{"code":"K02","zitat":"Dann gab es Tropfen."}]}'
        _Nachbau.antwort = {"message": {"role": "assistant", "content": inhalt}, "done": True}
        lauf = codiere([T], CODEBUCH, self.modell, startwert=7)
        self.assertEqual([c.pruefung.klasse for c in lauf.codierungen][0], "woertlich")
        self.assertNotIn([c.pruefung.klasse for c in lauf.codierungen][1], ("woertlich", "schreibweise"))
        pfad, gesendet = _Nachbau.empfangen[0]
        self.assertEqual(pfad, "/api/chat")
        self.assertEqual((gesendet["model"], gesendet["stream"], gesendet["options"]["temperature"], gesendet["options"]["seed"]), ("testmodell", False, 0.0, 7))
        self.assertEqual(gesendet["format"], antwortschema(CODEBUCH))

    def test_fehlermeldungen(self):
        _Nachbau.antwort, _Nachbau.status = {"error": "nicht gefunden"}, 404
        with self.assertRaisesRegex(Modellfehler, "404"):
            codiere([T], CODEBUCH, self.modell)
        for meldung, erwartet in (("request (1066 tokens) exceeds the available context size", "--kontext erhöhen"), ("out of memory", "Fehler 400.*out of memory")):
            _Nachbau.antwort, _Nachbau.status = {"error": meldung}, 400
            with self.assertRaisesRegex(Modellfehler, erwartet):
                codiere([T], CODEBUCH, self.modell)
        _Nachbau.antwort, _Nachbau.status = {"unerwartet": 1}, 200
        with self.assertRaisesRegex(Modellfehler, "unerwartet"):
            codiere([T], CODEBUCH, self.modell)
        with self.assertRaisesRegex(Modellfehler, "nicht erreichbar"):
            codiere([T], CODEBUCH, OllamaModell("x", adresse="http://127.0.0.1:9", zeitlimit=2))

    def test_fremde_rechner_sind_gesperrt(self):
        for adresse in ("https://api.example.com", "http://192.168.0.5:11434", "http://127.0.0.1.example.com"):
            with self.assertRaisesRegex(Modellfehler, "nicht dein eigener Rechner"):
                OllamaModell("x", adresse=adresse)
        self.assertTrue(OllamaModell("x", adresse="http://gpu.hochschule.example", server_erlaubt=True))


class Bedienung(unittest.TestCase):
    def rufe(self, *a):
        aus, fehler = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(aus), contextlib.redirect_stderr(fehler):
            return main(list(a)), aus.getvalue(), fehler.getvalue()

    def test_demo_mit_warnhinweis(self):
        with tempfile.TemporaryDirectory() as d:
            code, aus, _ = self.rufe("demo", "--ausgabe", d)
            self.assertEqual(code, 0)
            self.assertIn("künstliche Beispieltexte", aus)
            for unter in ("platzhalter", "platzhalter_mit_fehlern"):
                bericht = (Path(d) / unter / "bericht.md").read_text(encoding="utf-8")
                self.assertIn("KEIN FORSCHUNGSERGEBNIS", bericht)
                self.assertIn("KEINE KI VERWENDET", bericht)
                self.assertIn("nicht entscheidbar", bericht)
                self.assertTrue(json.loads((Path(d) / unter / "ergebnis.json").read_text(encoding="utf-8"))["kuenstliche_daten"])
                self.assertTrue((Path(d) / unter / "codierungen.csv").exists())
            fehlerbericht = (Path(d) / "platzhalter_mit_fehlern" / "bericht.md").read_text(encoding="utf-8")
            self.assertRegex(fehlerbericht, r"Nicht wörtlich: 13 von 28 \(46,4 %\)\.\*\* 95-%-Bereich: \d+,\d % bis \d+,\d %\. Bei nur 3 Interviews")
            self.assertNotIn("Bei nur 3 Interviews ist dieser Bereich", (Path(d) / "platzhalter" / "bericht.md").read_text(encoding="utf-8"))      # keine Fehler, kein Bereich

    def test_vorlage_ueberschreibt_nichts(self):
        with tempfile.TemporaryDirectory() as d:
            ziel = str(Path(d) / "blatt.csv")
            self.assertEqual(self.rufe("vorlage", "--transkripte", str(BEISPIELE), "--ausgabe", ziel)[0], 0)
            code, _, fehler = self.rufe("vorlage", "--transkripte", str(BEISPIELE), "--ausgabe", ziel)
            self.assertEqual(code, 2)
            self.assertIn("nicht überschrieben", fehler)

    def test_verstaendliche_fehler(self):
        buch = str(BEISPIELE / "KUENSTLICH_codebuch.csv")
        with tempfile.TemporaryDirectory() as d:
            for a, text in ((["--mensch1", "x.csv"], "beide Dateien"), (["--modell", "gpt"], "Unbekanntes Modell"), (["--laeufe", "0"], "mindestens 1"),
                            (["--modell", "ollama:x", "--adresse", "https://example.com"], "nicht dein eigener Rechner")):
                code, _, fehler = self.rufe("codieren", "--transkripte", str(BEISPIELE), "--codebuch", buch, "--ausgabe", d, *a)
                self.assertEqual(code, 2)
                self.assertIn(text, fehler)


if __name__ == "__main__":
    unittest.main()
