"""Alle Dateien in diesen Tests werden hier künstlich erzeugt."""
import contextlib
import io
import shutil
import tempfile
import textwrap
import unittest
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from interviewcodierung.__main__ import main
from interviewcodierung.daten import Eingabefehler, lies_transkript
from interviewcodierung.umwandeln import rtf_text, wandle_alle_um, wandle_um
from tests.hilfe import BEISPIELE

try:
    import pypdf  # noqa: F401
    PDF_LESER = True
except ImportError:
    PDF_LESER = shutil.which("pdftotext") is not None


def ordner() -> Path:
    return Path(tempfile.mkdtemp())


def docx(pfad: Path, koerper: str) -> Path:
    w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    with zipfile.ZipFile(pfad, "w") as z:
        z.writestr("word/document.xml", f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{w}"><w:body>{koerper}</w:body></w:document>')
    return pfad


def absatz(*laeufe: str) -> str:
    return "<w:p>" + "".join(f'<w:r><w:t xml:space="preserve">{escape(t)}</w:t></w:r>' for t in laeufe) + "</w:p>"


def pdf(pfad: Path, seiten: list[list[str]]) -> Path:
    """Winziges PDF mit einer Textzeile je Listeneintrag."""
    objekte = [b"<< /Type /Catalog /Pages 2 0 R >>", b"", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
    kinder = []
    for zeilen in seiten:
        inhalt = b""
        for i, z in enumerate(zeilen):
            roh = z.encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
            inhalt += b"BT /F1 10 Tf 60 %d Td (" % (790 - 14 * i) + roh + b") Tj ET\n"
        objekte.append(b"<< /Length %d >>\nstream\n" % len(inhalt) + inhalt + b"endstream")
        objekte.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents %d 0 R /Resources << /Font << /F1 3 0 R >> >> >>" % len(objekte))
        kinder.append(b"%d 0 R" % len(objekte))
    objekte[1] = b"<< /Type /Pages /Count %d /Kids [" % len(kinder) + b" ".join(kinder) + b"] >>"
    aus, stellen = b"%PDF-1.4\n", []
    for nr, o in enumerate(objekte, 1):
        stellen.append(len(aus))
        aus += b"%d 0 obj\n" % nr + o + b"\nendobj\n"
    start = len(aus)
    aus += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objekte) + 1) + b"".join(b"%010d 00000 n \n" % s for s in stellen)
    aus += b"trailer << /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objekte) + 1, start)
    pfad.write_bytes(aus)
    return pfad


def rtf(text: str) -> str:
    """Schreibt Text so, wie Word es tut: Umlaute als Hexzahl, typografische Zeichen als Unicode mit Ersatzzeichen."""
    aus = ""
    for z in text:
        if z == "\n":
            aus += "\\par\n"
        elif z in "\\{}":
            aus += "\\" + z
        elif ord(z) < 128:
            aus += z
        elif ord(z) < 256:
            aus += f"\\'{ord(z):02x}"
        else:
            aus += f"\\u{ord(z)}?"
    return r"{\rtf1\ansi\ansicpg1252{\fonttbl{\f0 Arial;}}{\*\generator Test;}{\info{\title Geheimer Titel}}\pard\f0 " + aus + "}"


class Word(unittest.TestCase):
    def test_absaetze_und_zerlegte_laeufe(self):
        d = docx(ordner() / "a.docx", absatz("I: ", "Wie geht", " es?") + absatz("B: Mir ist schwindelig, aber es geht.") + "<w:p/>")
        self.assertEqual(wandle_um(d).absaetze, ["I: Wie geht es?", "B: Mir ist schwindelig, aber es geht."])

    def test_geloeschter_text_aus_der_nachverfolgung_bleibt_weg(self):
        d = docx(ordner() / "a.docx", absatz("I: Und?") + "<w:p><w:r><w:t>B: Gut.</w:t></w:r><w:del><w:r><w:delText> Klarname</w:delText></w:r></w:del></w:p>")
        self.assertEqual(wandle_um(d).absaetze[1], "B: Gut.")

    def test_transkript_als_tabelle(self):
        zelle = lambda t: f"<w:tc>{absatz(t)}</w:tc>"
        zeile = lambda *z: "<w:tr>" + "".join(map(zelle, z)) + "</w:tr>"
        d = docx(ordner() / "a.docx", "<w:tbl>" + zeile("1", "I", "Wie war das?") + zeile("2", "B:", "Ganz gut.") + "</w:tbl>")
        self.assertEqual(wandle_um(d).absaetze, ["I: Wie war das?", "B: Ganz gut."])

    def test_kaputte_datei(self):
        d = ordner() / "a.docx"
        d.write_text("kein Word")
        with self.assertRaisesRegex(Eingabefehler, "keine lesbare Word-Datei"):
            wandle_um(d)


class Rtf(unittest.TestCase):
    def test_umlaute_und_typografische_zeichen(self):
        text = "B: Übung – „größer“ … {so} \\ ß"
        self.assertEqual(rtf_text(rtf(text)), text)

    def test_metadaten_und_schriftnamen_erscheinen_nicht(self):
        t = rtf_text(rtf("B: Ja."))
        self.assertEqual(t, "B: Ja.")

    def test_mac_absatz_und_formatierung(self):
        self.assertEqual(rtf_text("{\\rtf1\\mac\\ansicpg10000 I: Und\\b  heute\\b0 ?\\\nB: Sch\\'9an.}"), "I: Und heute?\nB: Schön.")

    def test_emoji_aus_zwei_haelften(self):
        self.assertEqual(rtf_text(r"{\rtf1\uc0 B: \u-10179 \u-8704 }"), "B: 😀")


@unittest.skipUnless(PDF_LESER, "weder pdftotext noch pypdf vorhanden")
class Pdf(unittest.TestCase):
    def test_umbruch_silbentrennung_seitenzahl_und_kopfzeile(self):
        kopf = "Projekt Beispiel, Interview P-01"
        d = pdf(ordner() / "a.pdf", [[kopf, "I: Wie war die Unter-", "suchung?", "B: Die Herz-", "Kreislauf-Praxis war gut", "und ich war froh.", "1"],
                                     [kopf, "Ich hatte Angst.", "I: Und dann?", "B: Dann war Ruhe.", "Seite 2 von 3"],
                                     [kopf, "I: Danke.", "B: Gerne. Es war um 10", "Uhr.", "3"]])
        u = wandle_um(d)
        self.assertEqual(u.absaetze, ["I: Wie war die Untersuchung?", "B: Die Herz-Kreislauf-Praxis war gut und ich war froh. Ich hatte Angst.",
                                      "I: Und dann?", "B: Dann war Ruhe.", "I: Danke.", "B: Gerne. Es war um 10 Uhr."])
        self.assertEqual(u.aenderungen["Silbentrennungen aufgehoben"], 1)
        self.assertEqual(u.aenderungen["Kopfzeilen und Seitenzahlen entfernt"], 6)

    def test_doppelpunkt_am_zeilenanfang_ist_kein_neuer_beitrag(self):
        d = pdf(ordner() / "a.pdf", [["I: Eins?", "B: Ja.", "I: Zwei?", "B: Mir wurde gesagt, und zwar vom", "Kardiologen: alles in Ordnung.", "I: Drei?", "B: Nein."]])
        self.assertEqual(wandle_um(d).absaetze[3], "B: Mir wurde gesagt, und zwar vom Kardiologen: alles in Ordnung.")

    def test_zeilennummern_am_rand(self):
        text = ["I: Eins?", "B: Ja, das war um", "10 Uhr am Morgen.", "I: Zwei?", "B: Nein.", "I: Drei?", "B: Doch.", "I: Vier?", "B: Fünf", "20 Minuten lang.", "I: Gut.", "B: Ja."]
        erwartet = ["I: Eins?", "B: Ja, das war um 10 Uhr am Morgen.", "I: Zwei?", "B: Nein.", "I: Drei?", "B: Doch.", "I: Vier?", "B: Fünf 20 Minuten lang.", "I: Gut.", "B: Ja."]
        jede = [f"{i}  {z}" for i, z in enumerate(text, 1)]
        self.assertEqual(wandle_um(pdf(ordner() / "a.pdf", [jede])).absaetze, erwartet)
        self.assertEqual(wandle_um(pdf(ordner() / "b.pdf", [jede[:6], jede[6:]])).absaetze, erwartet)        # über zwei Seiten
        self.assertEqual(wandle_um(pdf(ordner() / "c.pdf", [text])).absaetze, erwartet)                      # ohne Nummern bleibt alles stehen
        lang = [z for i in range(10) for z in (f"I: Frage {i}?", "B: Antwort um", "10 Uhr.")]
        jede5 = [f"{i}  {z}" if i % 5 == 0 else f"    {z}" for i, z in enumerate(lang, 1)]
        u = wandle_um(pdf(ordner() / "d.pdf", [jede5]))
        self.assertEqual(u.absaetze, [z for i in range(10) for z in (f"I: Frage {i}?", "B: Antwort um 10 Uhr.")])

    @unittest.skipUnless(shutil.which("pdftotext"), "nur pdftotext erkennt Spalten")
    def test_tabelle_ohne_doppelpunkt(self):
        zeilen = [z for i in range(4) for z in (f"I       Frage {i}?", "B       Antwort, die in der", "        zweiten Zeile weitergeht.")]
        u = wandle_um(pdf(ordner() / "a.pdf", [zeilen]))
        self.assertEqual(u.absaetze[:2], ["I: Frage 0?", "B: Antwort, die in der zweiten Zeile weitergeht."])
        self.assertEqual((len(u.absaetze), u.aenderungen["Doppelpunkt nach dem Kürzel ergänzt"]), (8, 8))

    def test_zeitmarke_ueber_den_zeilenrand(self):
        d = pdf(ordner() / "a.pdf", [["I: Eins?", "B: Ja, das war so. #00:00:11-", "1#", "I: Zwei?", "B: Nein. #00:00:15-2#", "I: Drei?", "B: Gut."]])
        self.assertEqual(wandle_um(d).absaetze[1], "B: Ja, das war so.")

    def test_seltene_dritte_person_wird_gemeldet(self):
        zeilen = [z for i in range(15) for z in (f"I: Frage {i}?", "B: Antwort.")]
        zeilen.insert(6, "Ehefrau: Das stimmt so nicht.")
        u = wandle_um(pdf(ordner() / "a.pdf", [zeilen]))
        self.assertIn("„Ehefrau:“ (1×)", u.hinweise[0])
        self.assertIn("von Hand abtrennen", u.hinweise[0])

    def test_misslungene_trennung_wird_gemeldet(self):
        lang = textwrap.wrap("wort " * 900, 80)
        u = wandle_um(pdf(ordner() / "a.pdf", [["I: Frage?", "B: " + lang[0], *lang[1:55]], lang[55:]]))
        self.assertTrue(any("Nur 2 Redebeiträge" in h for h in u.hinweise))

    def test_scan_ohne_text(self):
        with self.assertRaisesRegex(Eingabefehler, "Texterkennung"):
            wandle_um(pdf(ordner() / "a.pdf", [[]]))


class Gemeinsam(unittest.TestCase):
    def test_zeitmarken_und_vorspann(self):
        d = ordner() / "a.txt"
        d.write_text("Interview mit P1\nDatum: 01.01.\nI: Wie war es? #00:00:05-1#\n[00:00:06] B: Gut. (lacht) Dann [00:00:09] war Ruhe. #00:00:12-0#\nI: Ach.\nB: Ja.",
                     encoding="utf-8")
        u = wandle_um(d)
        self.assertEqual(u.absaetze, ["# Interview mit P1", "# Datum: 01.01.", "I: Wie war es?", "B: Gut. (lacht) Dann [00:00:09] war Ruhe.", "I: Ach.", "B: Ja."])
        self.assertIn("mitten im Text", u.hinweise[0])

    def test_fremde_kuerzel_werden_gemeldet(self):
        d = ordner() / "a.txt"
        d.write_text("I: A?\nB: B.\nI: C?\nB: D.\nEhefrau: E.", encoding="utf-8")
        self.assertIn("„Ehefrau“", wandle_um(d).hinweise[0])

    def test_alle_formate_liefern_dieselben_abschnitte(self):
        o, original = ordner(), lies_transkript(BEISPIELE / "KUENSTLICH_T1.txt")
        beitraege = [z for z in original.text.splitlines() if z.strip()]
        self.assertGreater(len(beitraege), 10)
        docx(o / "T1.docx", "".join(map(absatz, beitraege)))
        (o / "T2.rtf").write_text(rtf("\n".join(beitraege)), encoding="ascii")
        if PDF_LESER:
            zeilen = [z for b in beitraege for z in textwrap.wrap(b, 70, break_on_hyphens=False)]
            pdf(o / "T3.pdf", [zeilen[i:i + 40] + [str(i // 40 + 1)] for i in range(0, len(zeilen), 40)])
        ziel = ordner() / "aus"
        for u in wandle_alle_um([o], ziel):
            t = lies_transkript(ziel / (Path(u.quelle).stem + ".txt"))
            self.assertEqual([a.text for a in t.abschnitte], [a.text for a in original.abschnitte], u.quelle)
            self.assertTrue(t.kuenstlich, u.quelle)           # der Warnhinweis bleibt erhalten

    def test_nichts_wird_ueberschrieben(self):
        o, ziel = ordner(), ordner()
        (o / "a.txt").write_text("I: A?\nB: B.", encoding="utf-8")
        wandle_alle_um([o], ziel)
        with self.assertRaisesRegex(Eingabefehler, "nicht überschrieben"):
            wandle_alle_um([o], ziel)

    def test_gleicher_name_und_fremdes_format(self):
        o = ordner()
        (o / "a.txt").write_text("I: A?\nB: B.", encoding="utf-8")
        (o / "a.rtf").write_text(rtf("I: A?\nB: B."), encoding="ascii")
        with self.assertRaisesRegex(Eingabefehler, "denselben Namen"):
            wandle_alle_um([o], ordner())
        with self.assertRaisesRegex(Eingabefehler, "nicht unterstützt"):
            wandle_um(o / "a.doc")

    def test_befehl_nennt_die_kuerzel(self):
        o, ziel = ordner(), ordner() / "neu"
        (o / "a.txt").write_text("Int: A?\nPat: B.\nInt: C?\nPat: D.", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()) as aus:
            self.assertEqual(main(["umwandeln", "--eingabe", str(o), "--ausgabe", str(ziel)]), 0)
        self.assertIn("Int (2), Pat (2)", aus.getvalue())
        self.assertTrue((ziel / "umwandlung_protokoll.md").exists())


if __name__ == "__main__":
    unittest.main()
