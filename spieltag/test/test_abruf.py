"""Testfaelle fuer spieltag/abruf.py (Schritt S5: naechste Spiele auf den Mannschaftsseiten).

Laufen bei GitHub automatisch bei jeder Aenderung am Abruf (Ablauf "Spieltag testen"),
von Hand:  python3 -m unittest discover -s spieltag/test -v

Nur Standardbibliothek, es wird nichts bei fussball.de abgerufen:
  - test/roh/kalender-*.html und weiter-*.html sind echte Antworten von fussball.de, gespeichert mit
    Actions > Spieltag-Kalender holen > Run workflow > Haken "Original-Antworten speichern".
    Fehlen sie, werden diese Tests uebersprungen.
  - Alles andere (Zuordnung, Hallenturnier, Pause, Absage, Jahres- und Saisonwechsel, Fehler,
    Stoerung) wird mit kuenstlichen Antworten im Aufbau des Vereinsspielplans nachgestellt.
"""
import contextlib
import datetime as dt
import glob
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

HIER = os.path.dirname(os.path.abspath(__file__))
SPIELTAG = os.path.dirname(HIER)
sys.path.insert(0, SPIELTAG)
import abruf  # noqa: E402

with open(os.path.join(SPIELTAG, "..", "tabellen", "mannschaften.json"), encoding="utf-8") as f:
    LISTE = json.load(f)["mannschaften"]
with open(os.path.join(SPIELTAG, "mannschaften.json"), encoding="utf-8") as f:
    REGELN = json.load(f)
with open(os.path.join(SPIELTAG, "orte.json"), encoding="utf-8") as f:
    ORTE = json.load(f)["orte"]

TSV = abruf.VEREIN_ID
ID_1H = LISTE["1-herren"]["team_id"]
ID_2H = LISTE["2-herren"]["team_id"]
ID_C1 = LISTE["c1-jugend"]["team_id"]
ID_C1_HALLE = "02N731F97C000000VS5489B2VUET0P3R"  # Zusatzeintrag C-Junioren I (Halle), eigene Nummer
GEGNER = "00ES8GN7U4000043VV0AG08LVUPGND5I"
Z = abruf.ZEITZONE


# ---------------------------------------------------------------- kuenstliche Antworten

def verein(name, verein_id, team_id):
    return (f'<td class="column-club"><a href="https://www.fussball.de/mannschaft/x/-/saison/2627/team-id/{team_id}">'
            f'<div class="club-logo"><span data-responsive-image="//www.fussball.de/export.media/-/action/getLogo/format/3/id/{verein_id}"></span></div>'
            f'<div class="club-name">{name}</div></a></td>')


def spiel(datum, zeit, art, wettbewerb, heim, gast, info="", ort="Sportplatz, Am Esch, 26197 Großenkneten"):
    """Ein Spiel im Aufbau des Vereinsspielplans: Kopfzeile, Spielzeile, Ortszeile."""
    tag = dt.date.fromisoformat(datum).strftime("%d.%m.%Y")
    kopf = f'<tr class="row-headline"><td colspan="5">Samstag, {tag} - {zeit} | {art} | {wettbewerb}</td></tr>'
    score = (f'<td class="column-score"><a href="https://www.fussball.de/spiel/x/-/spiel/ABC{datum}">'
             f'<span class="info-text">{info}</span></a></td>')
    zeile = f'<tr class="odd">{verein(*heim)}<td class="column-colon">:</td>{verein(*gast)}{score}</tr>'
    return kopf + zeile + f'<tr class="row-venue"><td colspan="5">{ort}</td></tr>'


def seite(*spiele):
    return ('<table class="table"><thead><tr><th>Datum | Zeit</th></tr></thead><tbody>'
            + "".join(spiele) + "</tbody></table>")


HERREN_1 = ("TSV Grossenkneten", TSV, ID_1H)
HERREN_2 = ("TSV Grossenkneten II", TSV, ID_2H)
C1 = ("JSG Grossenkneten U15 I", TSV, ID_C1)
C1_HALLE = ("JSG Grossenkneten U15 I", TSV, ID_C1_HALLE)


def fremd(name="SV Gegner"):
    return (name, GEGNER, "02ZZZZZZZZ000000VS5489B2VUET0P3R")


class Holen:
    """Ersetzt den Abruf bei fussball.de: liefert je Zeitraum die passenden Spiele, zaehlt die Aufrufe."""

    def __init__(self, spiele, fehler_ab=None):
        self.spiele = spiele  # Liste (datum, html)
        self.aufrufe = []
        self.fehler_ab = fehler_ab

    def __call__(self, von, bis):
        self.aufrufe.append((von, bis))
        if self.fehler_ab is not None and len(self.aufrufe) > self.fehler_ab:
            raise RuntimeError("fussball.de nicht erreichbar")
        return [seite(*[h for d, h in self.spiele if von <= d <= bis])]


def termine(*spiele):
    gelesen = abruf.spiele_lesen(seite(*spiele))
    return abruf.termine_bauen(gelesen, REGELN["regeln"], REGELN.get("art_namen", {}), ORTE, set())


# ---------------------------------------------------------------- Tests

class Zuordnung(unittest.TestCase):
    def test_nummer_wird_mitgeschrieben(self):
        t = termine(spiel("2026-12-12", "14:00", "Herren", "Bezirksliga", HERREN_1, fremd()))
        self.assertEqual(t[0]["team_id"], ID_1H)
        self.assertEqual(t[0]["mannschaft"], "1. Herren")

    def test_jede_mannschaft_nur_ihre_spiele(self):
        jetzt = dt.datetime(2026, 12, 7, 10, 0, tzinfo=Z)
        k = termine(
            spiel("2026-12-12", "14:00", "Herren", "Bezirksliga", HERREN_1, fremd()),
            spiel("2026-12-13", "11:00", "Herren", "1. Kreisklasse", fremd("TuS Andere"), HERREN_2),
        )
        e = abruf.je_mannschaft_bauen(jetzt, "2027-01-10", k, {}, LISTE)
        self.assertEqual([t["datum"] for t in e["1-herren"]["termine"]], ["2026-12-12"])
        self.assertEqual([t["datum"] for t in e["2-herren"]["termine"]], ["2026-12-13"])
        self.assertEqual(e["3-herren"]["termine"], [])
        self.assertEqual(set(e), set(LISTE))

    def test_nummer_geht_vor_namen(self):
        """Saisonwechsel: fussball.de benennt um, die Nummer bleibt -> Spiel bleibt bei der richtigen Mannschaft."""
        jetzt = dt.datetime(2027, 8, 2, 10, 0, tzinfo=Z)
        umbenannt = ("JSG Grossenkneten U15", TSV, ID_C1)  # Regel wuerde nicht mehr auf "1. C" passen
        k = termine(spiel("2027-08-14", "11:00", "C-Junioren", "Kreisliga", umbenannt, fremd()))
        e = abruf.je_mannschaft_bauen(jetzt, "2027-09-05", k, {}, LISTE)
        self.assertEqual(len(e["c1-jugend"]["termine"]), 1)
        self.assertEqual(e["c2-jugend"]["termine"], [])

    def test_hallenturnier_ueber_namen(self):
        """Hallen-Zusatzeintrag hat eine eigene Nummer: Zuordnung ueber den Namen, als ein Turnier."""
        jetzt = dt.datetime(2026, 12, 7, 10, 0, tzinfo=Z)
        ort = "Halle, Sporthalle Gymnasium Wildeshausen, Humboldtstr. 3, 27793 Wildeshausen"
        k = termine(
            spiel("2026-12-12", "10:00", "C-Junioren", "Hallen-Kreisturnier", C1_HALLE, fremd("SV A"), ort=ort),
            spiel("2026-12-12", "10:30", "C-Junioren", "Hallen-Kreisturnier", fremd("SV B"), C1_HALLE, ort=ort),
        )
        e = abruf.je_mannschaft_bauen(jetzt, "2027-01-10", k, {}, LISTE)
        t = e["c1-jugend"]["termine"]
        self.assertEqual(len(t), 1)
        self.assertTrue(t[0]["turnier"])
        self.assertEqual(t[0]["spiele"], 2)
        self.assertEqual(t[0]["bis"], "10:30")
        self.assertEqual(e["c2-jugend"]["termine"], [])


class OhneTabelle(unittest.TestCase):
    """Ue32 hat keine Tabelle: Zuordnung nur ueber den Namen. F und G: Sammelliste je Altersklasse."""

    def liste(self):
        l = dict(LISTE)
        for k, n in REGELN["mannschaftsseiten"].items():
            if not k.startswith("_") and isinstance(n, str) and k not in l:
                l[k] = {"name": n, "team_id": ""}
        return l

    def test_namen_ohne_nummer(self):
        jetzt = dt.datetime(2026, 12, 7, 10, 0, tzinfo=Z)
        k = termine(
            spiel("2026-12-13", "10:00", "F-Junioren", "Hallenturnier", ("JSG Grossenkneten U8 II", TSV, "02UK7DR53C000000VS5489BRVS0D3BPJ"), fremd()),
            spiel("2026-12-13", "12:00", "F-Junioren", "Hallenturnier", ("JSG Grossenkneten U8 I", TSV, "02UK7DT85K000000VS5489BRVS0D3BPJ"), fremd()),
            spiel("2026-12-14", "19:00", "Herren Ü32", "Kreispokal", ("TSV Grossenkneten", TSV, "03127JIROC000000VS5489BRVV9R0K3A"), fremd()),
            spiel("2026-12-12", "14:00", "Herren", "Bezirksliga", HERREN_1, fremd()),
        )
        e = abruf.je_mannschaft_bauen(jetzt, "2027-01-10", k, {}, self.liste())
        a = abruf.altersklasse_bauen(jetzt, "2027-01-10", k, {}, self.art_liste())
        f = a["f-jugend"]["termine"]
        self.assertEqual([(t["zeit"], t["team"]) for t in f], [("10:00", "U8 II"), ("12:00", "U8 I")])
        self.assertEqual(a["f-jugend"]["teams"], ["U8 I", "U8 II"])  # Reihenfolge der Regeln, nicht der Uhrzeit
        self.assertEqual([t["datum"] for t in e["ue32"]["termine"]], ["2026-12-14"])
        self.assertEqual([t["datum"] for t in e["1-herren"]["termine"]], ["2026-12-12"])  # Ue32 nicht bei der 1. Herren
        self.assertEqual(a["g-jugend"]["termine"], [])
        self.assertEqual(a["g-jugend"]["teams"], [])

    def art_liste(self):
        return {k: v for k, v in REGELN["mannschaftsseiten"].items() if isinstance(v, dict)}

    def test_neue_mannschaft_ohne_regel_kommt_mit(self):
        """Naechste Saison eine U8 III oder U9 II: kommt ohne Aenderung in die Liste, mit eigenem Kuerzel."""
        jetzt = dt.datetime(2026, 12, 7, 10, 0, tzinfo=Z)
        neu = ("TSV Grossenkneten U8 III", TSV, "02ZZF000000000000S5489BRVS0D3BPJ")
        k = termine(
            spiel("2026-12-13", "10:00", "F-Junioren", "Kreisturnier", neu, fremd()),
            spiel("2026-12-13", "11:00", "E-Junioren", "Kreisturnier", ("TSV Grossenkneten U10", TSV, "02UGNGE22C000000VS5489BRVU8PIU17"), fremd()),
        )
        a = abruf.altersklasse_bauen(jetzt, "2027-01-10", k, {}, self.art_liste())
        self.assertEqual([t["team"] for t in a["f-jugend"]["termine"]], ["U8 III"])
        self.assertEqual(a["f-jugend"]["teams"], ["U8 III"])
        self.assertNotIn("mannschaft", a["f-jugend"]["termine"][0])

    def test_kurzname(self):
        self.assertEqual(abruf.kurzname("TSV Grossenkneten U9 I"), "U9 I")
        self.assertEqual(abruf.kurzname("JSG Großenkneten U 8 II"), "U8 II")
        self.assertEqual(abruf.kurzname("TSV Grossenkneten", "G-Jugend"), "G-Jugend")

    def test_alle_seiten_haben_ein_widget(self):
        with open(os.path.join(SPIELTAG, "..", "widgets.json"), encoding="utf-8") as f:
            w = json.load(f)["widgets"]
        for k in self.liste():
            self.assertIn(k + "-spiele", w)
        for k, v in self.art_liste().items():
            for name in v.get("widgets", {}).values():
                self.assertIn(name, w)


class OhneRegel(unittest.TestCase):
    """Eintraege ohne Regel: Meldung nur bei Meisterschaft, Mannschaftsseite nur bei eindeutiger Altersklasse."""

    def bauen(self, *spiele):
        unbekannt = set()
        t = abruf.termine_bauen(abruf.spiele_lesen(seite(*spiele)), REGELN["regeln"], REGELN.get("art_namen", {}), ORTE, unbekannt)
        return t, unbekannt

    def test_hallenturnier_still(self):
        c4 = ("JSG Grossenkneten IV", TSV, "0323MLNU9C000000VS5489BRVSFQFD2E")
        t, u = self.bauen(spiel("2026-12-13", "15:17", "C-Junioren", "Hallen-Kreisturnier", c4, fremd()))
        self.assertEqual(u, {"still: C-Junioren | JSG Grossenkneten IV"})
        self.assertEqual(t[0]["mannschaft"], REGELN["art_namen"]["C-Junioren"])

    def test_meisterschaft_wird_gemeldet(self):
        neu = ("JSG Grossenkneten IV", TSV, "0323MLNU9C000000VS5489BRVSFQFD2E")
        _, u = self.bauen(spiel("2027-03-06", "11:00", "C-Junioren", "C-Junioren 2. Kreisklasse", neu, fremd()))
        self.assertEqual(u, {"C-Junioren | JSG Grossenkneten IV"})

    def test_status_trennt_still_und_melden(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(abruf, "STATUS", os.path.join(tmp, "s.json")):
            abruf.status_schreiben(dt.datetime(2026, 12, 7, 6, 41, tzinfo=Z),
                                   unbekannt={"still: C-Junioren | X IV", "B-Junioren | Y"})
            with open(abruf.STATUS, encoding="utf-8") as f:
                st = json.load(f)
        self.assertEqual(st["unbekannt"], ["B-Junioren | Y"])
        self.assertEqual(st["ohne_zuordnung_still"], ["C-Junioren | X IV"])

    def liste(self):
        l = dict(LISTE)
        for k, n in REGELN["mannschaftsseiten"].items():
            if not k.startswith("_") and isinstance(n, str) and k not in l:
                l[k] = {"name": n, "team_id": ""}
        return l

    def test_eindeutige_altersklasse_auf_die_seite(self):
        """B-Jugend hat eine Seite: unbekannter Hallen-Eintrag kommt dorthin. C hat zwei: nur Startseite."""
        jetzt = dt.datetime(2026, 12, 7, 10, 0, tzinfo=Z)
        b_halle = ("JSG Grossenkneten U17 Halle", TSV, "02ZZB000000000000S5489BRVU8PIU17")
        c4 = ("JSG Grossenkneten IV", TSV, "0323MLNU9C000000VS5489BRVSFQFD2E")
        t, _ = self.bauen(
            spiel("2026-12-12", "10:00", "B-Junioren", "Hallen-Kreisturnier", b_halle, fremd()),
            spiel("2026-12-13", "15:17", "C-Junioren", "Hallen-Kreisturnier", c4, fremd()))
        e = abruf.je_mannschaft_bauen(jetzt, "2027-01-10", t, {}, self.liste(), REGELN["regeln"])
        self.assertEqual([x["datum"] for x in e["b-jugend"]["termine"]], ["2026-12-12"])
        self.assertEqual(e["c1-jugend"]["termine"], [])
        self.assertEqual(e["c2-jugend"]["termine"], [])


class Zeitraum(unittest.TestCase):
    def test_vergangene_tage_fallen_weg_heute_bleibt(self):
        jetzt = dt.datetime(2026, 12, 9, 20, 0, tzinfo=Z)
        k = termine(
            spiel("2026-12-08", "19:30", "Herren", "Bezirksliga", HERREN_1, fremd()),
            spiel("2026-12-09", "19:30", "Herren", "Bezirksliga", HERREN_1, fremd()),
        )
        e = abruf.je_mannschaft_bauen(jetzt, "2027-01-10", k, {}, LISTE)
        self.assertEqual([t["datum"] for t in e["1-herren"]["termine"]], ["2026-12-09"])

    def test_jahreswechsel_sortiert(self):
        jetzt = dt.datetime(2026, 12, 28, 10, 0, tzinfo=Z)
        k = termine(spiel("2027-01-02", "13:00", "Herren", "Testspiel", HERREN_1, fremd()))
        w = {"bis": "2027-04-19", "termine": termine(
            spiel("2027-02-14", "15:00", "Herren", "Bezirksliga", fremd(), HERREN_1),
            spiel("2027-01-31", "13:00", "Herren", "Bezirksliga", HERREN_1, fremd()))}
        e = abruf.je_mannschaft_bauen(jetzt, "2027-01-31", k, w, LISTE)
        self.assertEqual([t["datum"] for t in e["1-herren"]["termine"]], ["2027-01-02", "2027-02-14"])
        self.assertEqual(e["1-herren"]["bis"], "2027-04-19")

    def test_absage_im_kalender_zaehlt(self):
        """Innerhalb des Kalender-Zeitraums gilt der frische Stand, nicht der Tagesstand von morgens."""
        jetzt = dt.datetime(2026, 12, 12, 9, 0, tzinfo=Z)
        k = termine(spiel("2026-12-12", "14:00", "Herren", "Bezirksliga", HERREN_1, fremd(), info="Absetzung"))
        w = {"bis": "2027-04-03", "termine": termine(spiel("2026-12-12", "14:00", "Herren", "Bezirksliga", HERREN_1, fremd()))}
        e = abruf.je_mannschaft_bauen(jetzt, "2027-01-10", k, w, LISTE)
        self.assertEqual(len(e["1-herren"]["termine"]), 1)
        self.assertEqual(e["1-herren"]["termine"][0]["status"], "Abgesagt")

    def test_pause_ohne_spiele(self):
        jetzt = dt.datetime(2027, 6, 20, 10, 0, tzinfo=Z)
        e = abruf.je_mannschaft_bauen(jetzt, "2027-07-25", [], {"bis": "2027-10-10", "termine": []}, LISTE)
        self.assertEqual(e["1-herren"]["termine"], [])
        self.assertEqual(e["1-herren"]["bis"], "2027-10-10")
        self.assertEqual(e["1-herren"]["stand"], "2027-06-20")


class WeitereWochen(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = mock.patch.object(abruf, "WEITER", os.path.join(self.tmp.name, "_weiter.json"))
        self.p.start()

    def tearDown(self):
        self.p.stop()
        self.tmp.cleanup()

    def test_nur_einmal_am_tag(self):
        h = Holen([("2027-02-14", spiel("2027-02-14", "15:00", "Herren", "Bezirksliga", HERREN_1, fremd()))])
        jetzt = dt.datetime(2026, 12, 7, 7, 0, tzinfo=Z)
        w = abruf.weiter_holen(jetzt, "2027-01-11", REGELN, ORTE, set(), h)
        self.assertEqual(len(w["termine"]), 1)
        self.assertEqual(w["bis"], "2027-03-29")
        abruf.json_schreiben(abruf.WEITER, w)
        abruf.weiter_holen(jetzt.replace(hour=18), "2027-01-11", REGELN, ORTE, set(), h)
        self.assertEqual(len(h.aufrufe), 1)
        abruf.weiter_holen(jetzt + dt.timedelta(days=1), "2027-01-11", REGELN, ORTE, set(), h)
        self.assertEqual(len(h.aufrufe), 2)

    def test_fehler_alter_stand_bleibt_und_neuer_versuch(self):
        h = Holen([("2027-02-14", spiel("2027-02-14", "15:00", "Herren", "Bezirksliga", HERREN_1, fremd()))], fehler_ab=1)
        jetzt = dt.datetime(2026, 12, 7, 7, 0, tzinfo=Z)
        abruf.json_schreiben(abruf.WEITER, abruf.weiter_holen(jetzt, "2027-01-11", REGELN, ORTE, set(), h))
        with contextlib.redirect_stdout(io.StringIO()):
            w = abruf.weiter_holen(jetzt + dt.timedelta(days=1), "2027-01-11", REGELN, ORTE, set(), h)
        self.assertIn("fehler", w)
        self.assertEqual(len(w["termine"]), 1)  # alter Stand bleibt
        abruf.json_schreiben(abruf.WEITER, w)
        h.fehler_ab = None
        w = abruf.weiter_holen((jetzt + dt.timedelta(days=1)).replace(hour=12), "2027-01-11", REGELN, ORTE, set(), h)
        self.assertNotIn("fehler", w)
        self.assertEqual(len(h.aufrufe), 3)


class Stoerung(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = mock.patch.object(abruf, "STATUS", os.path.join(self.tmp.name, "status.json"))
        self.p.start()

    def tearDown(self):
        self.p.stop()
        self.tmp.cleanup()

    def lesen(self):
        with open(abruf.STATUS, encoding="utf-8") as f:
            return json.load(f)

    def test_erst_beim_zweiten_fehlversuch_werktags(self):
        abruf.status_schreiben(dt.datetime(2026, 12, 8, 6, 41, tzinfo=Z), fehler="kaputt")
        self.assertFalse(self.lesen()["stoerung"])
        abruf.status_schreiben(dt.datetime(2026, 12, 8, 11, 41, tzinfo=Z), fehler="kaputt")
        self.assertTrue(self.lesen()["stoerung"])
        abruf.status_schreiben(dt.datetime(2026, 12, 8, 17, 41, tzinfo=Z))
        self.assertFalse(self.lesen()["stoerung"])

    def test_wochenende_zwei_stunden_reichen_nicht(self):
        abruf.status_schreiben(dt.datetime(2026, 12, 12, 6, 41, tzinfo=Z), fehler="kaputt")
        abruf.status_schreiben(dt.datetime(2026, 12, 12, 8, 41, tzinfo=Z), fehler="kaputt")
        self.assertFalse(self.lesen()["stoerung"])
        abruf.status_schreiben(dt.datetime(2026, 12, 12, 10, 41, tzinfo=Z), fehler="kaputt")
        self.assertTrue(self.lesen()["stoerung"])


class GanzerLauf(unittest.TestCase):
    """main() in einem leeren Ordner: Startseite und Mannschaftsseiten werden geschrieben."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        tab = os.path.join(t, "tabellen_mannschaften.json")
        with open(tab, "w", encoding="utf-8") as f:
            json.dump({"mannschaften": LISTE}, f)
        self.patches = [mock.patch.object(abruf, k, os.path.join(t, v)) for k, v in
                        [("SPIELE", "spiele.json"), ("STATUS", "status.json"), ("JE", "je"),
                         ("WEITER", "je/_weiter.json"), ("LOGOS", "logos")]]
        self.patches.append(mock.patch.object(abruf, "TABELLEN_LISTE", tab))
        self.patches.append(mock.patch.object(abruf, "logos_holen", lambda termine: set()))
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def lauf(self, jetzt, holen):
        with contextlib.redirect_stdout(io.StringIO()):
            abruf.main(jetzt, holen)

    def lesen(self, name):
        with open(os.path.join(self.tmp.name, name), encoding="utf-8") as f:
            return json.load(f)

    def test_winterpause(self):
        """Im Dezember liegt das naechste Spiel der 1. Herren Ende Januar, weit hinter dem Kalender."""
        h = Holen([
            ("2026-12-12", spiel("2026-12-12", "13:00", "C-Junioren", "Hallen-Kreisturnier", C1_HALLE, fremd())),
            ("2027-01-31", spiel("2027-01-31", "13:00", "Herren", "Bezirksliga", HERREN_1, fremd())),
        ])
        self.lauf(dt.datetime(2026, 12, 7, 6, 41, tzinfo=Z), h)
        self.assertEqual(len(h.aufrufe), 2)  # Kalender und weitere Wochen
        start = self.lesen("spiele.json")
        self.assertEqual(set(start), {"von", "bis", "termine"})
        self.assertEqual(len(start["termine"]), 1)  # Startseite: nur ihr Zeitraum
        herren = self.lesen("je/1-herren.json")
        self.assertEqual([t["datum"] for t in herren["termine"]], ["2027-01-31"])
        self.assertTrue(self.lesen("je/c1-jugend.json")["termine"][0]["turnier"])
        self.assertEqual(self.lesen("je/3-herren.json")["termine"], [])
        self.assertEqual(self.lesen("je/g-jugend.json")["termine"], [])  # Sammelliste bekommt auch eine Datei
        self.lauf(dt.datetime(2026, 12, 7, 11, 41, tzinfo=Z), h)
        self.assertEqual(len(h.aufrufe), 3)  # weitere Wochen nur einmal am Tag
        self.assertFalse(self.lesen("status.json")["stoerung"])

    def test_abruf_kaputt_alles_bleibt_stehen(self):
        h = Holen([("2026-12-12", spiel("2026-12-12", "14:00", "Herren", "Bezirksliga", HERREN_1, fremd()))])
        self.lauf(dt.datetime(2026, 12, 7, 6, 41, tzinfo=Z), h)
        vorher = self.lesen("je/1-herren.json")
        h.fehler_ab = 0
        self.lauf(dt.datetime(2026, 12, 8, 6, 41, tzinfo=Z), h)
        self.lauf(dt.datetime(2026, 12, 8, 11, 41, tzinfo=Z), h)
        self.assertEqual(self.lesen("je/1-herren.json"), vorher)
        st = self.lesen("status.json")
        self.assertTrue(st["stoerung"])
        self.assertEqual(st["letzter_erfolg"], "2026-12-07")

    def test_abgemeldete_mannschaft_verschwindet(self):
        h = Holen([])
        os.makedirs(os.path.join(self.tmp.name, "je"))
        with open(os.path.join(self.tmp.name, "je", "alt-mannschaft.json"), "w") as f:
            f.write("{}")
        self.lauf(dt.datetime(2026, 12, 7, 6, 41, tzinfo=Z), h)
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "je", "alt-mannschaft.json")))
        self.assertTrue(os.path.exists(os.path.join(self.tmp.name, "je", "_weiter.json")))


ROH = sorted(glob.glob(os.path.join(HIER, "roh", "*.html")))


@unittest.skipUnless(ROH, "keine echten Antworten gespeichert")
class EchteAntworten(unittest.TestCase):
    def test_echte_seiten_werden_gelesen(self):
        for pfad in ROH:
            with open(pfad, encoding="utf-8") as f:
                html = f.read()
            if "<table" not in html:
                continue  # leere Seite (z. B. Pause) ist erlaubt
            spiele = abruf.spiele_lesen(html)
            unbekannt = set()
            t = abruf.termine_bauen(spiele, REGELN["regeln"], REGELN.get("art_namen", {}), ORTE, unbekannt)
            with self.subTest(datei=os.path.basename(pfad)):
                self.assertTrue(spiele)
                self.assertTrue(t, "kein Spiel unserem Verein zugeordnet")
                for x in t:
                    self.assertRegex(x["datum"], r"^\d{4}-\d{2}-\d{2}$")
                    self.assertRegex(x["team_id"], r"^[0-9A-Z]{20,}$")
                    self.assertTrue(x["gegner"])


class EigeneGegeneinander(unittest.TestCase):
    """Zwei eigene Mannschaften im selben Turnier: ihr Spiel gegeneinander zaehlt bei beiden (Stefan 26.12.2026)."""
    U8_1 = ("TSV Grossenkneten U8 I", TSV, "02UK7DT85K000000VS5489BRVS0D3BPJ")
    U8_2 = ("TSV Grossenkneten U8 II", TSV, "02UK7DR53C000000VS5489BRVS0D3BPJ")

    def karten(self, wettbewerb="Kreisturnier"):
        spiele = [(1, "10:01", self.U8_2, mannschaft(1)), (2, "10:10", self.U8_1, mannschaft(1)),
                  (3, "12:34", self.U8_2, self.U8_1)]
        return termine(*[tspiel(nr, z, h, g, wettbewerb=wettbewerb).replace("D-Junioren", "F-Junioren")
                         for nr, z, h, g in spiele])

    def test_turnierspiel_zaehlt_bei_beiden(self):
        k = {t["mannschaft"]: t for t in self.karten()}
        self.assertEqual(sorted(k), ["F-Jugend U8 I", "F-Jugend U8 II"])
        for name, anderer, von in (("F-Jugend U8 I", self.U8_2, "10:10"), ("F-Jugend U8 II", self.U8_1, "10:01")):
            self.assertEqual((k[name]["spiele"], k[name]["zeit"], k[name]["bis"]), (2, von, "12:34"))
            eigene = [g["name"] for g in k[name]["gegner"] if g["team"] == anderer[2]]
            self.assertEqual(eigene, ["F-Jugend " + anderer[0].split(" ", 2)[2]])

    def test_einzelspiel_bleibt_eine_karte(self):
        k = self.karten("Kreisfreundschaftsspiele")
        self.assertEqual(len(k), 3)


if __name__ == "__main__":
    unittest.main()


# ---------------------------------------------------------------- Turnierzeiten (Stefan 12.12.2026)

HALLE = "Halle, Huntlosen, Sporthalle Marschkamp, Marschkamp 1, 26197 Großenkneten"
D2 = ("JSG Grossenkneten U13 2", TSV, "0323MMKUD0000000VS5489BRVSFQFD2E")


def mannschaft(nr):
    return (f"SV Team {nr}", GEGNER, f"02TEAM{nr}0000000VS5489B2VUET0P3R")


def tspiel(nr, zeit, heim, gast, wettbewerb="Hallen-Kreisturnier", ort=HALLE, datum="2026-12-12"):
    """Ein Turnierspiel mit eigener Spielnummer (eigener Link), wie im Spielplan einer Mannschaft."""
    h = spiel(datum, zeit, "D-Junioren", wettbewerb, heim, gast, ort=ort)
    return h.replace(f"/spiel/ABC{datum}", f"/spiel/T{nr:03d}")


# Turnier mit 4 Mannschaften (wir + 3 Gegner), 6 Spiele, 14 Minuten Takt ab 10:00
TURNIER = [
    (1, "10:00", mannschaft(1), mannschaft(2)),
    (2, "10:14", D2, mannschaft(3)),
    (3, "10:28", mannschaft(1), D2),
    (4, "10:42", mannschaft(2), mannschaft(3)),
    (5, "10:56", D2, mannschaft(2)),
    (6, "11:10", mannschaft(3), mannschaft(1)),
]


class TeamHolen:
    """Ersetzt den Mannschaftsspielplan bei fussball.de: je Mannschaft ihre Spiele des Tages."""

    def __init__(self, spiele, fehler=False, leer=False):
        self.spiele, self.fehler, self.leer, self.aufrufe = spiele, fehler, leer, []

    def __call__(self, team, datum):
        self.aufrufe.append((team, datum))
        if self.fehler:
            raise RuntimeError("fussball.de nicht erreichbar")
        if self.leer:
            return ""
        return seite(*[tspiel(nr, z, h, g) for nr, z, h, g in self.spiele if team in (h[2], g[2])])


def unsere(spiele):
    return termine(*[tspiel(nr, z, h, g) for nr, z, h, g in spiele if D2 in (h, g)])


class Turnierzeiten(unittest.TestCase):
    jetzt = dt.datetime(2026, 12, 12, 8, 0, tzinfo=Z)

    def test_ganzes_turnier_statt_unserer_spiele(self):
        k = unsere(TURNIER)
        self.assertEqual((k[0]["zeit"], k[0]["bis"]), ("10:14", "10:56"))  # nur unsere Spiele
        holen = TeamHolen(TURNIER)
        abruf.turnierzeiten_ergaenzen([k], self.jetzt, holen, merker={})
        self.assertEqual((k[0]["turnier_von"], k[0]["turnier_bis"]), ("10:00", "11:10"))
        self.assertEqual(len(holen.aufrufe), 3)  # je Gegner ein Abruf
        self.assertEqual((k[0]["zeit"], k[0]["bis"]), ("10:14", "10:56"))  # unsere Zeiten bleiben

    def test_merker_spart_abrufe(self):
        k = unsere(TURNIER)
        holen = TeamHolen(TURNIER)
        merker = abruf.turnierzeiten_ergaenzen([k], self.jetzt, holen, merker={})
        k2 = unsere(TURNIER)
        holen2 = TeamHolen(TURNIER)
        abruf.turnierzeiten_ergaenzen([k2], self.jetzt + dt.timedelta(hours=2), holen2, merker=merker)
        self.assertEqual(holen2.aufrufe, [])
        self.assertEqual(k2[0]["turnier_von"], "10:00")
        abruf.turnierzeiten_ergaenzen([k2], self.jetzt + dt.timedelta(hours=9), holen2, merker=merker)
        self.assertEqual(len(holen2.aufrufe), 3)  # nach 8 Stunden neu geholt

    def test_fehler_bleibt_bei_unseren_zeiten(self):
        k = unsere(TURNIER)
        abruf.turnierzeiten_ergaenzen([k], self.jetzt, TeamHolen(TURNIER, fehler=True), merker={})
        self.assertNotIn("turnier_von", k[0])
        k = unsere(TURNIER)
        abruf.turnierzeiten_ergaenzen([k], self.jetzt, TeamHolen(TURNIER, leer=True), merker={})
        self.assertNotIn("turnier_von", k[0])

    def test_anderes_turnier_am_selben_tag_zaehlt_nicht(self):
        andere = TURNIER + [(7, "18:00", mannschaft(1), mannschaft(9))]
        k = unsere(TURNIER)

        def holen(team, datum):
            teile = [tspiel(nr, z, h, g, wettbewerb="Hallen-Kreisturnier" if nr < 7 else "Freundschaftsturnier")
                     for nr, z, h, g in andere if team in (h[2], g[2])]
            return seite(*teile)
        abruf.turnierzeiten_ergaenzen([k], self.jetzt, holen, merker={})
        self.assertEqual(k[0]["turnier_bis"], "11:10")

    def test_spielplan_ohne_wettbewerb_zaehlt_ueber_tag_und_halle(self):
        """Im Spielplan einer Mannschaft steht der Wettbewerb bei fussball.de oft nicht (leer)."""
        k = unsere(TURNIER)

        def holen(team, datum):
            teile = [tspiel(nr, z, h, g, wettbewerb="") for nr, z, h, g in TURNIER if team in (h[2], g[2])]
            teile.append(tspiel(99, "17:00", mannschaft(1), mannschaft(8), wettbewerb="", ort="Sportplatz, Woanders"))
            return seite(*teile).replace(" | D-Junioren | </td>", " | D-Junioren</td>")
        abruf.turnierzeiten_ergaenzen([k], self.jetzt, holen, merker={})
        self.assertEqual((k[0]["turnier_von"], k[0]["turnier_bis"]), ("10:00", "11:10"))

    def test_ohne_halle_zaehlt_der_tag(self):
        """Kinderturniere weit voraus: noch keine Halle eingetragen, kein Wettbewerb im Spielplan der Gegner."""
        k = termine(*[tspiel(nr, z, h, g, ort="") for nr, z, h, g in TURNIER if D2 in (h, g)])

        def holen(team, datum):
            return seite(*[tspiel(nr, z, h, g, wettbewerb="", ort="") for nr, z, h, g in TURNIER if team in (h[2], g[2])])
        abruf.turnierzeiten_ergaenzen([k], self.jetzt, holen, merker={})
        self.assertEqual((k[0]["turnier_von"], k[0]["turnier_bis"]), ("10:00", "11:10"))

    def test_normales_spiel_bleibt_unberuehrt(self):
        k = termine(spiel("2026-12-12", "15:00", "Herren", "Kreisliga", HERREN_1, fremd()))
        holen = TeamHolen([])
        abruf.turnierzeiten_ergaenzen([k], self.jetzt, holen, merker={})
        self.assertEqual(holen.aufrufe, [])
        self.assertNotIn("turnier_von", k[0])

    def test_ganzer_lauf_ohne_mannschaftsabruf_in_tests(self):
        """Ohne team_holen (Tests mit kuenstlichem Abruf) wird nichts bei fussball.de geholt."""
        with mock.patch.object(abruf, "team_spielplan_html", side_effect=AssertionError("kein Netz im Test")):
            k = unsere(TURNIER)
            self.assertTrue(k[0]["turnier"])
