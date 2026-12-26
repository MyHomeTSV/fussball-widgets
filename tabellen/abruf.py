"""Holt die Tabellen unserer Mannschaften von fussball.de (eigene Tabellen auf der Homepage).

Laeuft automatisch bei GitHub (.github/workflows/tabellen.yml), jeden Abend.
  - abends:   nur Mannschaften, die gestern oder heute ein Punktspiel hatten
  - montags:  alle Mannschaften (faengt nachtraegliche Wertungen und neue Staffeln ab)

Grundlage ist allein die Mannschaftsnummer (team_id) aus tabellen/mannschaften.json.
Saison und Staffel stehen nirgends fest: fussball.de liefert zur Mannschaft die aktuelle Tabelle.
Ergebnisse und Anstosszeiten sind bei fussball.de verschluesselt, die Tabellenzahlen nicht.

Schreibt:
  tabellen/daten/<name>.json  - die Tabelle je Mannschaft (nur wenn sie gelesen werden konnte)
  tabellen/status.json        - wann zuletzt versucht, wann zuletzt geklappt, welcher Fehler
  tabellen/logos/<id>.png     - Vereinslogos (neue sofort, vorhandene einmal je Saison neu geladen)

Klappt etwas nicht, bleibt die letzte gute Tabelle stehen.

Aufruf:  python3 tabellen/abruf.py [--modus auto|abend|alle] [--nur NAME] [--roh]
  --roh  speichert zusaetzlich die Original-Antworten unter tabellen/test/roh/ (fuer Testfaelle)

Je Mannschaft: Tabelle + Mannschaftsseite (2 Abrufe), nur beim Wechsel der Staffel einer mehr.
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.request
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

BASIS = "https://www.fussball.de"
ZEITZONE = ZoneInfo("Europe/Berlin")
PAUSE = 3                 # Sekunden zwischen zwei Abrufen (hoeflich bleiben)
WARTEN = [10, 30]         # Wartezeit vor dem 2. und 3. Versuch
KOPF = {
    "User-Agent": "Mozilla/5.0 (TSV Grossenkneten Homepage; Tabellen)",
    "Accept": "application/json, text/html;q=0.9",
    "Accept-Language": "de-DE,de;q=0.9",
}

ORDNER = os.path.dirname(os.path.abspath(__file__))
LISTE = os.path.join(ORDNER, "mannschaften.json")
DATEN = os.path.join(ORDNER, "daten")
STATUS = os.path.join(ORDNER, "status.json")
ROH = os.path.join(ORDNER, "test", "roh")
LOGOS = os.path.join(ORDNER, "logos")
VERGLEICH = os.path.join(ORDNER, "..", "vergleich", "bericht.json")
VERGLEICH_HOECHSTENS_TAGE = 15   # ein ausgefallener Montag ist noch kein Grund fuer eine Mail


# ---------------------------------------------------------------- fussball.de abfragen

def laden(url):
    """Holt eine Adresse, bis zu drei Versuche. Wirft den letzten Fehler weiter."""
    letzter = None
    for i in range(len(WARTEN) + 1):
        try:
            req = urllib.request.Request(url, headers=KOPF)
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8")
        except Exception as fehler:
            letzter = fehler
            if i < len(WARTEN):
                time.sleep(WARTEN[i])
    raise letzter


def mannschaften_mit_punktspiel(verein_id, heute):
    """team_ids aller Mannschaften des Vereins mit Punktspiel gestern oder heute.

    Eine Abfrage fuer den ganzen Verein (Vereinsspielplan, nur Meisterschaftsspiele)."""
    von = (heute - dt.timedelta(days=1)).isoformat()
    bis = heute.isoformat()
    ids = set()
    offset = 0
    for _ in range(10):
        url = (f"{BASIS}/ajax.club.matchplan/-/id/{verein_id}/mime-type/JSON/mode/PAGE/show-filter/false"
               f"/max/100/datum-von/{von}/datum-bis/{bis}/match-type/1/offset/{offset}")
        antwort = json.loads(laden(url))
        if not antwort.get("success"):
            raise RuntimeError("fussball.de meldet keinen Erfolg (success=false)")
        ids.update(re.findall(r"/team-id/([0-9A-Z]+)", antwort.get("html") or ""))
        if antwort.get("final", True):
            break
        offset += 100
        time.sleep(PAUSE)
    return ids


class Pause(Exception):
    """Keine laufende Runde (Sommer-/Winterpause, neue Staffel noch leer). Kein Fehler: die letzte Tabelle bleibt stehen."""


STOERUNG_AB_STUNDEN = 24     # so lange darf eine Mannschaft haken, bevor es als Stoerung gemeldet wird (T6)
UEBERGANGEN_TAGE = 28        # still uebergangene neue Mannschaft (keine Meisterschaft) nach 4 Wochen neu pruefen
PAUSE_HOECHSTENS_TAGE = 100   # laenger 'Pause' ist verdaechtig (Sommerpause dauert gut 2 Monate) -> Meldung (T6)
NACHHOLEN_AB_TAGEN = 6      # abends zusaetzlich holen, wenn seit so vielen Tagen nicht bestaetigt (T7)


def tabelle_holen(team_id, staffel_id=None, saison=None):
    """Ohne Staffel: die Tabelle, die fussball.de zur Mannschaft zeigt. Mit Staffel (und Saison): genau diese."""
    if staffel_id and saison:
        return laden(f"{BASIS}/ajax.team.table/-/saison/{saison}/staffel/{staffel_id}/team-id/{team_id}")
    return laden(f"{BASIS}/ajax.team.table/-/team-id/{team_id}")


WETTBEWERB = re.compile(
    r'<a[^>]*href="([^"]*/staffel/([0-9A-Z]+-G)[^"]*)"[^>]*>(.*?)</a>\s*</div>\s*<div class="label">(.*?)</div>',
    re.S)


def wettbewerbe_holen(team_id):
    """Die Liste 'Aktuelle Wettbewerbe' von der Mannschaftsseite.

    Liefert [{name, staffel_id, art, saison, adresse}], art z. B. 'Meisterschaft', 'Pokal' oder leer (Freundschaftsspiele)."""
    html = laden(f"{BASIS}/mannschaft/-/team-id/{team_id}")
    teil = wettbewerbe_abschnitt(html)
    return wettbewerbe_lesen(teil), teil   # nur den Abschnitt zurueckgeben (die ganze Seite hat ~300 KB)


def wettbewerbe_abschnitt(html):
    i = html.find('id="team-competitions"')
    if i < 0:
        raise RuntimeError("Mannschaftsseite ohne 'Aktuelle Wettbewerbe' - fussball.de hat den Aufbau vermutlich geaendert")
    j = html.find("</section>", i)
    return "<section " + html[i:j if j > 0 else i + 20000] + "</section>"


def wettbewerbe_lesen(teil):
    liste = []
    for adresse, staffel_id, name, art in WETTBEWERB.findall(teil):
        saison = re.search(r"saison(\d{4})", adresse)
        liste.append({
            "name": sauber(re.sub(r"<[^>]+>", "", name)),
            "staffel_id": staffel_id,
            "art": sauber(re.sub(r"<[^>]+>", "", art)),
            "saison": saison.group(1) if saison else "",
            "adresse": adresse,
        })
    return liste


def staffel_sortierung(staffel_id):
    """fussball.de vergibt die Staffel-Nummern fortlaufend: eine spaeter angelegte Staffel hat die groessere Nummer."""
    return staffel_id


def richtige_tabelle(team_id, roh_speichern=None):
    """Holt die Tabelle und prueft, ob sie zur aktuellen Meisterschaft der Mannschaft gehoert (Schritt T3).

    Regel: Massgeblich sind die Wettbewerbe mit dem Vermerk 'Meisterschaft' auf der Mannschaftsseite.
      - eine Meisterschaft: deren Tabelle (fussball.de zeigt manchmal eine andere, z. B. 2025/26 bei der A-Jugend)
      - mehrere (Wechsel Herbst -> Fruehjahr): die neueste Staffel, in der wir schon gespielt haben;
        hat noch keine ein Spiel, die neueste. So bleibt im Winter die Herbsttabelle stehen, bis das erste
        Fruehjahrsspiel gespielt ist.
      - keine Meisterschaft gefunden: die Tabelle, die fussball.de zeigt (wird in T4 weiter geprueft)
    Liefert (staffel_id, zeilen, wettbewerb, hinweis)."""
    html = tabelle_holen(team_id)
    if roh_speichern:
        roh_speichern("tabelle", html)
    staffel_id, zeilen = tabelle_lesen(html)
    time.sleep(PAUSE)
    wettbewerbe, seite = wettbewerbe_holen(team_id)
    if roh_speichern:
        roh_speichern("mannschaft", seite)
    meister = [w for w in wettbewerbe if w["art"] == "Meisterschaft"]

    if not meister:
        # Zwischen zwei Saisons bzw. Runden fuehrt fussball.de oft keine laufende Meisterschaft (Schritt T5)
        raise Pause("keine laufende Meisterschaft bei fussball.de")

    tabellen = {staffel_id: zeilen}   # schon geholte Tabellen je Staffel
    for w in meister:
        if w["staffel_id"] not in tabellen:
            time.sleep(PAUSE)
            h = tabelle_holen(team_id, w["staffel_id"], w["saison"])
            if roh_speichern:
                roh_speichern("staffel-" + w["staffel_id"][:10], h)
            gelesen_id, gelesen = tabelle_lesen(h)
            tabellen[w["staffel_id"]] = gelesen if gelesen_id == w["staffel_id"] else []

    def gespielt(w):
        eigene = [z for z in tabellen.get(w["staffel_id"], []) if z["team_id"] == team_id]
        return bool(eigene) and (eigene[0]["spiele"] or 0) > 0

    meister.sort(key=lambda w: staffel_sortierung(w["staffel_id"]))
    mit_spielen = [w for w in meister if gespielt(w)]
    gewaehlt = (mit_spielen or meister)[-1]
    if not tabellen.get(gewaehlt["staffel_id"]):
        if not any(tabellen.get(w["staffel_id"]) for w in meister):
            # Neu angelegte Staffel, fussball.de zeigt noch keine Tabelle (Schritt T5)
            raise Pause(f"Staffel '{gewaehlt['name']}' hat noch keine Tabelle")
        raise RuntimeError(f"Tabelle der Staffel '{gewaehlt['name']}' nicht lesbar")

    hinweis = ""
    if gewaehlt["staffel_id"] != staffel_id:
        hinweis = f"fussball.de zeigte eine andere Staffel, genommen: {gewaehlt['name']}"
    elif len(meister) > 1:
        hinweis = f"{len(meister)} Meisterschaften, genommen: {gewaehlt['name']}"
    return gewaehlt["staffel_id"], tabellen[gewaehlt["staffel_id"]], gewaehlt, hinweis


# ---------------------------------------------------------------- Tabelle lesen

class TabellenLeser(HTMLParser):
    """Liest die Zeilen der Tabelle aus der Antwort von fussball.de (nur Standardbibliothek)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.zeilen = []
        self.staffel_id = ""
        self.zeile = None      # aktuelle Zeile
        self.zelle = None      # aktuelle Zelle
        self.im_namen = False
        self.tiefe_namen = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        klassen = (a.get("class") or "").split()
        if tag == "a" and a.get("href"):
            m = re.search(r"/staffel/([0-9A-Z]+-G)", a["href"])
            if m and not self.staffel_id:
                self.staffel_id = m.group(1)
        if tag == "tr":
            self.zeile = {"klassen": klassen, "zellen": [], "kopf": "thead" in klassen}
        elif self.zeile is None:
            return
        elif tag in ("td", "th"):
            self.zelle = {"klassen": klassen, "text": "", "href": "", "bild": "", "symbol": ""}
            self.zeile["zellen"].append(self.zelle)
        elif self.zelle is not None:
            if tag == "a" and a.get("href") and not self.zelle["href"]:
                self.zelle["href"] = a["href"]
            elif tag == "img" and a.get("src") and not self.zelle["bild"]:
                self.zelle["bild"] = a["src"]
            elif tag == "span" and not self.zelle["symbol"]:
                s = [k for k in klassen if k.startswith("icon-")]
                if s:
                    self.zelle["symbol"] = s[0][5:]
            if tag == "div" and "club-name" in klassen:
                self.im_namen = True
                self.zelle["name"] = ""

    def handle_endtag(self, tag):
        if tag == "div" and self.im_namen:
            self.im_namen = False
        elif tag in ("td", "th"):
            self.zelle = None
        elif tag == "tr" and self.zeile is not None:
            if not self.zeile["kopf"] and self.zeile["zellen"]:
                self.zeilen.append(self.zeile)
            self.zeile = None
            self.zelle = None

    def handle_data(self, data):
        if self.zelle is not None:
            self.zelle["text"] += data
            if self.im_namen:
                self.zelle["name"] = self.zelle.get("name", "") + data


def sauber(t):
    t = (t or "").replace("​", "").replace("\xa0", " ")
    return re.sub(r"\s+", " ", t).strip()


def zahl(t):
    t = sauber(t)
    return int(t) if re.fullmatch(r"-?\d+", t) else None


KUERZEL = re.compile(r"\s+(oW|zg\.|SW)$")


def tabelle_lesen(html):
    """Macht aus der Antwort eine Liste von Zeilen. Liefert (staffel_id, zeilen)."""
    leser = TabellenLeser()
    leser.feed(html)
    zeilen = []
    for z in leser.zeilen:
        c = z["zellen"]
        if len(c) < 10:
            continue
        name = sauber(c[2].get("name") or c[2]["text"])
        kuerzel = ""
        m = KUERZEL.search(name)
        if m:
            kuerzel, name = m.group(1), name[:m.start()].strip()
        team = re.search(r"/team-id/([0-9A-Z]+)", c[2]["href"])
        logo = re.search(r"/id/([0-9A-Z]+)", c[2]["bild"])
        tore = re.fullmatch(r"(\d+)\s*:\s*(\d+)", sauber(c[7]["text"]))
        zeilen.append({
            "platz": zahl(sauber(c[1]["text"]).rstrip(".")),
            "name": name,
            "kuerzel": kuerzel,
            "team_id": team.group(1) if team else "",
            "logo": logo.group(1) if logo else "",
            "spiele": zahl(c[3]["text"]),
            "g": zahl(c[4]["text"]),
            "u": zahl(c[5]["text"]),
            "v": zahl(c[6]["text"]),
            "tore": tore.group(1) if tore else None,
            "gegentore": tore.group(2) if tore else None,
            "diff": zahl(c[8]["text"]),
            "punkte": zahl(c[9]["text"]),
            "trend": c[0]["symbol"],
            "aufstieg": "row-promotion" in z["klassen"],
            "abstieg": "row-relegation" in z["klassen"],
            "relegation": "row-promotion-playoff" in z["klassen"] or "row-relegation-playoff" in z["klassen"],
            "eigene": "own" in z["klassen"],
        })
    for z in zeilen:
        for k in ("tore", "gegentore"):
            z[k] = int(z[k]) if z[k] is not None else None
    return leser.staffel_id, zeilen


# ---------------------------------------------------------------- Plausibilitaet (Schritt T4)

def slug(t):
    t = t.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def pruefen(zeilen, team_id, wettbewerb, altersklasse, alt=None):
    """Prueft eine gelesene Tabelle, bevor sie gespeichert wird.

    Liefert (fehler, hinweise). Bei einem Fehler wird nichts gespeichert, die alte Tabelle bleibt stehen.
    Hinweise sind Auffaelligkeiten, die echt sein koennen (Punktabzug, zurueckgezogene Mannschaft)."""
    fehler, hinweise = [], []

    # 1. Richtige Staffel: Meisterschaft der passenden Altersklasse
    if not wettbewerb:
        fehler.append("Staffel nicht als Meisterschaft der Mannschaft bestaetigt")
    else:
        # Die Adresse der Staffel endet bei fussball.de auf '-<mannschaftsart>-saison<jjjj>',
        # z. B. '...-bezirksliga-herren-saison2627' oder '...-a-junioren-kreisliga-a-junioren-saison2627'
        erwartet = f"-{slug(altersklasse)}-saison"
        if erwartet not in wettbewerb.get("adresse", ""):
            fehler.append(f"Staffel '{wettbewerb['name']}' gehoert nicht zur Altersklasse {altersklasse}")

    # 2. Umfang und eigene Zeile
    if len(zeilen) < 3:
        fehler.append(f"nur {len(zeilen)} Mannschaften in der Tabelle")
    eigene = [z for z in zeilen if z["team_id"] == team_id]
    if len(eigene) != 1:
        fehler.append("unsere Mannschaft steht nicht genau einmal in der Tabelle")

    # 3. Jede Zeile vollstaendig und in sich stimmig
    felder = ("platz", "spiele", "g", "u", "v", "tore", "gegentore", "diff", "punkte")
    for z in zeilen:
        leer = [f for f in felder if z.get(f) is None]
        if leer or not z.get("name"):
            fehler.append(f"Zeile '{z.get('name') or '?'}' unvollstaendig ({', '.join(leer) or 'Name'})")
            continue
        if z["spiele"] != z["g"] + z["u"] + z["v"]:
            fehler.append(f"{z['name']}: Spiele {z['spiele']} passen nicht zu S/U/N {z['g']}/{z['u']}/{z['v']}")
        if z["diff"] != z["tore"] - z["gegentore"]:
            fehler.append(f"{z['name']}: Tordifferenz {z['diff']} passt nicht zu {z['tore']}:{z['gegentore']}")
        soll = 3 * z["g"] + z["u"]
        if z["punkte"] != soll:
            hinweise.append(f"{z['name']}: {z['punkte']} statt {soll} Punkte (Punktabzug oder Sonderwertung)")
        if z.get("kuerzel"):
            hinweise.append(f"{z['name']}: Kuerzel {z['kuerzel']}")
    if fehler:
        return fehler, hinweise

    # 4. Plaetze: beginnen bei 1, steigen nie, kein Platz hinter der Tabelle
    plaetze = [z["platz"] for z in zeilen]
    if plaetze[0] != 1 or any(b < a for a, b in zip(plaetze, plaetze[1:])) or plaetze[-1] > len(zeilen):
        fehler.append(f"Plaetze ungewoehnlich: {plaetze}")

    # 5. Tabelle als Ganzes: geschossene = kassierte Tore
    if sum(z["tore"] for z in zeilen) != sum(z["gegentore"] for z in zeilen):
        hinweise.append("Summe der Tore ungleich Summe der Gegentore (z. B. Wertung ohne Tore)")

    # 6. Vergleich mit dem letzten Stand derselben Staffel
    if alt and wettbewerb and alt.get("staffel_id") == wettbewerb["staffel_id"]:
        vorher = {z["team_id"]: z for z in alt.get("zeilen", [])}
        if eigene and team_id in vorher and eigene[0]["spiele"] < vorher[team_id]["spiele"]:
            hinweise.append(f"weniger Spiele als beim letzten Abruf ({vorher[team_id]['spiele']} -> {eigene[0]['spiele']})")
        if len(vorher) != len(zeilen):
            hinweise.append(f"Anzahl Mannschaften geaendert ({len(vorher)} -> {len(zeilen)})")
    return fehler, hinweise


# ---------------------------------------------------------------- Dateien

def json_lesen(pfad, leer):
    try:
        with open(pfad, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return leer


def json_schreiben(pfad, daten):
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    tmp = pfad + ".neu"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(daten, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, pfad)   # erst komplett schreiben, dann austauschen: nie eine halbe Datei


# ---------------------------------------------------------------- Mannschaften des Vereins (Schritt T6)

RELEVANT = re.compile(r"^(Herren(?! Ü)|[ABCD]-Junioren)\b")   # Altersklassen mit Tabelle


def vereinsmannschaften(verein_id):
    """Alle Mannschaften des Vereins bei fussball.de: {team_id: 'Art - Name'}."""
    html = laden(f"{BASIS}/ajax.club.teams/-/action/search/id/{verein_id}")
    liste = {}
    for tid, text in re.findall(r'<a[^>]*href="[^"]*/team-id/([0-9A-Z]+)[^"]*"[^>]*>(.*?)</a>', html, re.S):
        text = sauber(re.sub(r"<[^>]+>", " ", text))
        if text and tid not in liste:
            liste[tid] = text
    if not liste:
        raise RuntimeError("Mannschaftsliste des Vereins leer")
    return liste


# ---------------------------------------------------------------- Logos

def logos_holen(zeilen, saison):
    """Laedt Vereinslogos herunter. Die Seite zeigt sie dann von GitHub, nicht von fussball.de.

    Neues Logo (neuer Gegner, neue Staffel, neue Mannschaft): sofort laden.
    Vorhandenes Logo: einmal je Saison neu laden, falls ein Verein sein Wappen geaendert hat.
    Welches Logo in welcher Saison zuletzt geladen wurde, steht in logos/stand.json."""
    os.makedirs(LOGOS, exist_ok=True)
    stand_pfad = os.path.join(LOGOS, "stand.json")
    stand = json_lesen(stand_pfad, {})
    geaendert = False
    for z in zeilen:
        vid = z.get("logo")
        if not vid or not re.fullmatch(r"[0-9A-Z]+", vid):
            continue
        datei = os.path.join(LOGOS, vid + ".png")
        if os.path.exists(datei) and (not saison or stand.get(vid) == saison):
            continue
        try:
            time.sleep(1)
            req = urllib.request.Request(f"{BASIS}/export.media/-/action/getLogo/format/2/id/{vid}", headers=KOPF)
            with urllib.request.urlopen(req, timeout=60) as r:
                inhalt = r.read()
            if inhalt[:8] == b"\x89PNG\r\n\x1a\n" or inhalt[:3] == b"\xff\xd8\xff":
                alt = open(datei, "rb").read() if os.path.exists(datei) else None
                if inhalt != alt:
                    with open(datei, "wb") as f:
                        f.write(inhalt)
                    print("  Logo", "erneuert:" if alt else "neu:", z.get("name"))
                if saison:
                    stand[vid] = saison
                    geaendert = True
        except Exception as fehler:   # kein Logo ist kein Beinbruch: die Seite zeigt dann Initialen, naechster Lauf versucht es wieder
            print("  Logo nicht geladen:", vid, fehler)
    if geaendert:
        json_schreiben(stand_pfad, stand)


# ---------------------------------------------------------------- Ablauf

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modus", choices=["auto", "abend", "alle"], default="auto")
    ap.add_argument("--nur", help="nur diese Mannschaft (Name aus mannschaften.json)")
    ap.add_argument("--roh", action="store_true", help="Original-Antworten fuer Testfaelle speichern")
    args = ap.parse_args()

    jetzt = dt.datetime.now(ZEITZONE)
    heute = jetzt.date()
    liste = json_lesen(LISTE, None)
    if not liste:
        print("mannschaften.json fehlt oder ist kaputt")
        return 1
    mannschaften = liste["mannschaften"]

    modus = args.modus
    if modus == "auto":
        modus = "alle" if heute.weekday() == 0 else "abend"   # montags alle

    status = json_lesen(STATUS, {})
    status.setdefault("mannschaften", {})
    lauf = {"zeit": jetzt.isoformat(timespec="seconds"), "modus": modus, "fehler": ""}

    if args.nur:
        auswahl = [args.nur]
    elif modus == "alle":
        auswahl = list(mannschaften)
    else:
        try:
            gespielt = mannschaften_mit_punktspiel(liste["verein_id"], heute)
            auswahl = [k for k, m in mannschaften.items() if m["team_id"] in gespielt]
            lauf["punktspiele"] = auswahl
        except Exception as fehler:
            # Spielplan nicht lesbar: lieber alle holen als eine Tabelle verpassen
            lauf["fehler"] = f"Spielplan nicht lesbar ({fehler}), deshalb alle Mannschaften geholt"
            auswahl = list(mannschaften)
        time.sleep(PAUSE)
        # Nachholen (T7): Mannschaften mit Fehler oder seit 6 Tagen ohne Bestaetigung jeden Abend erneut
        # versuchen, damit die Seite nicht erst am naechsten Montag wieder eine frische Tabelle hat.
        nachholen = []
        for k in mannschaften:
            st = status.get("mannschaften", {}).get(k, {})
            try:
                alt_tage = (jetzt - dt.datetime.fromisoformat(st["bestaetigt"])).days
            except Exception:
                alt_tage = 99
            if k not in auswahl and (st.get("fehler") or alt_tage >= NACHHOLEN_AB_TAGEN):
                nachholen.append(k)
        if nachholen:
            auswahl += nachholen
            lauf["nachgeholt"] = nachholen

    print(f"{jetzt:%d.%m.%Y %H:%M} Modus {modus}: {len(auswahl)} Mannschaft(en) {', '.join(auswahl) or '-'}")

    ok = fehler_anzahl = pausen = 0
    for i, schluessel in enumerate(auswahl):
        m = mannschaften[schluessel]
        st = status["mannschaften"].setdefault(schluessel, {})
        st["letzter_versuch"] = jetzt.isoformat(timespec="seconds")
        if i:
            time.sleep(PAUSE)
        try:
            def roh(art, html, schluessel=schluessel):
                if args.roh:
                    os.makedirs(ROH, exist_ok=True)
                    with open(os.path.join(ROH, f"{schluessel}-{art}.html"), "w", encoding="utf-8") as f:
                        f.write(html)
            staffel_id, zeilen, wettbewerb, hinweis = richtige_tabelle(m["team_id"], roh)
            pfad = os.path.join(DATEN, f"{schluessel}.json")
            fehler, hinweise = pruefen(zeilen, m["team_id"], wettbewerb, m["altersklasse"], json_lesen(pfad, None))
            if hinweis:
                hinweise.insert(0, hinweis)
            if fehler:
                raise RuntimeError("Pruefung: " + "; ".join(fehler[:3]))
            eigene = [z for z in zeilen if z["team_id"] == m["team_id"]]
            json_schreiben(pfad, {
                "mannschaft": m["name"],
                "team_id": m["team_id"],
                "staffel_id": staffel_id,
                "staffel": wettbewerb["name"] if wettbewerb else "",
                "saison": wettbewerb["saison"] if wettbewerb else "",
                "staffel_adresse": wettbewerb["adresse"] if wettbewerb else "",
                "abgerufen": jetzt.isoformat(timespec="seconds"),
                "hinweise": hinweise,
                "zeilen": zeilen,
            })
            st["hinweise"] = hinweise
            st.pop("hinweis", None)
            logos_holen(zeilen, wettbewerb["saison"] if wettbewerb else "")
            st["letzter_erfolg"] = jetzt.isoformat(timespec="seconds")
            st["bestaetigt"] = st["letzter_erfolg"]   # Stand ist aktuell (fuer den Rueckfall auf der Seite, T7)
            st["fehler"] = ""
            st.pop("pause", None)
            st.pop("pause_seit", None)
            ok += 1
            print(f"  ok      {m['name']}: {len(zeilen)} Mannschaften, Platz {eigene[0]['platz']}"
                  f" ({wettbewerb['name']}){' - ' + '; '.join(hinweise) if hinweise else ''}")
        except Pause as grund:
            # Pause ist kein Fehler: letzte Tabelle bleibt, kein Alarm. Dauert sie ungewoehnlich lange, meldet T6.
            st["pause"] = str(grund)
            st.pop("fehler_seit", None)
            st.setdefault("pause_seit", jetzt.isoformat(timespec="seconds"))
            st["bestaetigt"] = jetzt.isoformat(timespec="seconds")
            st["fehler"] = ""
            pausen += 1
            tage = (jetzt - dt.datetime.fromisoformat(st["pause_seit"])).days
            print(f"  PAUSE   {m['name']}: {grund} (seit {tage} Tagen), letzte Tabelle bleibt stehen")
        except Exception as fehler:
            st["fehler"] = str(fehler)[:300]
            st.setdefault("fehler_seit", jetzt.isoformat(timespec="seconds"))
            fehler_anzahl += 1
            print(f"  FEHLER  {m['name']}: {fehler}")
        else:
            st.pop("fehler_seit", None)

    lauf["ok"], lauf["pause"], lauf["fehlgeschlagen"] = ok, pausen, fehler_anzahl

    # ---- Meldungen fuer das Sammelpostfach (Schritt T6). Der Ablauf bei GitHub setzt daraus den
    #      Text der Aenderung (STOERUNG / WIEDER OK / HINWEIS), den der Flow in Office 365 liest.
    stoerung = []
    for k, st in status["mannschaften"].items():
        if k not in mannschaften or not st.get("fehler_seit"):
            continue
        dauer = jetzt - dt.datetime.fromisoformat(st["fehler_seit"])
        if dauer >= dt.timedelta(hours=STOERUNG_AB_STUNDEN):
            stoerung.append(f"{mannschaften[k]['name']} seit {int(dauer.total_seconds() // 3600)} Std.: {st['fehler']}")
    hinweise = list(status.get("hinweise_verein", []))
    if modus == "alle" and not args.nur:
        time.sleep(PAUSE)
        try:
            verein = vereinsmannschaften(liste["verein_id"])
            bekannt = {m["team_id"] for m in mannschaften.values()} | set(liste.get("ignorieren", {}))
            neu = []
            # Neue Mannschaft nur melden, wenn sie eine Meisterschaft spielt. Hallen-, Turnier- und
            # Pokal-Eintraege (fussball.de legt dafuer eigene "Mannschaften" an) still uebergehen;
            # nach UEBERGANGEN_TAGE noch einmal pruefen (neue Mannschaft vor Saisonbeginn).
            uebergangen = dict(status.get("uebergangen") or {})
            for tid, t in verein.items():
                if not RELEVANT.match(t) or tid in bekannt:
                    continue
                alt = uebergangen.get(tid)
                if alt and (heute - dt.date.fromisoformat(alt["geprueft"])).days < UEBERGANGEN_TAGE:
                    continue
                time.sleep(PAUSE)
                try:
                    wettbewerbe, _ = wettbewerbe_holen(tid)
                except Exception as fehler:
                    neu.append(f"neue Mannschaft bei fussball.de: {t} (nicht pruefbar: {str(fehler)[:60]})")
                    continue
                if any(w["art"] == "Meisterschaft" for w in wettbewerbe):
                    uebergangen.pop(tid, None)
                    neu.append(f"neue Mannschaft bei fussball.de: {t}")
                else:
                    uebergangen[tid] = {"name": t, "geprueft": heute.isoformat(),
                                        "wettbewerbe": [w["name"] for w in wettbewerbe][:3]}
                    print("  uebergangen (keine Meisterschaft):", t)
            status["uebergangen"] = {k: v for k, v in uebergangen.items() if k in verein and k not in bekannt}
            weg = [f"{m['name']} steht nicht mehr in der Mannschaftsliste des Vereins (abgemeldet oder neue Nummer?)"
                   for m in mannschaften.values() if m["team_id"] not in verein]
            hinweise = sorted(neu + weg)
            status["hinweise_verein"] = hinweise
        except Exception as fehler:
            print("  Mannschaftsliste des Vereins nicht lesbar:", fehler)
    for k, st in status["mannschaften"].items():
        if k in mannschaften and st.get("pause_seit"):
            tage = (jetzt - dt.datetime.fromisoformat(st["pause_seit"])).days
            if tage > PAUSE_HOECHSTENS_TAGE:
                hinweise.append(f"{mannschaften[k]['name']}: seit {tage} Tagen keine laufende Meisterschaft bei fussball.de")
    # Der Wochenvergleich (vergleich/) laeuft montags nach diesem Abruf. Bleibt er aus, faellt es hier auf.
    # Text ohne Tageszahl, damit nur eine Mail kommt und nicht jeden Tag eine neue.
    try:
        letzter = json_lesen(VERGLEICH, {}).get("geprueft", "")[:10]
        if letzter and (heute - dt.date.fromisoformat(letzter)).days > VERGLEICH_HOECHSTENS_TAGE:
            hinweise.append(f"Wochenvergleich mit fussball.de ist seit {dt.date.fromisoformat(letzter):%d.%m.%Y} nicht mehr gelaufen")
    except ValueError:
        pass
    status["stoerung"] = bool(stoerung)
    status["stoerung_text"] = "; ".join(stoerung)[:400]
    status["hinweise"] = sorted(hinweise)
    status["_hinweis"] = ("stoerung = true: mindestens eine Tabelle laesst sich seit mehr als 24 Stunden nicht holen. "
                          "hinweise: neue oder verschwundene Mannschaften, ungewoehnlich lange Pause. "
                          "Der Flow in Office 365 meldet beides an das Sammelpostfach der Abteilungsleitung. "
                          "letzter_lauf.zeit aendert sich bei jedem Lauf und dient als Lebenszeichen fuer den Waechter.")
    for z in stoerung + hinweise:
        print("  MELDUNG", z)
    status["letzter_lauf"] = lauf
    json_schreiben(STATUS, status)
    print(f"fertig: {ok} ok, {pausen} Pause, {fehler_anzahl} Fehler")
    # Nur wenn gar nichts geklappt hat (auch keine Pause), gilt der Lauf als gescheitert (dann meldet auch GitHub)
    return 1 if auswahl and ok == 0 and pausen == 0 else 0


if __name__ == "__main__":
    sys.exit(main())
