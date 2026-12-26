"""Testfaelle fuer tabellen/abruf.py (Schritt T8).

Laufen bei GitHub automatisch bei jeder Aenderung am Abruf (Ablauf "Tabellen testen"),
von Hand:  python3 -m unittest discover -s tabellen/test -v

Gebraucht wird nur die Standardbibliothek. Es wird nichts bei fussball.de abgerufen:
  - test/roh/<mannschaft>-tabelle.html und -mannschaft.html sind echte Antworten von fussball.de
    (gespeichert mit 'abruf.py --modus alle --roh'). Aendert fussball.de den Aufbau, neu speichern
    und hier pruefen, ob noch alles richtig gelesen wird.
  - Alles andere (Staffelwechsel, Pause, Fehler, Stoerung, Nachholen) wird mit kuenstlichen Antworten nachgestellt.
"""
import contextlib
import copy
import io
import datetime as dt
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HIER))
import abruf  # noqa: E402

ROH = os.path.join(HIER, "roh")
with open(os.path.join(os.path.dirname(HIER), "mannschaften.json"), encoding="utf-8") as f:
    LISTE = json.load(f)
MANNSCHAFTEN = LISTE["mannschaften"]


def roh(name):
    with open(os.path.join(ROH, name), encoding="utf-8") as f:
        return f.read()


def echte(schluessel):
    """Liest die gespeicherte echte Tabelle und Mannschaftsseite einer Mannschaft."""
    staffel_id, zeilen = abruf.tabelle_lesen(roh(f"{schluessel}-tabelle.html"))
    wettbewerbe = abruf.wettbewerbe_lesen(abruf.wettbewerbe_abschnitt(roh(f"{schluessel}-mannschaft.html")))
    return staffel_id, zeilen, wettbewerbe


# ------------------------------------------------------------------ 1. Echte Antworten lesen

class EchteAntworten(unittest.TestCase):
    """Jede gespeicherte Antwort von fussball.de wird vollstaendig und richtig gelesen."""

    def test_alle_mannschaften_haben_testdaten(self):
        for k in MANNSCHAFTEN:
            with self.subTest(k):
                self.assertTrue(os.path.exists(os.path.join(ROH, f"{k}-tabelle.html")), f"{k}-tabelle.html fehlt")
                self.assertTrue(os.path.exists(os.path.join(ROH, f"{k}-mannschaft.html")), f"{k}-mannschaft.html fehlt")

    def test_tabellen_werden_gelesen_und_bestehen_die_pruefung(self):
        for k, m in MANNSCHAFTEN.items():
            with self.subTest(k):
                staffel_id, zeilen, wettbewerbe = echte(k)
                self.assertRegex(staffel_id, r"^[0-9A-Z]+-G$")
                self.assertGreaterEqual(len(zeilen), 3)
                self.assertEqual(sum(z["team_id"] == m["team_id"] for z in zeilen), 1, "eigene Zeile nicht genau einmal")
                meister = [w for w in wettbewerbe if w["art"] == "Meisterschaft"]
                self.assertTrue(meister, "keine Meisterschaft auf der Mannschaftsseite gefunden")
                w = next((w for w in meister if w["staffel_id"] == staffel_id), meister[-1])
                fehler, _ = abruf.pruefen(zeilen, m["team_id"], w, m["altersklasse"])
                self.assertEqual(fehler, [], f"echte Tabelle faellt durch: {fehler}")

    def test_jede_zeile_hat_alle_werte(self):
        for k in MANNSCHAFTEN:
            with self.subTest(k):
                _, zeilen, _ = echte(k)
                for z in zeilen:
                    for feld in ("platz", "name", "team_id", "spiele", "g", "u", "v", "tore", "gegentore", "diff", "punkte"):
                        self.assertIsNotNone(z.get(feld), f"{z.get('name')}: {feld} fehlt")
                    self.assertIn(z["trend"], ("arrow-up-right", "arrow-down-right", "arrow-right", "", None))

    def test_eigene_zeile_ist_markiert(self):
        for k, m in MANNSCHAFTEN.items():
            with self.subTest(k):
                _, zeilen, _ = echte(k)
                eigene = [z for z in zeilen if z["team_id"] == m["team_id"]][0]
                self.assertTrue(eigene["eigene"], "fussball.de-Klasse 'own' nicht erkannt")

    def test_wettbewerbe_haben_saison_und_adresse(self):
        for k in MANNSCHAFTEN:
            with self.subTest(k):
                _, _, wettbewerbe = echte(k)
                for w in wettbewerbe:
                    self.assertRegex(w["saison"], r"^\d{4}$")
                    self.assertTrue(w["adresse"].startswith("https://www.fussball.de/"), w["adresse"])

    def test_leere_antwort(self):
        self.assertEqual(abruf.tabelle_lesen(""), ("", []))
        fehler, _ = abruf.pruefen([], "X", None, "Herren")
        self.assertTrue(fehler)

    def test_mannschaftsseite_ohne_wettbewerbe(self):
        with self.assertRaises(RuntimeError):
            abruf.wettbewerbe_abschnitt("<html><body>umgebaut</body></html>")


# ------------------------------------------------------------------ 2. Pruefung (Gegenproben)

class Pruefung(unittest.TestCase):
    """Absichtlich kaputte Tabellen muessen auffallen, echte Besonderheiten nur als Hinweis."""

    def setUp(self):
        self.m = MANNSCHAFTEN["1-herren"]
        staffel_id, self.zeilen, wettbewerbe = echte("1-herren")
        self.w = next(w for w in wettbewerbe if w["staffel_id"] == staffel_id)

    def pruef(self, zeilen=None, w="gleich", altersklasse=None, alt=None):
        return abruf.pruefen(self.zeilen if zeilen is None else zeilen, self.m["team_id"],
                             self.w if w == "gleich" else w, altersklasse or self.m["altersklasse"], alt)

    def kopie(self):
        return copy.deepcopy(self.zeilen)

    def test_echte_tabelle_ohne_fehler(self):
        self.assertEqual(self.pruef()[0], [])

    def test_keine_meisterschaft(self):
        self.assertTrue(self.pruef(w=None)[0])

    def test_falsche_altersklasse(self):
        self.assertTrue(any("Altersklasse" in f for f in self.pruef(altersklasse="A-Junioren")[0]))

    def test_zu_wenige_mannschaften(self):
        self.assertTrue(self.pruef(zeilen=self.kopie()[:2])[0])

    def test_eigene_mannschaft_fehlt(self):
        z = [r for r in self.kopie() if r["team_id"] != self.m["team_id"]]
        self.assertTrue(any("genau einmal" in f for f in self.pruef(zeilen=z)[0]))

    def test_eigene_mannschaft_doppelt(self):
        z = self.kopie()
        z.append(copy.deepcopy([r for r in z if r["team_id"] == self.m["team_id"]][0]))
        self.assertTrue(any("genau einmal" in f for f in self.pruef(zeilen=z)[0]))

    def test_spiele_passen_nicht(self):
        z = self.kopie(); z[3]["spiele"] += 1
        self.assertTrue(self.pruef(zeilen=z)[0])

    def test_tordifferenz_falsch(self):
        z = self.kopie(); z[2]["diff"] += 1
        self.assertTrue(self.pruef(zeilen=z)[0])

    def test_wert_fehlt(self):
        z = self.kopie(); z[1]["punkte"] = None
        self.assertTrue(self.pruef(zeilen=z)[0])

    def test_plaetze_durcheinander(self):
        z = self.kopie(); z[0]["platz"], z[1]["platz"] = z[1]["platz"] + 1, 1
        self.assertTrue(self.pruef(zeilen=z)[0])

    def test_punktabzug_nur_hinweis(self):
        z = self.kopie(); z[4]["punkte"] -= 3
        fehler, hinweise = self.pruef(zeilen=z)
        self.assertEqual(fehler, [])
        self.assertTrue(any("Punktabzug" in h for h in hinweise))

    def test_zurueckgezogen_nur_hinweis(self):
        z = self.kopie(); z[-1]["kuerzel"] = "zg."
        fehler, hinweise = self.pruef(zeilen=z)
        self.assertEqual(fehler, [])
        self.assertTrue(any("zg." in h for h in hinweise))

    def test_tore_ungleich_gegentore_nur_hinweis(self):
        z = self.kopie(); z[5]["tore"] += 2; z[5]["diff"] += 2
        fehler, hinweise = self.pruef(zeilen=z)
        self.assertEqual(fehler, [])
        self.assertTrue(any("Gegentore" in h for h in hinweise))

    def test_weniger_spiele_als_zuletzt_nur_hinweis(self):
        alt = {"staffel_id": self.w["staffel_id"], "zeilen": self.kopie()}
        for r in alt["zeilen"]:
            if r["team_id"] == self.m["team_id"]:
                r["spiele"] += 1
        fehler, hinweise = self.pruef(alt=alt)
        self.assertEqual(fehler, [])
        self.assertTrue(any("weniger Spiele" in h for h in hinweise))


# ------------------------------------------------------------------ 3. Richtige Staffel waehlen

def zeilen_mit(team, spiele):
    """Kleine kuenstliche Tabelle mit 3 Mannschaften, unsere mit 'spiele' Spielen."""
    return [
        {"platz": 1, "name": "A", "team_id": "A", "spiele": spiele, "g": spiele, "u": 0, "v": 0,
         "tore": spiele, "gegentore": 0, "diff": spiele, "punkte": 3 * spiele},
        {"platz": 2, "name": "Wir", "team_id": team, "spiele": spiele, "g": 0, "u": 0, "v": spiele,
         "tore": 0, "gegentore": spiele, "diff": -spiele, "punkte": 0},
        {"platz": 3, "name": "B", "team_id": "B", "spiele": 0, "g": 0, "u": 0, "v": 0,
         "tore": 0, "gegentore": 0, "diff": 0, "punkte": 0},
    ]


def wettbewerb(staffel_id, art="Meisterschaft", saison="2627"):
    return {"name": f"Staffel {staffel_id}", "staffel_id": staffel_id, "art": art, "saison": saison,
            "adresse": f"https://www.fussball.de/x-c-junioren-saison{saison}/-/staffel/{staffel_id}"}


class StaffelWahl(unittest.TestCase):
    """richtige_tabelle(): Herbst/Fruehjahr, falsche Anzeige bei fussball.de, Pause."""
    TEAM = "WIR"

    def lauf(self, gezeigt, wettbewerbe, tabellen):
        """gezeigt: Staffel, die fussball.de ohne Angabe zeigt. tabellen: {staffel_id: zeilen}."""
        def holen(team_id, staffel_id=None, saison=None):
            return staffel_id or gezeigt
        def lesen(staffel_id):
            return (staffel_id, tabellen[staffel_id]) if staffel_id in tabellen else ("", [])
        with mock.patch.object(abruf, "tabelle_holen", holen), \
             mock.patch.object(abruf, "tabelle_lesen", lesen), \
             mock.patch.object(abruf, "wettbewerbe_holen", lambda t: (wettbewerbe, "")), \
             mock.patch.object(abruf.time, "sleep", lambda s: None):
            return abruf.richtige_tabelle(self.TEAM)

    def test_eine_meisterschaft(self):
        sid, zeilen, w, hinweis = self.lauf("S1-G", [wettbewerb("S1-G"), wettbewerb("P1-G", "Pokal")],
                                            {"S1-G": zeilen_mit(self.TEAM, 5)})
        self.assertEqual(sid, "S1-G"); self.assertEqual(hinweis, "")

    def test_fussball_de_zeigt_alte_saison(self):
        # Fall A-Jugend: fussball.de zeigte 2025/26, laufende Meisterschaft ist 2026/27
        sid, _, _, hinweis = self.lauf("ALT-G", [wettbewerb("NEU-G")],
                                       {"ALT-G": zeilen_mit(self.TEAM, 22), "NEU-G": zeilen_mit(self.TEAM, 6)})
        self.assertEqual(sid, "NEU-G"); self.assertIn("andere Staffel", hinweis)

    def test_fruehjahr_hat_schon_gespielt(self):
        sid, _, _, _ = self.lauf("H-G", [wettbewerb("H-G"), wettbewerb("J-G")],
                                 {"H-G": zeilen_mit(self.TEAM, 9), "J-G": zeilen_mit(self.TEAM, 1)})
        self.assertEqual(sid, "J-G")

    def test_im_winter_bleibt_herbst_stehen(self):
        sid, _, _, _ = self.lauf("H-G", [wettbewerb("H-G"), wettbewerb("J-G")],
                                 {"H-G": zeilen_mit(self.TEAM, 9), "J-G": zeilen_mit(self.TEAM, 0)})
        self.assertEqual(sid, "H-G")

    def test_keine_meisterschaft_ist_pause(self):
        with self.assertRaises(abruf.Pause):
            self.lauf("S1-G", [wettbewerb("P1-G", "Pokal")], {"S1-G": zeilen_mit(self.TEAM, 5)})

    def test_neue_staffel_ohne_tabelle_ist_pause(self):
        with self.assertRaises(abruf.Pause):
            self.lauf("", [wettbewerb("NEU-G")], {})

    def test_gewaehlte_staffel_nicht_lesbar_ist_fehler(self):
        # Fruehjahr nicht lesbar, Herbst mit Spielen: Herbst bleibt stehen
        sid, _, _, _ = self.lauf("H-G", [wettbewerb("H-G"), wettbewerb("J-G")], {"H-G": zeilen_mit(self.TEAM, 9)})
        self.assertEqual(sid, "H-G")
        # wir stehen in keiner lesbaren Tabelle, die neueste Staffel ist unlesbar: Fehler, keine Pause
        with self.assertRaises(RuntimeError):
            self.lauf("", [wettbewerb("H-G"), wettbewerb("J-G")], {"H-G": zeilen_mit("ANDERE", 9)})


# ------------------------------------------------------------------ 4. Ganzer Lauf: Pause, Fehler, Stoerung, Nachholen

class GanzerLauf(unittest.TestCase):
    """main() mit kuenstlichen Antworten in einem leeren Ordner (nichts im echten Ordner wird veraendert)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = self.tmp.name
        self.liste = {"verein_id": "V", "mannschaften": {
            "erste": {"name": "Erste", "team_id": "T1", "altersklasse": "C-Junioren", "rueckfall": ""},
            "zweite": {"name": "Zweite", "team_id": "T2", "altersklasse": "C-Junioren", "rueckfall": ""},
        }, "ignorieren": {}}
        with open(os.path.join(d, "mannschaften.json"), "w", encoding="utf-8") as f:
            json.dump(self.liste, f)
        self.pfade = mock.patch.multiple(abruf, LISTE=os.path.join(d, "mannschaften.json"),
                                         DATEN=os.path.join(d, "daten"), STATUS=os.path.join(d, "status.json"),
                                         ROH=os.path.join(d, "roh"), LOGOS=os.path.join(d, "logos"),
                                         VERGLEICH=os.path.join(d, "bericht.json"))
        self.pfade.start()
        os.makedirs(os.path.join(d, "daten"))
        self.verhalten = {}   # team_id -> "ok" | "pause" | "fehler"
        self.geholt = []

    def tearDown(self):
        self.pfade.stop()
        self.tmp.cleanup()

    def status(self):
        with open(abruf.STATUS, encoding="utf-8") as f:
            return json.load(f)

    def status_setzen(self, s):
        with open(abruf.STATUS, "w", encoding="utf-8") as f:
            json.dump(s, f)

    def start(self, modus, gespielt=()):
        def tabelle(team_id, roh_speichern=None):
            self.geholt.append(team_id)
            art = self.verhalten.get(team_id, "ok")
            if art == "pause":
                raise abruf.Pause("keine laufende Meisterschaft bei fussball.de")
            if art == "fehler":
                raise RuntimeError("fussball.de antwortet nicht")
            return "S-G", zeilen_mit(team_id, 4), wettbewerb("S-G"), ""
        self.geholt = []
        with mock.patch.object(abruf, "richtige_tabelle", tabelle), \
             mock.patch.object(abruf, "mannschaften_mit_punktspiel", lambda v, h: set(gespielt)), \
             mock.patch.object(abruf, "vereinsmannschaften", lambda v: {"T1": "C-Junioren - Erste", "T2": "C-Junioren - Zweite"}), \
             mock.patch.object(abruf, "logos_holen", lambda z, s: None), \
             mock.patch.object(abruf.time, "sleep", lambda s: None), \
             mock.patch.object(sys, "argv", ["abruf.py", "--modus", modus]), \
             contextlib.redirect_stdout(io.StringIO()):
            return abruf.main()

    def test_alles_ok(self):
        self.assertEqual(self.start("alle"), 0)
        s = self.status()
        self.assertFalse(s["stoerung"])
        for k in ("erste", "zweite"):
            self.assertTrue(s["mannschaften"][k]["bestaetigt"])
            self.assertTrue(os.path.exists(os.path.join(abruf.DATEN, f"{k}.json")))

    def test_ausgefallener_wochenvergleich_wird_gemeldet(self):
        for tage, erwartet in ((8, 0), (20, 1)):
            tag = (dt.datetime.now(abruf.ZEITZONE) - dt.timedelta(days=tage)).isoformat()
            with open(abruf.VERGLEICH, "w", encoding="utf-8") as f:
                json.dump({"geprueft": tag}, f)
            self.start("abend")
            self.assertEqual(len(self.status()["hinweise"]), erwartet)

    def test_abends_nur_mit_punktspiel(self):
        self.start("alle")
        self.start("abend", gespielt={"T2"})
        self.assertEqual(self.geholt, ["T2"])

    def test_pause_ist_kein_fehler(self):
        self.verhalten["T1"] = "pause"
        self.assertEqual(self.start("alle"), 0)
        st = self.status()["mannschaften"]["erste"]
        self.assertEqual(st["fehler"], "")
        self.assertTrue(st["pause_seit"]); self.assertTrue(st["bestaetigt"])
        self.assertFalse(self.status()["stoerung"])

    def test_fehler_alte_tabelle_bleibt(self):
        self.start("alle")
        with open(os.path.join(abruf.DATEN, "erste.json"), encoding="utf-8") as f:
            vorher = f.read()
        self.verhalten["T1"] = "fehler"
        self.start("alle")
        with open(os.path.join(abruf.DATEN, "erste.json"), encoding="utf-8") as f:
            self.assertEqual(f.read(), vorher)
        st = self.status()["mannschaften"]["erste"]
        self.assertTrue(st["fehler"]); self.assertTrue(st["fehler_seit"])
        self.assertFalse(self.status()["stoerung"], "Stoerung erst nach 24 Stunden")

    def test_stoerung_nach_24_stunden_und_wieder_ok(self):
        self.start("alle")
        s = self.status()
        vor_25 = (dt.datetime.now(abruf.ZEITZONE) - dt.timedelta(hours=25)).isoformat(timespec="seconds")
        s["mannschaften"]["erste"].update(fehler="alt", fehler_seit=vor_25)
        self.status_setzen(s)
        self.verhalten["T1"] = "fehler"
        self.start("alle")
        s = self.status()
        self.assertTrue(s["stoerung"]); self.assertIn("Erste", s["stoerung_text"])
        self.verhalten["T1"] = "ok"
        self.start("alle")
        s = self.status()
        self.assertFalse(s["stoerung"]); self.assertNotIn("fehler_seit", s["mannschaften"]["erste"])

    def test_alles_kaputt_meldet_fehler(self):
        self.verhalten.update(T1="fehler", T2="fehler")
        self.assertEqual(self.start("alle"), 1)

    def test_abends_wird_verpasstes_nachgeholt(self):
        self.start("alle")
        s = self.status()
        vor_7_tagen = (dt.datetime.now(abruf.ZEITZONE) - dt.timedelta(days=7)).isoformat(timespec="seconds")
        s["mannschaften"]["erste"]["bestaetigt"] = vor_7_tagen      # zu lange nicht bestaetigt
        s["mannschaften"]["zweite"]["fehler"] = "beim letzten Mal kaputt"
        self.status_setzen(s)
        self.start("abend", gespielt=set())
        self.assertEqual(sorted(self.geholt), ["T1", "T2"])
        self.assertEqual(sorted(self.status()["letzter_lauf"]["nachgeholt"]), ["erste", "zweite"])

    def verein_lauf(self, verein, wettbewerbe, heute=None):
        """Montagslauf mit eigener Vereinsliste; wettbewerbe = {team_id: [art, ...]} der neuen Mannschaften."""
        def tabelle(team_id, roh_speichern=None):
            return "S-G", zeilen_mit(team_id, 4), wettbewerb("S-G"), ""
        def wb(tid):
            self.gefragt.append(tid)
            return [{"name": f"Wettbewerb {a}", "art": a, "staffel_id": "", "saison": "2627", "adresse": ""}
                    for a in wettbewerbe.get(tid, [])], ""
        self.gefragt = []
        patches = [mock.patch.object(abruf, "vereinsmannschaften", lambda v: verein),
                   mock.patch.object(abruf, "wettbewerbe_holen", wb),
                   mock.patch.object(abruf, "richtige_tabelle", tabelle),
                   mock.patch.object(abruf, "logos_holen", lambda z, s: None),
                   mock.patch.object(abruf.time, "sleep", lambda s: None),
                   mock.patch.object(sys, "argv", ["abruf.py", "--modus", "alle"])]
        if heute:
            class Uhr(dt.datetime):
                @classmethod
                def now(cls, tz=None):
                    return dt.datetime.combine(heute, dt.time(22, 47), tzinfo=tz)
            patches.append(mock.patch.object(abruf.dt, "datetime", Uhr))
        with contextlib.ExitStack() as st:
            for p in patches:
                st.enter_context(p)
            st.enter_context(contextlib.redirect_stdout(io.StringIO()))
            abruf.main()
        return " ".join(self.status()["hinweise"])

    def test_neue_und_verschwundene_mannschaft(self):
        h = self.verein_lauf({"T1": "C-Junioren - Erste", "T9": "C-Junioren - Dritte"}, {"T9": ["Meisterschaft"]})
        self.assertIn("neue Mannschaft", h); self.assertIn("Dritte", h)
        self.assertIn("Zweite steht nicht mehr", h)

    def test_hallen_eintrag_wird_still_uebergangen(self):
        """Hallen-Zusatzeintrag (nur Hallenmeisterschaft/Turnier): keine Meldung, nach 4 Wochen neu pruefen."""
        verein = {"T1": "C-Junioren - Erste", "T2": "C-Junioren - Zweite", "TH": "Herren - Grossenkneten (Halle)"}
        h = self.verein_lauf(verein, {"TH": ["Hallenmeisterschaft", ""]}, heute=dt.date(2026, 12, 7))
        self.assertEqual(h, "")
        self.assertIn("TH", self.status()["uebergangen"])
        self.verein_lauf(verein, {"TH": ["Hallenmeisterschaft"]}, heute=dt.date(2026, 12, 14))
        self.assertEqual(self.gefragt, [])  # eine Woche spaeter nicht erneut abgefragt
        h = self.verein_lauf(verein, {"TH": ["Meisterschaft"]}, heute=dt.date(2027, 1, 11))
        self.assertEqual(self.gefragt, ["TH"])  # nach 4 Wochen erneut, jetzt mit Meisterschaft -> Meldung
        self.assertIn("neue Mannschaft", h)
        self.assertNotIn("TH", self.status()["uebergangen"])


if __name__ == "__main__":
    unittest.main()
