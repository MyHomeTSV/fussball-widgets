"""Wochenvergleich: Stimmen die Spielplaene und Tabellen der Homepage mit fussball.de ueberein? (Stefan 26.12.2026)

Laeuft automatisch bei GitHub (.github/workflows/vergleich.yml), jeden Montag nach dem Abruf aller Tabellen.
Er aendert nichts an der Homepage und schreibt nur den Bericht vergleich/bericht.json.

Damit er nicht auf dieselben Lesefehler hereinfaellt wie der Abruf, geht er einen anderen Weg:
  - Tabellen:     Tabelle der Staffel (Abruf: Tabelle der Mannschaft)
  - Spielplaene:  Spielplan jeder einzelnen Mannschaft (Abruf: Vereinsspielplan)
  - eigener Leser mit Suchmustern, kein Code aus spieltag/abruf.py oder tabellen/abruf.py

Verglichen werden Datum, Uhrzeit, Gegner und Absagen aller kuenftigen Spiele, bei Turnieren Anzahl, erstes und
letztes Spiel und Gegner, ausserdem ob die Spiele auf der richtigen Mannschaftsseite stehen, und jede Zeile
jeder Tabelle.

Gibt es Abweichungen, holt der Ablauf bei GitHub die Daten frisch und vergleicht noch einmal (--wiederholung).
So zaehlt nur, was wirklich falsch ist, nicht was sich seit dem letzten Abruf bei fussball.de geaendert hat.

Aufruf:  python3 vergleich/vergleich.py [--faellig | --meldung] [--veroeffentlicht | --wiederholung] [--schreiben]
  --faellig          nur pruefen, ob ein Vergleich dran ist (Ausgabe ja/nein)
  --meldung          Text der Aenderung bei GitHub aus dem Bericht (Signal fuer den Stoerungs-Flow)
  --veroeffentlicht  zusaetzlich pruefen, ob GitHub Pages denselben Stand ausliefert wie das Projekt
  --wiederholung     zweiter Durchgang, uebernimmt das Ergebnis von --veroeffentlicht aus dem Bericht
  --schreiben        Bericht speichern
Rueckgabe: 0 = alles stimmt, 3 = Abweichungen, 1 = Fehler im Skript
"""
import argparse
import datetime as dt
import glob
import html
import json
import os
import re
import sys
import time
import urllib.request
from zoneinfo import ZoneInfo

ORDNER = os.path.dirname(os.path.abspath(__file__))
PROJEKT = os.path.dirname(ORDNER)
BERICHT = os.path.join(ORDNER, "bericht.json")
ZEITZONE = ZoneInfo("Europe/Berlin")
BASIS = "https://www.fussball.de"
SEITEN = "https://myhometsv.github.io/fussball-widgets"
PAUSE = 2                # Sekunden zwischen zwei Abrufen (hoeflich bleiben)
FAELLIG_AB_UHR = 20      # montags erst abends: der verspaetete Reserve-Abruf vom Sonntag laeuft oft Montag frueh gegen 2:45 Uhr
KOPF = {"User-Agent": "Mozilla/5.0 (TSV Grossenkneten Homepage; Wochenvergleich)", "Accept-Language": "de-DE,de;q=0.9"}
ZAHLEN = ("platz", "spiele", "g", "u", "v", "tore", "gegentore", "diff", "punkte")


# ---------------------------------------------------------------- holen und lesen

def laden(url, versuche=3):
    for i in range(versuche):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=KOPF), timeout=60) as r:
                inhalt = r.read().decode("utf-8")
            time.sleep(PAUSE)
            return inhalt
        except Exception:
            if i == versuche - 1:
                raise
            time.sleep(10 * (i + 1))


def text(stueck):
    t = html.unescape(re.sub(r"<[^>]+>", " ", stueck)).replace("\u200b", "").replace("\xa0", " ")
    return re.sub(r"\s+", " ", t).strip()


def spiele_lesen(stueck):
    """Spiele aus dem Spielplan einer Mannschaft. 'spielfrei' (nur ein Verein) zaehlt nicht als Spiel."""
    spiele = []
    for block in re.split(r"<tr[^>]*row-headline", stueck)[1:]:
        kopf = text("<tr " + block.split("</tr>")[0])
        m = re.search(r"(\d\d)\.(\d\d)\.(\d{4})(?:\s*-\s*(\d\d?:\d\d))?", kopf)
        if not m:
            raise RuntimeError("Datum im Spielplan nicht lesbar: " + kopf[:80])
        namen = [text(n) for n in re.findall(r'class="club-name"[^>]*>(.*?)</div>', block, re.S)]
        teams = re.findall(r'<a[^>]*/team-id/([0-9A-Z]+)[^>]*class="club-wrapper"', block)
        if len(namen) != 2:
            continue
        nummer = re.search(r"/spiel/([0-9A-Z]{20,})", block)
        info = re.search(r'info-text"[^>]*>(.*?)<', block, re.S)
        spiele.append({"datum": f"{m[3]}-{m[2]}-{m[1]}", "zeit": m[4] or "", "namen": namen, "teams": teams,
                       "nummer": nummer[1] if nummer else "", "info": text(info[1]) if info else ""})
    return spiele


def tabelle_lesen(stueck):
    """{team_id: (Name, [Platz, Spiele, G, U, V, Tore, Gegentore, Differenz, Punkte])}"""
    zeilen = {}
    for reihe in re.findall(r"<tr.*?</tr>", stueck, re.S):
        team = re.search(r"/team-id/([0-9A-Z]+)", reihe)
        zellen = [text(z) for z in re.findall(r"<td[^>]*>(.*?)</td>", reihe, re.S)]
        if team and len(zellen) >= 10:
            zahlen = re.findall(r"-?\d+", " ".join([zellen[1]] + zellen[3:10]))
            zeilen[team[1]] = (zellen[2], [int(z) for z in zahlen])
    return zeilen


def vereinsmannschaften(verein_id, holen):
    h = holen(f"{BASIS}/ajax.club.teams/-/action/search/id/{verein_id}")
    liste = {}
    for team, name in re.findall(r'<a[^>]*/team-id/([0-9A-Z]+)[^>]*>(.*?)</a>', h, re.S):
        if text(name):
            liste.setdefault(team, text(name))
    if not liste:
        raise RuntimeError("Mannschaftsliste des Vereins leer")
    return liste


def spielplan(team, von, bis, holen):
    h = holen(f"{BASIS}/ajax.team.matchplan/-/mime-type/JSON/mode/PAGE/prev-season-allowed/false/team-id/{team}"
              f"/match-type/-1/max/100/datum-von/{von}/datum-bis/{bis}/show-venues/checked/offset/0")
    antwort, _ = json.JSONDecoder().raw_decode(h.strip())
    if not antwort.get("success") or not antwort.get("final", True):
        raise RuntimeError("Spielplan der Mannschaft nicht vollstaendig lesbar")
    return spiele_lesen(antwort.get("html") or "")


# ---------------------------------------------------------------- vergleichen

def tag(datum):
    return f"{datum[8:10]}.{datum[5:7]}."


def spielnummer(link):
    m = re.search(r"/spiel/([0-9A-Z]{20,})", link or "")
    return m[1] if m else ""


def info_text(info):
    """So, wie es auf der Homepage stehen muss."""
    if "absetz" in info.lower():
        return "Abgesagt"
    m = re.match(r"(\d\d\.\d\d\.)\d{4}(?:\s+(\d\d?:\d\d))?", info)
    if m:
        return f"Verlegt auf {m[1]}" + (f" {m[2]} Uhr" if m[2] else "")
    return "" if re.sub(r"\s", "", info).lower() == "o.e." else info


def tabelle_vergleichen(name, unsere, fremde):
    if not fremde:
        return [f"{name}: Tabelle bei fussball.de nicht lesbar"]
    f = []
    for team in sorted(set(unsere) | set(fremde), key=lambda t: (fremde.get(t) or unsere[t])[1][0]):
        if team not in unsere:
            f.append(f"{name}: {fremde[team][0]} fehlt in unserer Tabelle")
        elif team not in fremde:
            f.append(f"{name}: {unsere[team][0]} steht nur in unserer Tabelle")
        elif unsere[team][1] != fremde[team][1]:
            f.append(f"{name}: {fremde[team][0]} Homepage {unsere[team][1]}, fussball.de {fremde[team][1]}")
    return f


def einzelspiel_vergleichen(name, k, s):
    f = []
    gegner = " - ".join(s["namen"])
    if (k["datum"], k["zeit"]) != (s["datum"], s["zeit"]):
        f.append(f"{name}: {gegner} Homepage {tag(k['datum'])} {k['zeit'] or 'ohne Uhrzeit'}, "
                 f"fussball.de {tag(s['datum'])} {s['zeit'] or 'ohne Uhrzeit'}")
    if k["status"] != info_text(s["info"]):
        f.append(f"{name}: {gegner} am {tag(s['datum'])} Homepage '{k['status'] or 'findet statt'}', "
                 f"fussball.de '{info_text(s['info']) or 'findet statt'}'")
    if k["gegner"]["team"] not in s["teams"]:
        f.append(f"{name}: am {tag(s['datum'])} anderer Gegner, Homepage {k['gegner']['name']}, fussball.de {gegner}")
    return f


def turnier_vergleichen(name, datum, team, karten, spiele):
    zeiten = sorted(s["zeit"] for s in spiele if s["zeit"])
    unsere = sorted(z for k in karten for z in (k["zeit"], k.get("bis") or k["zeit"]) if z)
    f = []
    if sum(k["spiele"] for k in karten) != len(spiele):
        f.append(f"{name}: Turnier am {tag(datum)} Homepage {sum(k['spiele'] for k in karten)} Spiele, fussball.de {len(spiele)}")
    if (zeiten[:1], zeiten[-1:]) != (unsere[:1], unsere[-1:]):
        f.append(f"{name}: Turnier am {tag(datum)} Homepage {'-'.join(unsere[:1] + unsere[-1:]) or 'ohne Uhrzeit'}, "
                 f"fussball.de {'-'.join(zeiten[:1] + zeiten[-1:]) or 'ohne Uhrzeit'}")
    gegner = {t for s in spiele for t in s["teams"] if t != team}
    if gegner != {g["team"] for k in karten for g in k["gegner"] if g.get("team")}:
        f.append(f"{name}: Turnier am {tag(datum)} andere Gegner als bei fussball.de")
    return f


def spielplaene_vergleichen(karten, plaene, namen):
    """karten = Termine der Homepage, plaene = {team_id: Spiele bei fussball.de}."""
    f, gesehen = [], set()
    einzel = {spielnummer(k["link"]): k for k in karten if not k["turnier"] and spielnummer(k["link"])}
    for team, spiele in plaene.items():
        name, rest = namen[team], {}
        for s in spiele:
            k = einzel.get(s["nummer"])
            if k:
                gesehen.add(id(k))
                f += einzelspiel_vergleichen(name, k, s)
            else:
                rest.setdefault(s["datum"], []).append(s)
        for datum, gruppe in sorted(rest.items()):
            passend = [k for k in karten if k["turnier"] and k["team_id"] == team and k["datum"] == datum]
            if passend:
                gesehen.update(id(k) for k in passend)
                f += turnier_vergleichen(name, datum, team, passend, gruppe)
            else:
                f += [f"{name}: {' - '.join(s['namen'])} am {tag(datum)} {s['zeit']} fehlt auf der Homepage" for s in gruppe]
    for k in karten:
        spielfrei = not k["turnier"] and not k["gegner"].get("team") and not k["link"]
        if id(k) not in gesehen and not spielfrei:
            f.append(f"{k['mannschaft']}: Termin am {tag(k['datum'])} {k['zeit']} steht nur auf der Homepage")
    return list(dict.fromkeys(f))   # ein Spiel zweier eigener Mannschaften nur einmal melden


def seiten_vergleichen(karten, seiten, mannschaften):
    """Steht jedes Spiel auch auf der Seite seiner Mannschaft?"""
    f = []
    for schluessel, m in mannschaften.items():
        da = {(t["datum"], t["zeit"], t["link"]) for t in seiten.get(schluessel, {}).get("termine", [])}
        for k in karten:
            if k["team_id"] == m["team_id"] and (k["datum"], k["zeit"], k["link"]) not in da:
                f.append(f"{m['name']}: Termin am {tag(k['datum'])} fehlt auf der Mannschaftsseite")
    return f


# ---------------------------------------------------------------- Ablauf

def lesen(*teile):
    with open(os.path.join(PROJEKT, *teile), encoding="utf-8") as f:
        return json.load(f)


def vergleichen(jetzt, holen=laden):
    """Liefert (abweichungen_spielplan, abweichungen_tabellen, umfang)."""
    heute = jetzt.date().isoformat()
    liste = lesen("tabellen", "mannschaften.json")
    kalender, weiter = lesen("spieltag", "spiele.json"), lesen("spieltag", "je_mannschaft", "_weiter.json")
    karten = kalender["termine"] + [t for t in weiter["termine"] if t["datum"] > kalender["bis"]]
    karten = [k for k in karten if k["datum"] >= heute]
    seiten = {os.path.basename(p)[:-5]: lesen(p) for p in glob.glob(os.path.join(PROJEKT, "spieltag", "je_mannschaft", "[!_]*.json"))}

    spielplan_f, tabellen_f, umfang = [], [], {"spiele": 0, "tabellen": 0, "tabellenzeilen": 0}
    try:
        namen = vereinsmannschaften(liste["verein_id"], holen)
        for k in karten:
            namen.setdefault(k["team_id"], k["mannschaft"])
        plaene = {t: spielplan(t, heute, weiter["bis"], holen) for t in namen if t}
        umfang["spiele"] = sum(len(s) for s in plaene.values())
        umfang["mannschaften"] = len(plaene)
        spielplan_f = spielplaene_vergleichen(karten, plaene, namen) + seiten_vergleichen(karten, seiten, liste["mannschaften"])
    except Exception as fehler:
        spielplan_f = [f"Vergleich nicht moeglich: {str(fehler)[:120]}"]
    for schluessel, m in liste["mannschaften"].items():
        try:
            unsere = lesen("tabellen", "daten", schluessel + ".json")
            fremde = tabelle_lesen(holen(f"{BASIS}/ajax.actual.table/-/staffel/{unsere['staffel_id']}"))
            tabellen_f += tabelle_vergleichen(
                m["name"], {z["team_id"]: (z["name"], [z[k] for k in ZAHLEN]) for z in unsere["zeilen"]}, fremde)
            umfang["tabellen"] += 1
            umfang["tabellenzeilen"] += len(fremde)
        except Exception as fehler:
            tabellen_f.append(f"{m['name']}: Vergleich nicht moeglich: {str(fehler)[:120]}")
    return spielplan_f, tabellen_f, umfang


def veroeffentlicht(holen=laden, versuche=10, warten=60):
    """Liefert GitHub Pages denselben Stand aus, der im Projekt liegt? Nach einer Aenderung dauert das einige Minuten."""
    dateien = ["spieltag/spiele.json"] + ["tabellen/daten/" + k + ".json" for k in lesen("tabellen", "mannschaften.json")["mannschaften"]]
    for i in range(versuche):
        alt = []
        for d in dateien:
            try:
                if json.loads(holen(f"{SEITEN}/{d}?v={int(time.time())}")) != lesen(d):
                    alt.append(d)
            except Exception as fehler:
                alt.append(f"{d} ({str(fehler)[:60]})")
        if not alt:
            return []
        dateien = [a.split(" (")[0] for a in alt]
        if i < versuche - 1:
            time.sleep(warten)
    return ["Homepage zeigt einen aelteren Stand als bei GitHub gespeichert: " + ", ".join(alt[:4])]


def faellig(jetzt):
    """Einmal je Montagabend, nach dem Abruf aller Tabellen. Laeufe von Hand davor zaehlen nicht."""
    ab = jetzt.replace(hour=FAELLIG_AB_UHR, minute=0, second=0, microsecond=0)
    if jetzt.weekday() != 0 or jetzt < ab or lesen("tabellen", "status.json").get("letzter_lauf", {}).get("modus") != "alle":
        return False
    try:
        return dt.datetime.fromisoformat(lesen("vergleich", "bericht.json")["geprueft"]) < ab
    except (OSError, KeyError, ValueError):
        return True


def meldung(bericht):
    """Text der Aenderung bei GitHub. 'HINWEIS Tabellen:' loest im Flow 'Fussballseite: Stoerungen melden' eine Mail
    mit der Vorlage tabellen-stoerung und dem Betreff 'Hinweis' aus. Alles andere bleibt still."""
    alle = bericht["veroeffentlichung"] + bericht["abweichungen_spielplan"] + bericht["abweichungen_tabellen"]
    if not alle:
        return "Wochenvergleich mit fussball.de: alles stimmt"
    mehr = f" und {len(alle) - 5} weitere" if len(alle) > 5 else ""
    return (f"HINWEIS Tabellen: Wochenvergleich von Spielplänen und Tabellen mit fussball.de, "
            f"{len(alle)} Abweichung{'en' if len(alle) > 1 else ''}. " + "; ".join(alle[:5]) + mehr +
            ". Ganze Liste: https://github.com/MyHomeTSV/fussball-widgets/blob/main/vergleich/bericht.json")


def main():
    ap = argparse.ArgumentParser()
    for schalter in ("--faellig", "--meldung", "--veroeffentlicht", "--wiederholung", "--schreiben"):
        ap.add_argument(schalter, action="store_true")
    args = ap.parse_args()
    jetzt = dt.datetime.now(ZEITZONE)
    if args.faellig:
        print("ja" if faellig(jetzt) else "nein")
        return 0
    if args.meldung:
        print(meldung(lesen("vergleich", "bericht.json")))
        return 0
    spielplan_f, tabellen_f, umfang = vergleichen(jetzt)
    if args.wiederholung:
        seiten_f = lesen("vergleich", "bericht.json").get("veroeffentlichung", [])
    else:
        seiten_f = veroeffentlicht() if args.veroeffentlicht else []
    bericht = {
        "_hinweis": "Ergebnis des Wochenvergleichs mit fussball.de. Leere Listen = alles stimmt. Abweichungen meldet der "
                    "Stoerungs-Flow in Office 365 per Mail.",
        "geprueft": jetzt.isoformat(timespec="seconds"), "umfang": umfang,
        "veroeffentlichung": seiten_f, "abweichungen_spielplan": spielplan_f, "abweichungen_tabellen": tabellen_f,
    }
    print(json.dumps(bericht, ensure_ascii=False, indent=2))
    if args.schreiben:
        with open(BERICHT, "w", encoding="utf-8") as f:
            json.dump(bericht, f, ensure_ascii=False, indent=2)
            f.write("\n")
    return 3 if seiten_f or spielplan_f or tabellen_f else 0


if __name__ == "__main__":
    sys.exit(main())
