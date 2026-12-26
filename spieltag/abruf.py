"""Holt die Spiele aller Mannschaften der Fussballabteilung fuer den Spieltag-Kalender.

Laeuft automatisch bei GitHub (.github/workflows/spieltag.yml).
Quelle: der Vereinsspielplan bei fussball.de, abgefragt ueber einen Datumsbereich
(diese Woche plus die naechsten Wochen). Er haengt nicht an der Saison.
Ergebnisse werden nicht gelesen (bei fussball.de verschluesselt).

Schreibt:
  spieltag/spiele.json  - die Termine fuer die Seite (Startseite, diese Woche plus 4 weitere)
  spieltag/je_mannschaft/<name>.json - die naechsten Spiele je Mannschaft fuer die Mannschaftsseiten,
                          bis 16 Wochen voraus (Namen und Nummern aus tabellen/mannschaften.json,
                          Mannschaften ohne Tabelle aus mannschaftsseiten in spieltag/mannschaften.json;
                          Eintraege mit art = Sammelliste je Altersklasse, z. B. f-jugend, seit 07.12.2026)
  spieltag/je_mannschaft/_weiter.json - Zwischenspeicher fuer die Wochen nach dem Kalender-Zeitraum,
                          einmal am Tag geholt
  spieltag/status.json  - ob der letzte Abruf geklappt hat (liest auch der Stoerungs-Flow in Office 365)
  spieltag/logos/       - Vereinslogos, hier zwischengespeichert

Klappt der Abruf nicht, bleiben die alten Termine stehen und status.json meldet den Fehler.
"""
import datetime as dt
import html
import json
import os
import re
import sys
import time
import urllib.request
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

VEREIN_ID = "00ES8GN80K000068VV0AG08LVUPGND5I"  # TSV Grossenkneten bei fussball.de
WOCHEN = 5           # diese Woche plus 4 weitere
WEITER_WOCHEN = 16   # so weit voraus fuer die Mannschaftsseiten (Winter- und Sommerpause ueberbruecken)
SEITE = 100          # Spiele je Abfrage (fussball.de blaettert dann weiter)
BASIS = "https://www.fussball.de"
ZEITZONE = ZoneInfo("Europe/Berlin")

ORDNER = os.path.dirname(os.path.abspath(__file__))
LOGOS = os.path.join(ORDNER, "logos")
SPIELE = os.path.join(ORDNER, "spiele.json")
STATUS = os.path.join(ORDNER, "status.json")
JE = os.path.join(ORDNER, "je_mannschaft")
WEITER = os.path.join(JE, "_weiter.json")
TURNIERZEITEN = os.path.join(ORDNER, "turnierzeiten.json")
TURNIER_FRISCH = dt.timedelta(hours=8)  # so lange gilt eine geholte Turnierzeit, dann neu holen
TABELLEN_LISTE = os.path.join(ORDNER, "..", "tabellen", "mannschaften.json")

KOPF = {
    "User-Agent": "Mozilla/5.0 (TSV Grossenkneten Homepage; Spieltag-Kalender)",
    "Accept": "application/json, text/html;q=0.9",
    "Accept-Language": "de-DE,de;q=0.9",
}


# ---------------------------------------------------------------- kleines HTML-Gerüst

class Knoten:
    def __init__(self, tag, attrs, eltern=None):
        self.tag, self.attrs, self.eltern = tag, dict(attrs), eltern
        self.kinder = []

    @property
    def klassen(self):
        return (self.attrs.get("class") or "").split()

    def text(self):
        teile = []
        for k in self.kinder:
            teile.append(k if isinstance(k, str) else k.text())
        return "".join(teile)

    def alle(self, tag=None, klasse=None):
        for k in self.kinder:
            if isinstance(k, str):
                continue
            if (tag is None or k.tag == tag) and (klasse is None or klasse in k.klassen):
                yield k
            yield from k.alle(tag, klasse)

    def erstes(self, tag=None, klasse=None):
        return next(self.alle(tag, klasse), None)


class Baumbauer(HTMLParser):
    LEER = {"br", "img", "hr", "input", "meta", "link", "source", "col", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.wurzel = Knoten("wurzel", {})
        self.aktuell = self.wurzel

    def handle_starttag(self, tag, attrs):
        k = Knoten(tag, attrs, self.aktuell)
        self.aktuell.kinder.append(k)
        if tag not in self.LEER:
            self.aktuell = k

    def handle_startendtag(self, tag, attrs):
        self.aktuell.kinder.append(Knoten(tag, attrs, self.aktuell))

    def handle_endtag(self, tag):
        k = self.aktuell
        while k is not self.wurzel and k.tag != tag:
            k = k.eltern
        if k is not self.wurzel:
            self.aktuell = k.eltern

    def handle_data(self, data):
        self.aktuell.kinder.append(data)


def baum(text):
    b = Baumbauer()
    b.feed(text)
    return b.wurzel


def sauber(t):
    t = (t or "").replace("​", "").replace("\xa0", " ")
    return re.sub(r"\s+", " ", t).strip()


def vergleich(t):
    """Name fuer den Vergleich mit den Regeln: klein, ss statt ß, Ü als ue, ohne Sonderzeichen-Abstaende."""
    t = sauber(t).lower().replace("ß", "ss")
    return t


# ---------------------------------------------------------------- fussball.de abfragen

def laden(url, roh=False, versuche=3):
    letzter = None
    for i in range(versuche):
        try:
            req = urllib.request.Request(url, headers=KOPF)
            with urllib.request.urlopen(req, timeout=60) as r:
                daten = r.read()
            return daten if roh else daten.decode("utf-8")
        except Exception as fehler:  # kurz warten und noch einmal
            letzter = fehler
            time.sleep(5 * (i + 1))
    raise letzter


def spielplan_html(von, bis):
    """Alle Seiten des Vereinsspielplans fuer den Zeitraum, als Liste von HTML-Stuecken."""
    stuecke = []
    offset = 0
    for _ in range(30):
        url = (f"{BASIS}/ajax.club.matchplan/-/id/{VEREIN_ID}/mime-type/JSON/mode/PAGE/show-filter/false"
               f"/max/{SEITE}/datum-von/{von}/datum-bis/{bis}/match-type/-1/show-venues/checked/offset/{offset}")
        antwort = json.loads(laden(url))
        if not antwort.get("success"):
            raise RuntimeError("fussball.de meldet keinen Erfolg (success=false)")
        stuecke.append(antwort.get("html") or "")
        if antwort.get("final", True):
            break
        offset += SEITE
    return stuecke


# ---------------------------------------------------------------- Spielplan lesen

KOPFZEILE = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})(?:\s*-\s*(\d{1,2}:\d{2}))?")


def mannschaft_lesen(td):
    a = td.erstes("a")
    href = (a.attrs.get("href") if a else "") or ""
    logo = ""
    for k in td.alle():
        logo = k.attrs.get("data-responsive-image") or k.attrs.get("src") or ""
        if "getLogo" in logo:
            break
        logo = ""
    verein = re.search(r"/id/([0-9A-Z]+)", logo)
    team = re.search(r"/team-id/([0-9A-Z]+)", href)
    name_k = td.erstes(klasse="club-name")
    return {
        "name": sauber(name_k.text() if name_k else td.text()),
        "verein_id": verein.group(1) if verein else "",
        "team_id": team.group(1) if team else "",
        "link": href.split("?")[0] if href.startswith("http") else (BASIS + href if href.startswith("/") else ""),
    }


def spiele_lesen(stueck):
    w = baum(stueck)
    tabelle = w.erstes("table")
    if tabelle is None or "datum" not in sauber(tabelle.text()).lower():
        raise RuntimeError("Spielplan-Tabelle nicht gefunden – fussball.de hat den Aufbau vermutlich geändert")
    tbody = tabelle.erstes("tbody")
    spiele = []
    kopf = None
    aktuell = None
    for tr in (tbody.alle("tr") if tbody else []):
        k = tr.klassen
        if "row-headline" in k:
            text = sauber(tr.text())
            teile = [t.strip() for t in text.split("|")]
            m = KOPFZEILE.search(teile[0])
            if not m:
                raise RuntimeError("Datum nicht lesbar: " + text[:80])
            tag, monat, jahr, zeit = m.groups()
            kopf = {
                "datum": f"{jahr}-{monat}-{tag}",
                "zeit": zeit or "",
                "art": teile[1] if len(teile) > 1 else "",
                "wettbewerb": " | ".join(teile[2:]) if len(teile) > 2 else "",
            }
            aktuell = None
            continue
        if "row-competition" in k:
            continue
        if "row-venue" in k:
            if aktuell is not None:
                aktuell["ort"] = sauber(tr.text())
            continue
        vereine = [td for td in tr.alle("td") if "column-club" in td.klassen]
        if len(vereine) == 2 and kopf:
            heim, gast = mannschaft_lesen(vereine[0]), mannschaft_lesen(vereine[1])
            info = ""
            link = ""
            score = next((td for td in tr.alle("td") if "column-score" in td.klassen), None)
            if score is not None:
                it = score.erstes(klasse="info-text")
                info = sauber(it.text()) if it else ""
                a = score.erstes("a")
                if a and a.attrs.get("href"):
                    link = a.attrs["href"].split("?")[0]
                    if link.startswith("/"):
                        link = BASIS + link
            aktuell = dict(kopf, heim=heim, gast=gast, info=info, link=link, ort="")
            spiele.append(aktuell)
    return spiele


# ---------------------------------------------------------------- zuordnen

def laden_json(name):
    with open(os.path.join(ORDNER, name), encoding="utf-8") as f:
        return json.load(f)


def ist_unser(m):
    return m["verein_id"] == VEREIN_ID or "grossenkneten" in vergleich(m["name"])


# Wettbewerbe ohne Meisterschaft: fuer sie legt fussball.de oft eigene "Mannschaften" an (Halle, Turnier).
# Findet sich dafuer keine Regel, wird das still behandelt (keine Hinweis-Mail), siehe unbekannt_melden().
NEBENBEI = re.compile(r"turnier|futsal|halle|festival|spielfest|freundschaft|testspiel|pokal|cup", re.I)


def mannschaft_zuordnen(art, name, regeln, art_namen, unbekannt, wettbewerb=""):
    v = vergleich(name)
    for r in regeln:
        if r.get("art") and r["art"] != art:
            continue
        if r.get("muster") and not re.search(r["muster"], v):
            continue
        return {"name": r["name"], "reihenfolge": r.get("reihenfolge", 50)}
    # Nur melden, wenn die Mannschaft eine Meisterschaft spielt (neue Mannschaft, Umbenennung zur Saison).
    # Hallen-, Turnier-, Freundschafts- und Pokaleintraege: still unter der Altersklasse zeigen.
    if NEBENBEI.search(wettbewerb or ""):
        unbekannt.add(f"still: {art} | {name}")
    else:
        unbekannt.add(f"{art} | {name}")
    return {"name": art_namen.get(art) or art or name, "reihenfolge": 60}


def stadt_aus_ort(ort):
    m = re.search(r"\b\d{5}\s+([^,]+)$", ort or "")
    if not m:
        return ""
    stadt = re.sub(r"\s*\(.*?\)", "", m.group(1)).strip()
    return stadt


def ort_kennzeichnen(spiel, wir_heim, orte):
    ort = spiel.get("ort") or ""
    v = vergleich(ort)
    for o in orte:
        if re.search(o["muster"], v):
            if wir_heim or o.get("immer_heim"):
                return {"heim": True, "text": o["heim"], "eigen": o["heim"]}
            return {"heim": False, "text": "Auswärts in " + o.get("ort", ""), "eigen": o["heim"]}
    if not ort:
        return {"heim": wir_heim, "text": "Heimspiel" if wir_heim else "Auswärts"}
    stadt = stadt_aus_ort(ort)
    return {"heim": False, "text": ("Auswärts in " + stadt) if stadt else "Auswärts"}


def status_text(info):
    if not info:
        return ""
    m = re.match(r"(\d{2}\.\d{2}\.)\d{4}(?:\s+(\d{1,2}:\d{2}))?", info)
    if m:
        return "Verlegt auf " + m.group(1) + (" " + m.group(2) + " Uhr" if m.group(2) else "")
    if info.lower() in ("o.e.", "o. e."):
        return ""
    if "absetz" in info.lower():
        return "Abgesagt"
    return info


TURNIER = re.compile(r"turnier|futsal|hallen|festival|spielfest", re.I)


def termine_bauen(spiele, regeln, art_namen, orte, unbekannt):
    einzel = []
    paare = []
    for s in spiele:
        wir_heim, wir_gast = ist_unser(s["heim"]), ist_unser(s["gast"])
        if not (wir_heim or wir_gast):
            continue
        paare.append((s, wir_heim, wir_gast))
        if wir_heim and wir_gast and TURNIER.search(s["wettbewerb"]):
            # Turnierspiel zweier eigener Mannschaften: auch aus Sicht der Gastmannschaft zaehlen,
            # sonst fehlt es auf deren Turnierkarte (Stefan 26.12.2026). Einzelspiele bleiben eine Karte.
            paare.append((s, False, True))
    for s, wir_heim, wir_gast in paare:
        unser = s["heim"] if wir_heim else s["gast"]
        gegner = s["gast"] if wir_heim else s["heim"]
        mannschaft = mannschaft_zuordnen(s["art"], unser["name"], regeln, art_namen, unbekannt, s["wettbewerb"])
        gegner_info = {"name": gegner["name"], "logo": gegner["verein_id"], "team": gegner["team_id"]}
        if ist_unser(gegner):  # zwei eigene Mannschaften gegeneinander
            m2 = mannschaft_zuordnen(s["art"], gegner["name"], regeln, art_namen, unbekannt, s["wettbewerb"])
            gegner_info["name"] = m2["name"]
        einzel.append({
            "datum": s["datum"], "zeit": s["zeit"], "art": s["art"], "wettbewerb": s["wettbewerb"],
            "mannschaft": mannschaft["name"], "reihenfolge": mannschaft["reihenfolge"],
            "fd_name": unser["name"], "team_id": unser["team_id"], "logo": unser["verein_id"],
            "gegner": gegner_info, "wir_heim": wir_heim,
            "ort_kennzeichen": ort_kennzeichnen(s, wir_heim, orte),
            "ort": s.get("ort", ""), "status": status_text(s["info"]), "link": s["link"],
        })

    # Turniere: gleicher Tag, gleiche Mannschaft, gleicher Wettbewerb, gleicher Ort -> eine Karte
    gruppen = {}
    reihenfolge = []
    for e in einzel:
        turnier = TURNIER.search(e["wettbewerb"])
        schluessel = (e["datum"], e["fd_name"], e["wettbewerb"], e["ort"]) if turnier else id(e)
        if schluessel not in gruppen:
            gruppen[schluessel] = []
            reihenfolge.append(schluessel)
        gruppen[schluessel].append(e)

    termine = []
    for sch in reihenfolge:
        g = gruppen[sch]
        e = dict(g[0])
        if len(g) > 1 or TURNIER.search(e["wettbewerb"]):
            zeiten = sorted(x["zeit"] for x in g if x["zeit"])
            gegner, gesehen = [], set()
            for x in g:
                if x["gegner"]["name"] not in gesehen:
                    gesehen.add(x["gegner"]["name"])
                    gegner.append(x["gegner"])
            # Turnier an einem unserer Orte (z. B. Halle in Huntlosen) zaehlt als Heim, egal wie wir gelistet sind
            eigen = next((x["ort_kennzeichen"].get("eigen") for x in g if x["ort_kennzeichen"].get("eigen")), "")
            if eigen:
                kennz = {"heim": True, "text": eigen}
            else:
                heim = sum(1 for x in g if x["ort_kennzeichen"]["heim"]) * 2 >= len(g)
                kennz = next((x["ort_kennzeichen"] for x in g if x["ort_kennzeichen"]["heim"] == heim), e["ort_kennzeichen"])
            status = g[0]["status"] if all(x["status"] == g[0]["status"] for x in g) else ""
            e.update({
                "turnier": True, "spiele": len(g), "zeit": zeiten[0] if zeiten else "",
                "bis": zeiten[-1] if len(zeiten) > 1 else "", "gegner": gegner,
                "ort_kennzeichen": kennz, "status": status,
            })
        else:
            e["turnier"] = False
        e.pop("wir_heim", None)
        e["ort_kennzeichen"] = {"heim": e["ort_kennzeichen"]["heim"], "text": e["ort_kennzeichen"]["text"]}
        termine.append(e)

    termine.sort(key=lambda t: (t["datum"], t["zeit"] or "99:99", t["reihenfolge"]))
    return termine


# ---------------------------------------------------------------- Turnierzeiten (Stefan 12.12.2026)
# Bei Turnieren zeigt die Kachel die Zeit des ganzen Turniers (erstes bis letztes Spiel, Anpfiff), nicht nur
# unsere Spiele. fussball.de nennt keine Turnierzeit; der Vereinsspielplan zeigt nur unsere Spiele. Darum holen
# wir fuer jedes Turnier die Spielplaene aller Gegner an diesem Tag: In einer Turniergruppe spielt jedes Spiel
# mindestens ein Gegner von uns, zusammen ergeben sie also alle Spiele. Klappt das nicht oder passt es nicht
# zusammen, bleibt die Kachel bei unseren Zeiten (zeit/bis). Ergebnisse werden TURNIER_FRISCH lang gemerkt.

def team_spielplan_html(team_id, datum):
    """Spielplan einer (fremden) Mannschaft an einem Tag, als HTML im Aufbau des Vereinsspielplans."""
    url = (f"{BASIS}/ajax.team.matchplan/-/mime-type/JSON/mode/PAGE/prev-season-allowed/false/team-id/{team_id}"
           f"/match-type/-1/max/{SEITE}/datum-von/{datum}/datum-bis/{datum}/show-venues/checked/offset/0")
    antwort, _ = json.JSONDecoder().raw_decode(laden(url, versuche=2).strip())
    if not antwort.get("success"):
        raise RuntimeError("fussball.de meldet keinen Erfolg (Mannschaftsspielplan)")
    return antwort.get("html") or ""


def turnier_schluessel(t):
    return "|".join([t["datum"], t.get("wettbewerb", ""), t.get("ort", ""), t.get("team_id") or t.get("fd_name", "")])


def turnierzeit_holen(t, team_holen):
    """Erstes und letztes Spiel (Anpfiff) des ganzen Turniers, oder None, wenn es nicht sicher passt."""
    teams = []
    for g in t.get("gegner") or []:
        if g.get("team") and g["team"] not in teams:
            teams.append(g["team"])
    if not teams:
        return None
    gesehen = {}
    befund = []  # fuer das Protokoll, falls es nicht passt
    for team in teams:
        stueck = team_holen(team, t["datum"])
        if not stueck.strip():
            befund.append(team[:6] + ": leer")
            continue
        try:
            spiele = spiele_lesen(stueck)
        except RuntimeError as fehler:  # z. B. keine Tabelle, wenn die Mannschaft an dem Tag doch nicht spielt
            befund.append(team[:6] + ": " + str(fehler)[:60] + " | " + re.sub(r"\s+", " ", stueck)[:300])
            continue
        befund.append(team[:6] + f": {len(spiele)} Spiele " + "; ".join(
            f"{s['datum']} {s['zeit']} [{s['wettbewerb']}] [{s.get('ort', '')[:25]}]" for s in spiele[:2]))
        for s in spiele:
            # Im Spielplan einer Mannschaft fehlt der Wettbewerb oft (leer); dann zaehlen Tag und Halle.
            # Steht noch keine Halle fest (Kinderturniere weit voraus), zaehlt der Tag: ein Gegner spielt
            # an einem Tag nur ein Turnier; die Pruefung unten faengt Ausreisser ab.
            if s["datum"] != t["datum"] or not s["zeit"]:
                continue
            if s["wettbewerb"] and s["wettbewerb"] != t.get("wettbewerb"):
                continue
            if t.get("ort") and s.get("ort") and s["ort"] != t["ort"]:
                continue
            schluessel = s["link"] or (s["zeit"], s["heim"]["name"], s["gast"]["name"])
            gesehen[schluessel] = s["zeit"]
    if not gesehen:
        print("  Befund:", " || ".join(befund)[:1500])
        return None
    zeiten = sorted(set(gesehen.values()) | {z for z in (t.get("zeit"), t.get("bis")) if z})
    von, bis = zeiten[0], zeiten[-1]
    # Plausibel? Unsere Spiele muessen im Turnier liegen, und es muessen mehr Spiele sein als nur unsere.
    if not (von <= (t.get("zeit") or von) and bis >= (t.get("bis") or t.get("zeit") or bis)):
        return None
    if len(gesehen) < (t.get("spiele") or 1):
        print("  Befund: zu wenige Spiele", len(gesehen), zeiten)
        return None
    return {"von": von, "bis": bis, "spiele": len(gesehen)}


def turnierzeiten_ergaenzen(listen, jetzt, team_holen, merker=None):
    """Traegt turnier_von / turnier_bis (Anpfiff erstes und letztes Spiel) in alle Turnier-Termine ein."""
    merker = merker if merker is not None else (json_lesen(TURNIERZEITEN) or {})
    heute = jetzt.date().isoformat()
    neu = {}
    for termine in listen:
        for t in termine:
            if not t.get("turnier"):
                continue
            k = turnier_schluessel(t)
            alt = merker.get(k) or neu.get(k)
            frisch = alt and alt.get("geholt") and dt.datetime.fromisoformat(alt["geholt"]) > jetzt - TURNIER_FRISCH
            if not frisch and k not in neu:
                try:
                    ergebnis = turnierzeit_holen(t, team_holen)
                    alt = dict(ergebnis, geholt=jetzt.isoformat(timespec="minutes")) if ergebnis else \
                        {"geholt": jetzt.isoformat(timespec="minutes")}
                    print("Turnier", t["datum"], t.get("mannschaft"), "->",
                          (ergebnis["von"] + "-" + ergebnis["bis"] + f" ({ergebnis['spiele']} Spiele)") if ergebnis
                          else "nicht sicher, bleibt bei unseren Zeiten")
                except Exception as fehler:  # alter Stand bleibt, beim naechsten Lauf neu versuchen
                    print("HINWEIS: Turnierzeit nicht geholt:", t["datum"], t.get("mannschaft"), fehler)
            if alt:
                neu[k] = alt
            if alt and alt.get("von"):
                t["turnier_von"], t["turnier_bis"] = alt["von"], alt["bis"]
            else:
                t.pop("turnier_von", None)
                t.pop("turnier_bis", None)
        termine.sort(key=lambda t: (t["datum"], t.get("turnier_von") or t["zeit"] or "99:99", t.get("reihenfolge", 50)))
    return {k: v for k, v in neu.items() if k[:10] >= heute}


# ---------------------------------------------------------------- Logos

def logos_holen(termine):
    os.makedirs(LOGOS, exist_ok=True)
    ids = set()
    for t in termine:
        ids.add(t["logo"])
        for g in (t["gegner"] if isinstance(t["gegner"], list) else [t["gegner"]]):
            ids.add(g["logo"])
    vorhanden = set()
    for vid in sorted(i for i in ids if i):
        datei = os.path.join(LOGOS, vid + ".png")
        if not os.path.exists(datei):
            try:
                inhalt = laden(f"{BASIS}/export.media/-/action/getLogo/format/2/id/{vid}", roh=True, versuche=2)
                if inhalt[:8] == b"\x89PNG\r\n\x1a\n" or inhalt[:3] == b"\xff\xd8\xff":
                    with open(datei, "wb") as f:
                        f.write(inhalt)
            except Exception as fehler:
                print("Logo nicht geladen:", vid, fehler)
        if os.path.exists(datei):
            vorhanden.add(vid)
    # Logos bleiben liegen (Zwischenspeicher). Nur sehr alte, ungenutzte nach 400 Tagen aufraeumen.
    grenze = time.time() - 400 * 86400
    for datei in os.listdir(LOGOS):
        pfad = os.path.join(LOGOS, datei)
        if datei.endswith(".png") and datei[:-4] not in ids and os.path.getmtime(pfad) < grenze:
            os.remove(pfad)
    return vorhanden


# ---------------------------------------------------------------- Mannschaftsseiten

def json_lesen(pfad):
    try:
        with open(pfad, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def json_schreiben(pfad, daten):
    """Schreibt nur, wenn sich etwas geaendert hat (keine unnoetigen Eintraege im Repo)."""
    neu = json.dumps(daten, ensure_ascii=False, indent=1)
    alt = ""
    if os.path.exists(pfad):
        with open(pfad, encoding="utf-8") as f:
            alt = f.read().rstrip("\n")
    if neu != alt:
        os.makedirs(os.path.dirname(pfad), exist_ok=True)
        with open(pfad, "w", encoding="utf-8") as f:
            f.write(neu + "\n")
        return True
    return False


def weiter_holen(jetzt, ab, regeln_datei, orte, unbekannt, holen=None, erzwingen=False):
    """Spiele nach dem Kalender-Zeitraum (ab = erster Tag danach) bis WEITER_WOCHEN ab heute.
    Nur einmal am Tag (bzw. wenn sich der Zeitraum verschiebt). Klappt es nicht, bleibt der alte Stand."""
    holen = holen or spielplan_html
    alt = json_lesen(WEITER) or {}
    heute = jetzt.date().isoformat()
    bis = (jetzt.date() + dt.timedelta(weeks=WEITER_WOCHEN)).isoformat()
    if alt.get("abgerufen") == heute and alt.get("von") == ab and not alt.get("fehler") and not erzwingen:
        return alt
    try:
        spiele = []
        for stueck in holen(ab, bis):
            spiele.extend(spiele_lesen(stueck))
        termine = termine_bauen(spiele, regeln_datei["regeln"], regeln_datei.get("art_namen", {}), orte, unbekannt)
        return {"abgerufen": heute, "von": ab, "bis": bis, "termine": termine}
    except Exception as fehler:
        print("HINWEIS: weitere Wochen nicht geholt, alter Stand bleibt:", fehler)
        neu = dict(alt)
        neu["fehler"] = str(fehler)[:200]
        return neu


def je_mannschaft_bauen(jetzt, kalender_bis, kalender, weiter, liste, regeln=None):
    """Naechste Spiele je Mannschaft. Zuordnung zuerst ueber die Mannschaftsnummer (bleibt ueber Saisons
    gleich), sonst ueber den Namen aus den Regeln (fuer Hallen- und Zusatzeintraege mit eigener Nummer).
    Innerhalb des Kalender-Zeitraums zaehlen die frischen Termine (Absagen!), danach der Tagesstand."""
    heute = jetzt.date().isoformat()
    alle = [t for t in kalender if t["datum"] >= heute]
    alle += [t for t in (weiter.get("termine") or []) if kalender_bis < t["datum"]]
    alle.sort(key=lambda t: (t["datum"], t["zeit"] or "99:99", t.get("reihenfolge", 50)))
    unsere_ids = {m["team_id"] for m in liste.values() if m.get("team_id")}
    # Ohne Regel zugeordnete Eintraege (Name = Altersklasse, z. B. Hallen-Zusatzeintrag): auf die Seite der
    # Altersklasse, aber nur, wenn es dort genau eine Mannschaftsseite gibt (sonst nur Startseite).
    regel_namen = {r["name"] for r in (regeln or [])}
    name_art = {}
    for r in (regeln or []):
        name_art.setdefault(r["name"], r.get("art"))
    art_seiten = {}
    for k, m in liste.items():
        a = name_art.get(m["name"])
        if a:
            art_seiten.setdefault(a, []).append(k)
    eindeutig = {a: ks[0] for a, ks in art_seiten.items() if len(ks) == 1}
    bis = max(kalender_bis, weiter.get("bis") or "") if weiter.get("termine") is not None else kalender_bis
    ergebnis = {}
    for schluessel, m in liste.items():
        eigene = []
        for t in alle:
            tid = t.get("team_id") or ""
            ohne_regel = regeln is not None and t["mannschaft"] not in regel_namen and tid not in unsere_ids
            if ((tid and tid == m.get("team_id")) or (tid not in unsere_ids and t["mannschaft"] == m["name"])
                    or (ohne_regel and eindeutig.get(t.get("art")) == schluessel)):
                e = {k: v for k, v in t.items() if k not in ("reihenfolge", "fd_name", "team_id", "mannschaft")}
                eigene.append(e)
        ergebnis[schluessel] = {
            "mannschaft": m["name"],
            "stand": heute,
            "bis": bis,
            "termine": eigene,
        }
    return ergebnis


def kurzname(fd_name, ersatz=""):
    """Mannschaft ohne Vereinsnamen, z. B. 'TSV Grossenkneten U8 I' -> 'U8 I' (fuer die Kennzeichnung in Sammellisten)."""
    k = re.sub(r"(?i)^.*gro(ss|\u00df)enkneten\s*", "", fd_name or "").strip()
    k = re.sub(r"(?i)\bu\s+(\d+)", r"U\1", k)
    return k or ersatz


def altersklasse_bauen(jetzt, kalender_bis, kalender, weiter, art_liste):
    """Sammelliste je Altersklasse (Stefan 07.12.): F- und G-Jugend zeigen alle Spiele ihrer Altersklasse in einer
    Liste, egal wie viele Mannschaften es gibt. Zuordnung nur ueber die Mannschaftsart bei fussball.de, jede Karte
    bekommt das Kuerzel ihrer Mannschaft ('team'). Kommt eine Mannschaft dazu oder faellt eine weg, passt sich die
    Liste von selbst an; 'teams' nennt die Mannschaften mit Spielen in der Reihenfolge der Regeln."""
    heute = jetzt.date().isoformat()
    alle = [t for t in kalender if t["datum"] >= heute]
    alle += [t for t in (weiter.get("termine") or []) if kalender_bis < t["datum"]]
    alle.sort(key=lambda t: (t["datum"], t["zeit"] or "99:99", t.get("reihenfolge", 50)))
    bis = max(kalender_bis, weiter.get("bis") or "") if weiter.get("termine") is not None else kalender_bis
    ergebnis = {}
    for schluessel, m in art_liste.items():
        eigene, rang = [], {}
        for t in alle:
            if t.get("art") != m["art"]:
                continue
            e = {k: v for k, v in t.items() if k not in ("reihenfolge", "fd_name", "team_id", "mannschaft")}
            e["team"] = kurzname(t.get("fd_name"), t.get("mannschaft", ""))
            rang.setdefault(e["team"], (t.get("reihenfolge", 50), e["team"]))
            eigene.append(e)
        ergebnis[schluessel] = {
            "mannschaft": m.get("name") or m["art"],
            "stand": heute,
            "bis": bis,
            "teams": sorted(rang, key=lambda n: rang[n]),
            "termine": eigene,
        }
    return ergebnis


def je_mannschaft_schreiben(daten):
    os.makedirs(JE, exist_ok=True)
    for schluessel, inhalt in daten.items():
        inhalt = dict(inhalt)
        inhalt["_hinweis"] = ("Naechste Spiele dieser Mannschaft fuer die Mannschaftsseite. stand = Tag des letzten "
                              "erfolgreichen Abrufs, bis = so weit reichen die Daten. Keine Termine = Pause.")
        json_schreiben(os.path.join(JE, schluessel + ".json"), inhalt)
    for datei in os.listdir(JE):  # abgemeldete Mannschaften entfernen
        if datei.endswith(".json") and not datei.startswith("_") and datei[:-5] not in daten:
            os.remove(os.path.join(JE, datei))


# ---------------------------------------------------------------- Hauptteil

STOERUNG_AB = dt.timedelta(hours=4)  # so lange darf fussball.de haken, bevor es als Stoerung gilt
# Bei den Abrufzeiten (Mo-Fr 3x, Sa/So 6x) ist das fruehestens der zweite Fehlversuch in Folge.


def status_schreiben(jetzt, fehler=None, unbekannt=None):
    """status.json wird nur geaendert, wenn sich wirklich etwas aendert (hoechstens einmal am Tag
    durch das Datum des letzten Erfolgs). So entstehen keine unnoetigen Eintraege im Repo."""
    alt = {}
    if os.path.exists(STATUS):
        try:
            with open(STATUS, encoding="utf-8") as f:
                alt = json.load(f)
        except Exception:
            alt = {}
    if fehler is None:
        daten = {
            "stoerung": False,
            "letzter_erfolg": jetzt.date().isoformat(),
            "fehler_seit": "",
            "fehler": "",
            "unbekannt": sorted(u for u in (unbekannt or []) if not u.startswith("still: ")),
            "ohne_zuordnung_still": sorted({u[7:] for u in (unbekannt or []) if u.startswith("still: ")}
                                           - {u for u in (unbekannt or []) if not u.startswith("still: ")}),
        }
    else:
        seit = alt.get("fehler_seit") or jetzt.isoformat(timespec="minutes")
        try:
            dauer = jetzt - dt.datetime.fromisoformat(seit)
        except ValueError:
            dauer = dt.timedelta(0)
        daten = {
            "stoerung": dauer >= STOERUNG_AB,
            "letzter_erfolg": alt.get("letzter_erfolg", ""),
            "fehler_seit": seit,
            "fehler": str(fehler)[:300],
            "unbekannt": alt.get("unbekannt", []),
            "ohne_zuordnung_still": alt.get("ohne_zuordnung_still", []),
        }
    daten["_hinweis"] = ("stoerung = true: fussball.de liefert seit mindestens 4 Stunden keine lesbaren Daten. "
                         "Die Seite zeigt dann das normale fussball.de-Widget, der Flow in Office 365 meldet es "
                         "an das Sammelpostfach. unbekannt = Mannschaften ohne Regel in mannschaften.json, die eine Meisterschaft "
                         "spielen (Hinweis-Mail). ohne_zuordnung_still = ohne Regel, aber nur Halle/Turnier/Freundschaft/Pokal: "
                         "keine Mail, Startseite zeigt sie unter der Altersklasse, Mannschaftsseite nur bei eindeutiger Altersklasse.")
    if daten != alt:
        with open(STATUS, "w", encoding="utf-8") as f:
            json.dump(daten, f, ensure_ascii=False, indent=2)
            f.write("\n")


def mit_speichern(name, holen):
    """Fuer Testfaelle: speichert die Original-Antworten unter spieltag/test/roh/ (SPIELTAG_ROH=1)."""
    def h(von, bis):
        stuecke = holen(von, bis)
        ordner = os.path.join(ORDNER, "test", "roh")
        os.makedirs(ordner, exist_ok=True)
        for i, x in enumerate(stuecke):
            with open(os.path.join(ordner, f"{name}-{i + 1}.html"), "w", encoding="utf-8") as f:
                f.write(x)
        return stuecke
    return h


def main(jetzt=None, holen=None, team_holen=None):
    # Turnierzeiten nur im echten Lauf oder wenn ein Test sie ausdruecklich mitgibt
    if team_holen is None and holen is None:
        team_holen = team_spielplan_html
    jetzt = jetzt or dt.datetime.now(ZEITZONE)
    holen = holen or spielplan_html
    roh = bool(os.environ.get("SPIELTAG_ROH"))
    montag = (jetzt - dt.timedelta(days=jetzt.weekday())).date()
    bis = montag + dt.timedelta(days=7 * WOCHEN - 1)
    unbekannt = set()
    try:
        regeln_datei = laden_json("mannschaften.json")
        orte = laden_json("orte.json")["orte"]
        spiele = []
        for stueck in (mit_speichern("kalender", holen) if roh else holen)(montag.isoformat(), bis.isoformat()):
            spiele.extend(spiele_lesen(stueck))
        termine = termine_bauen(spiele, regeln_datei["regeln"], regeln_datei.get("art_namen", {}), orte, unbekannt)
        if spiele and not termine:
            raise RuntimeError("Spiele gefunden, aber keines unserem Verein zugeordnet")
    except Exception as fehler:
        print("FEHLER beim Abruf:", fehler)
        status_schreiben(jetzt, fehler=fehler)
        return 0  # kein roter Haken bei GitHub: gemeldet wird ueber status.json und den Flow

    # Mannschaftsseiten: weitere Wochen (einmal am Tag) dazu
    weiter = weiter_holen(jetzt, (bis + dt.timedelta(days=1)).isoformat(), regeln_datei, orte, unbekannt,
                          mit_speichern("weiter", holen) if roh else holen, erzwingen=roh)
    liste = dict((json_lesen(TABELLEN_LISTE) or {}).get("mannschaften") or {})
    art_liste = {}
    for schluessel, name in (regeln_datei.get("mannschaftsseiten") or {}).items():
        if schluessel.startswith("_"):
            continue
        if isinstance(name, dict):  # Sammelliste je Altersklasse (F, G)
            art_liste[schluessel] = name
        elif schluessel not in liste:
            liste[schluessel] = {"name": name, "team_id": ""}  # ohne Tabelle: Zuordnung ueber den Namen

    if team_holen is not None:
        try:
            json_schreiben(TURNIERZEITEN, turnierzeiten_ergaenzen([termine, weiter.get("termine") or []], jetzt, team_holen))
        except Exception as fehler:  # nie den ganzen Abruf gefaehrden
            print("HINWEIS: Turnierzeiten uebersprungen:", fehler)

    logos = logos_holen(termine + (weiter.get("termine") or []))
    for t in termine + (weiter.get("termine") or []):
        t["logo"] = t["logo"] if t["logo"] in logos else ""
        for g in (t["gegner"] if isinstance(t["gegner"], list) else [t["gegner"]]):
            g["logo"] = g["logo"] if g["logo"] in logos else ""

    ausgabe = {
        "von": montag.isoformat(), "bis": bis.isoformat(),
        "termine": termine,
    }
    json_schreiben(SPIELE, ausgabe)
    json_schreiben(WEITER, weiter)
    if liste or art_liste:
        daten = je_mannschaft_bauen(jetzt, bis.isoformat(), termine, weiter, liste, regeln_datei["regeln"])
        daten.update(altersklasse_bauen(jetzt, bis.isoformat(), termine, weiter, art_liste))
        je_mannschaft_schreiben(daten)
    status_schreiben(jetzt, unbekannt=unbekannt)
    print(len(spiele), "Spiele gelesen,", len(termine), "Termine gespeichert.",
          ("Unbekannte Mannschaften: " + ", ".join(sorted(unbekannt))) if unbekannt else "")
    return 0


if __name__ == "__main__":
    sys.exit(main())
