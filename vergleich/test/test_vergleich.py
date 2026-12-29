"""Testfaelle fuer vergleich/vergleich.py. Von Hand:  python3 -m unittest discover -s vergleich/test -v

Nur Standardbibliothek, es wird nichts bei fussball.de abgerufen. Echte Antworten aus spieltag/test/roh und tabellen/test/roh.
"""
import copy
import datetime as dt
import glob
import os
import sys
import unittest
from unittest import mock

HIER = os.path.dirname(os.path.abspath(__file__))
PROJEKT = os.path.dirname(os.path.dirname(HIER))
sys.path.insert(0, os.path.dirname(HIER))
import vergleich as v  # noqa: E402

WIR, GEGNER, ZWEITE = "TEAMWIR", "TEAMGEGNER", "TEAMZWEITE"
NAMEN = {WIR: "1. Herren", ZWEITE: "2. Herren"}
NR = "0315G5PKP0000000VS5489BUVSBBVPE"


def link(nr):
    return f"https://www.fussball.de/spiel/x/-/spiel/{NR}{nr}"


def karte(nr=1, **neu):
    return dict({"datum": "2027-02-07", "zeit": "15:00", "status": "", "link": link(nr), "turnier": False, "team_id": WIR,
                 "mannschaft": "1. Herren", "gegner": {"name": "SV Gegner", "team": GEGNER}}, **neu)


def spiel(nr=1, **neu):
    return dict({"datum": "2027-02-07", "zeit": "15:00", "namen": ["TSV", "SV Gegner"], "teams": [WIR, GEGNER],
                 "nummer": f"{NR}{nr}", "info": ""}, **neu)


class Einzelspiele(unittest.TestCase):
    def pruefe(self, k, s):
        return v.spielplaene_vergleichen(k, {WIR: s}, NAMEN)

    def test_gleich_ist_still(self):
        self.assertEqual(self.pruefe([karte()], [spiel()]), [])
        self.assertEqual(self.pruefe([karte(status="Abgesagt")], [spiel(info="Absetzung")]), [])
        self.assertEqual(self.pruefe([karte(status="Verlegt auf 14.02. 14:00 Uhr")], [spiel(info="14.02.2027 14:00")]), [])

    def test_jeder_fehler_wird_gemeldet(self):
        for k in (karte(zeit="14:00"), karte(datum="2027-02-08"), karte(status="Abgesagt"),
                  karte(gegner={"name": "Falsch", "team": "TEAMFALSCH"})):
            self.assertEqual(len(self.pruefe([k], [spiel()])), 1, k)
        self.assertEqual(len(self.pruefe([karte()], [spiel(info="Absetzung")])), 1)

    def test_fehlendes_und_ueberzaehliges_spiel(self):
        self.assertIn("fehlt auf der Homepage", self.pruefe([], [spiel()])[0])
        self.assertIn("steht nur auf der Homepage", self.pruefe([karte()], [])[0])

    def test_spielfrei_ist_kein_fehler(self):
        self.assertEqual(self.pruefe([karte(link="", zeit="", gegner={"name": "spielfrei", "team": ""})], []), [])

    def test_mannschaftsseite(self):
        m = {"1-herren": {"name": "1. Herren", "team_id": WIR}}
        self.assertEqual(v.seiten_vergleichen([karte()], {"1-herren": {"termine": [karte()]}}, m), [])
        self.assertEqual(len(v.seiten_vergleichen([karte()], {"1-herren": {"termine": []}}, m)), 1)


class Turniere(unittest.TestCase):
    spiele = [spiel(1, zeit="10:00"), spiel(2, zeit="10:30", teams=[WIR, ZWEITE], namen=["TSV", "TSV II"])]
    turnier = karte(1, turnier=True, zeit="10:00", bis="10:30", spiele=2, gegner=[{"team": GEGNER}, {"team": ZWEITE}])

    def test_gleich_ist_still(self):
        self.assertEqual(v.spielplaene_vergleichen([self.turnier], {WIR: self.spiele}, NAMEN), [])

    def test_fehler(self):
        for neu in ({"spiele": 1}, {"bis": "10:15"}, {"gegner": [{"team": GEGNER}]}):
            self.assertEqual(len(v.spielplaene_vergleichen([dict(self.turnier, **neu)], {WIR: self.spiele}, NAMEN)), 1, neu)


class Tabellen(unittest.TestCase):
    def test_echte_tabellen_und_jede_zahl(self):
        dateien = glob.glob(os.path.join(PROJEKT, "tabellen", "test", "roh", "*-tabelle.html"))
        self.assertTrue(dateien)
        for d in dateien:
            with open(d, encoding="utf-8") as f:
                t = v.tabelle_lesen(f.read())
            self.assertGreaterEqual(len(t), 3, d)
            self.assertTrue(all(len(z[1]) == len(v.ZAHLEN) for z in t.values()), d)
            self.assertEqual(v.tabelle_vergleichen("X", t, copy.deepcopy(t)), [])
        for i in range(len(v.ZAHLEN)):
            falsch = copy.deepcopy(t)
            next(iter(falsch.values()))[1][i] += 1
            self.assertEqual(len(v.tabelle_vergleichen("X", falsch, t)), 1)

    def test_fehlende_mannschaft_und_leere_tabelle(self):
        a = {"A": ("A", [1] * 9), "B": ("B", [2] * 9)}
        self.assertEqual(len(v.tabelle_vergleichen("X", {"A": a["A"]}, a)), 1)
        self.assertEqual(len(v.tabelle_vergleichen("X", a, {"A": a["A"]})), 1)
        self.assertEqual(len(v.tabelle_vergleichen("X", a, {})), 1)


class Lesen(unittest.TestCase):
    def test_echter_spielplan(self):
        with open(os.path.join(PROJEKT, "spieltag", "test", "roh", "weiter-1.html"), encoding="utf-8") as f:
            s = v.spiele_lesen(f.read())
        self.assertGreater(len(s), 50)
        self.assertTrue(all(len(x["teams"]) == 2 and x["nummer"] and x["datum"] for x in s))


class Ablauf(unittest.TestCase):
    montag = dt.datetime(2027, 1, 11, 23, 0, tzinfo=v.ZEITZONE)

    def faellig(self, modus, geprueft, jetzt=None):
        def lesen(ordner, datei):
            if ordner == "tabellen":
                return {"letzter_lauf": {"modus": modus}}
            if geprueft is None:
                raise FileNotFoundError
            return {"geprueft": geprueft}
        with mock.patch.object(v, "lesen", lesen):
            return v.faellig(jetzt or self.montag)

    def test_nur_einmal_pro_woche_nach_allen_tabellen(self):
        self.assertTrue(self.faellig("alle", "2027-01-04T23:00:00+01:00"))
        self.assertTrue(self.faellig("alle", None))
        self.assertTrue(self.faellig("alle", "2027-01-09T12:00:00+01:00"))   # samstags von Hand gestartet
        self.assertFalse(self.faellig("alle", "2027-01-11T22:50:00+01:00"))
        self.assertFalse(self.faellig("abend", "2027-01-04T23:00:00+01:00"))

    def test_verspaeteter_abruf_vom_sonntag_ersetzt_den_montagabend_nicht(self):
        """So passiert am 28.12.2026: Reserve-Abruf Montag 2:44 Uhr, danach fiel der Abend aus."""
        self.assertFalse(self.faellig("alle", "2027-01-04T23:00:00+01:00", self.montag.replace(hour=2)))
        self.assertTrue(self.faellig("alle", "2027-01-11T02:44:00+01:00"))
        self.assertFalse(self.faellig("alle", None, self.montag + dt.timedelta(days=1)))

    def test_fussballde_nicht_erreichbar_wird_gemeldet(self):
        def holen(url):
            raise RuntimeError("nicht erreichbar")
        s, t, _ = v.vergleichen(self.montag, holen)
        self.assertTrue(s and t)

    def test_meldung(self):
        b = {"veroeffentlichung": [], "abweichungen_spielplan": [], "abweichungen_tabellen": []}
        self.assertFalse(v.meldung(b).startswith("HINWEIS"))
        b["abweichungen_tabellen"] = [f"Fehler {i}" for i in range(7)]
        m = v.meldung(b)
        self.assertTrue(m.startswith("HINWEIS Tabellen: ") and "und 2 weitere" in m and "\n" not in m)

    def test_veroeffentlichung(self):
        with mock.patch.object(v, "lesen", lambda *t: {"mannschaften": {}} if t[-1] == "mannschaften.json" else {"a": 1}):
            self.assertEqual(v.veroeffentlicht(lambda u: '{"a": 1}', versuche=1), [])
            self.assertEqual(len(v.veroeffentlicht(lambda u: '{"a": 2}', versuche=1)), 1)


if __name__ == "__main__":
    unittest.main()
