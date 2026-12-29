#!/usr/bin/env python3
"""Kinderschutz-Pass-Chips für die Trainerkarten der Fußballseiten.

Ablauf
------
1. Ein Flow in Office 365 liest jeden Tag die Pass-Liste (SharePoint, 14_Kinderschutz) und schickt
   GitHub ein Signal (repository_dispatch, Typ "kinderschutz-paesse") mit allen Pässen:
   Name, E-Mail, "Gültig bis" und Bereich.
2. Dieses Skript macht aus Name und E-Mail jedes Passes unkenntliche Schlüssel (Prüfsummen, siehe
   schluessel()). Namen und Mailadressen werden NIRGENDS gespeichert oder ausgegeben, nur die Schlüssel.
   Erkannt wird am Namen (Reihenfolge, Groß/klein, Umlaute egal) ODER an der Mail – so klappt es auch,
   wenn jemand im Pass eine private Adresse angegeben hat.
3. Es baut chips.css: Für jeden gültigen Pass wird der versteckte Chip auf der Trainerkarte sichtbar.
   Die Seiten binden chips.css per @import ein (kein JavaScript, das filtert Contao heraus).
4. Läuft zusätzlich jeden Tag ohne Signal: Abgelaufene Pässe fallen dann trotzdem raus.

Sicherungen
-----------
- Kommt ein Signal mit deutlich weniger Pässen als vorher (weniger als die Hälfte bei mindestens
  4 Pässen), wird nichts überschrieben und eine Störung gemeldet (vermutlich ist die Liste kaputt).
- Kommt länger als 3 Tage kein Signal vom Flow, wird eine Störung gemeldet. Die Chips bleiben,
  abgelaufene fallen weiter raus.
- Die Meldung läuft wie beim Spieltag über den Commit-Text (STOERUNG / WIEDER OK), den der
  Flow in Office 365 aus dem Feed von kinderschutz/status.json liest.

Dieselbe Schlüssel-Regel steht in bauen.py (Mannschaftsseiten). Beide müssen gleich bleiben.
"""
import datetime as dt
import hashlib
import json
import os
import re
import sys
import unicodedata
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zoneinfo import ZoneInfo

ORDNER = Path(__file__).resolve().parent
DATEN = ORDNER / "paesse.json"      # nur Schlüssel und Ablaufdatum, keine Namen, keine Mails
STATUS = ORDNER / "status.json"
CSS = ORDNER / "chips.css"
SEITEN_CACHE = ORDNER / "seiten_schluessel.json"   # Schlüssel je Seite vom letzten erfolgreichen Abruf

# Öffentliche Seiten, auf denen Personen mit ihrer Rolle stehen. Wer dort mit Chip-Schlüssel (ks-…) steht,
# gilt als zugeordnet. Neue Mannschaftsseite oder weitere Seite: einfach hier ergänzen.
HOMEPAGE = "https://tsv-grossenkneten.de/"
SEITEN = {
    "Fußball-Startseite": HOMEPAGE + "fussball",
    "1. Herren": HOMEPAGE + "erste-herren",
    "2. Herren": HOMEPAGE + "zweite-herren",
    "3. Herren": HOMEPAGE + "id-3-herren",
    "Ü32": HOMEPAGE + "alte-herren",
    "Ü48": HOMEPAGE + "ue48",
    "A-Jugend": HOMEPAGE + "a1",
    "B-Jugend": HOMEPAGE + "b1",
    "1. C-Jugend": HOMEPAGE + "c1",
    "2. C-Jugend": HOMEPAGE + "id-2-c-jugend",
    "1. D-Jugend": HOMEPAGE + "d1",
    "2. D-Jugend": HOMEPAGE + "d2",
    "1. E-Jugend": HOMEPAGE + "e1",
    "2. E-Jugend": HOMEPAGE + "e2",
    "F-Jugend": HOMEPAGE + "f1",
    "G-Jugend": HOMEPAGE + "f2",
    "Bambini": HOMEPAGE + "g1",
    "Kinderschutz-Seite": HOMEPAGE + "kinderschutzkonzeptfussball",
}

SALZ = "TSV-Grossenkneten-Kinderschutz-Pass:"
MAX_TAGE_OHNE_FLOW = 3
BEREICH = "fußballabteilung"


def _hash(text: str) -> str:
    return hashlib.sha256((SALZ + text).encode("utf-8")).hexdigest()[:12]


def _norm(text: str) -> str:
    t = text.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        t = t.replace(a, b)
    t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return " ".join(sorted(t.split()))


def namen(name: str) -> list:
    """Namensformen: "Pascal (Cally) Grüner" -> "gruener pascal" und "cally gruener" (wie in bauen.py)."""
    grund = re.sub(r"\(.*?\)", " ", name).split()
    formen = [" ".join(grund)] + [" ".join([sp] + grund[1:]) for sp in re.findall(r"\((.*?)\)", name) if grund]
    return [f for f in (_norm(x) for x in formen) if len(f.split()) >= 2]


def schluessel(name: str, mail: str) -> list:
    """Unkenntliche, feste Schlüssel aus Name und Mail (gleiche Regel wie in bauen.py)."""
    keys = {_hash("n:" + f) for f in namen(name or "")}
    if "@" in (mail or ""):
        keys.add(_hash("m:" + mail.strip().lower()))
    return sorted(keys)


def datum(text) -> dt.date | None:
    """Liest 03.12.2027, 3.12.2027, 2027-12-03 oder eine Excel-Seriennummer."""
    if text is None:
        return None
    s = str(text).strip().lstrip("'")
    if not s:
        return None
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return dt.datetime.strptime(s[:10] if fmt == "%Y-%m-%d" else s, fmt).date()
        except ValueError:
            pass
    try:  # Excel-Seriennummer (Tage seit 30.12.1899)
        zahl = float(s.replace(",", "."))
        if 30000 < zahl < 80000:
            return dt.date(1899, 12, 30) + dt.timedelta(days=int(zahl))
    except ValueError:
        pass
    return None


def heute() -> dt.date:
    return dt.datetime.now(ZoneInfo("Europe/Berlin")).date()


def lade(pfad: Path, leer):
    try:
        return json.loads(pfad.read_text(encoding="utf-8"))
    except Exception:
        return leer


def signal_lesen():
    """Liest die Pässe aus dem Signal des Flows (Datei des Ereignisses, nicht aus Umgebungsvariablen,
    damit die Mailadressen nicht im öffentlichen Protokoll stehen)."""
    pfad = os.environ.get("GITHUB_EVENT_PATH")
    if os.environ.get("GITHUB_EVENT_NAME") != "repository_dispatch" or not pfad:
        return None
    ereignis = json.loads(Path(pfad).read_text(encoding="utf-8"))
    nutzlast = ereignis.get("client_payload") or {}
    paesse = nutzlast.get("paesse")
    if isinstance(paesse, str):  # falls der Flow die Liste als Text schickt
        paesse = json.loads(paesse)
    if not isinstance(paesse, list):
        raise ValueError("Im Signal fehlt die Liste 'paesse'.")
    return paesse


def auswerten(paesse):
    """Macht aus den Zeilen des Flows [{"k": [Schlüssel], "bis": Datum}]. Unlesbare Zeilen werden gezählt."""
    ergebnis, unlesbar = [], 0
    for z in paesse:
        if not isinstance(z, dict):
            unlesbar += 1
            continue
        name = str(z.get("name") or z.get("Name") or "").strip()
        mail = str(z.get("mail") or z.get("E-Mail") or "").strip()
        bereich = str(z.get("bereich") or z.get("Bereich") or BEREICH).strip().lower()
        bis = datum(z.get("bis") or z.get("Gültig bis"))
        nr = str(z.get("nr") or z.get("Passnummer") or "").strip()
        if bereich != BEREICH:
            continue  # Pässe außerhalb der Fußballabteilung zeigen wir nicht auf den Fußballseiten
        keys = schluessel(name, mail)
        if not keys or bis is None:
            unlesbar += 1
            continue
        eintrag = {"k": keys, "bis": bis.isoformat()}
        if re.fullmatch(r"KSP-\d+", nr):
            eintrag["nr"] = nr  # nur die Passnummer, kein Name
        ergebnis.append(eintrag)
    ergebnis.sort(key=lambda x: x["k"])
    return ergebnis, unlesbar


def _ks_keys(text: str) -> set:
    return set(re.findall(r"\bks-(?:hat-)?([0-9a-f]{12})\b", text))


def _seite_lesen(url: str) -> list:
    """Schlüssel einer öffentlichen Seite. Eine Seite ganz ohne Schlüssel (z. B. Wartungsseite) zählt als Fehler."""
    anfrage = urllib.request.Request(url, headers={"User-Agent": "fussball-widgets-kinderschutz"})
    with urllib.request.urlopen(anfrage, timeout=20) as antwort:
        keys = _ks_keys(antwort.read().decode("utf-8", errors="ignore"))
    if not keys:
        raise ValueError("keine Schlüssel gefunden")
    return sorted(keys)


def karten_schluessel() -> set:
    """Alle Schlüssel, die auf den Fußballseiten an einer Karte stehen (live abgerufen). Klappt der Abruf einer
    Seite nicht, gilt für sie der letzte erfolgreiche Stand, damit ein kurzer Ausfall der Homepage keinen
    falschen Hinweis auslöst."""
    cache = lade(SEITEN_CACHE, {})

    def holen(eintrag):
        name, url = eintrag
        try:
            return name, _seite_lesen(url)
        except Exception as e:
            print(f"{name} nicht abrufbar ({e}), letzter Stand gilt.")
            return name, cache.get(name, [])

    with ThreadPoolExecutor(max_workers=4) as gruppe:
        neu = dict(gruppe.map(holen, SEITEN.items()))
    if neu != cache:
        SEITEN_CACHE.write_text(json.dumps(neu, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {k for keys in neu.values() for k in keys}


def ist_gueltig(pass_: dict, stichtag: dt.date) -> bool:
    return dt.date.fromisoformat(pass_["bis"]) >= stichtag


def gueltige(paesse: list, stichtag: dt.date) -> int:
    return sum(1 for x in paesse if ist_gueltig(x, stichtag))


def css_bauen(paesse: list, stichtag: dt.date) -> tuple[str, int]:
    gueltig = [x for x in paesse if ist_gueltig(x, stichtag)]
    keys = sorted({k for x in gueltig for k in x["k"]})
    zeilen = [
        "/* Kinderschutz-Pass: sichtbare Chips. Automatisch erzeugt, nicht von Hand ändern. */",
        f"/* Stand {stichtag.strftime('%d.%m.%Y')}, gültige Pässe: {len(gueltig)} */",
    ]
    for k in keys:
        zeilen.append(f".tm-liz.ks-auto.ks-{k}{{display:inline-flex}}")
        zeilen.append(f".tm-lizen.ks-nur.ks-hat-{k}{{display:flex}}")
    return "\n".join(zeilen) + "\n", len(gueltig)


def main():
    tag = heute()
    daten = lade(DATEN, {"letztes_signal": None, "paesse": []})
    if isinstance(daten.get("paesse"), dict):  # altes Format (nur Mail-Schlüssel) verwerfen
        daten["paesse"] = []
    status_alt = lade(STATUS, {})
    fehler = []

    try:
        signal = signal_lesen()
    except Exception as e:  # kaputtes Signal: alten Stand behalten
        signal = None
        fehler.append(f"Signal vom Flow nicht lesbar: {e}")

    if signal is not None:
        neu, unlesbar = auswerten(signal)
        vorher = gueltige(daten.get("paesse") or [], tag)
        neu_gueltig = gueltige(neu, tag)
        if vorher >= 4 and neu_gueltig < vorher / 2:
            fehler.append(f"Signal mit nur {neu_gueltig} statt bisher {vorher} gültigen Pässen, alter Stand bleibt. Liste prüfen.")
        else:
            daten["paesse"] = neu
            daten["letztes_signal"] = tag.isoformat()
            if unlesbar:
                daten["unlesbare_zeilen"] = unlesbar
            else:
                daten.pop("unlesbare_zeilen", None)

    letztes = daten.get("letztes_signal")
    if not letztes:
        pass  # Flow noch nicht eingerichtet: Startbestand von Hand, keine Störung melden
    elif (tag - dt.date.fromisoformat(letztes)).days > MAX_TAGE_OHNE_FLOW:
        fehler.append(f"Seit {dt.date.fromisoformat(letztes).strftime('%d.%m.%Y')} kein Signal vom Flow (mehr als {MAX_TAGE_OHNE_FLOW} Tage).")

    # Seit über 60 Tagen abgelaufene Pässe vergessen, damit die Datei nicht wächst
    grenze = tag - dt.timedelta(days=60)
    daten["paesse"] = [x for x in (daten.get("paesse") or []) if dt.date.fromisoformat(x["bis"]) >= grenze]

    css, anzahl = css_bauen(daten.get("paesse") or [], tag)
    karten = karten_schluessel()
    ohne = [x for x in daten["paesse"] if ist_gueltig(x, tag) and not set(x["k"]) & karten]
    ohne_karte = len(ohne)
    ohne_karte_nr = sorted(x.get("nr", "") for x in ohne if x.get("nr"))
    DATEN.write_text(json.dumps(daten, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    CSS.write_text(css, encoding="utf-8")

    status = {
        "stoerung": bool(fehler),
        "fehler": " ".join(fehler),
        "letztes_signal": letztes,
        "gueltige_paesse": anzahl,
        "unlesbare_zeilen": daten.get("unlesbare_zeilen", 0),
        # Hinweis, keine Störung: gültiger Pass, zu dem keine Karte passt (Tippfehler, zweiter Vorname,
        # Spitzname, Person steht auf keiner Seite). Lösung: "ks_namen" oder "ks_mail" in mannschaften.json.
        "ohne_karte": ohne_karte,
        # Passnummern dazu (keine Namen). Den Namen ergänzt der Störungs-Flow aus der Pass-Liste.
        "ohne_karte_nr": ohne_karte_nr,
    }
    # Datum nur bei Änderung des Inhalts mitschreiben, damit nicht jeder Lauf einen Commit erzeugt
    if {k: v for k, v in status_alt.items() if k != "stand"} != status:
        status["stand"] = tag.isoformat()
    else:
        status["stand"] = status_alt.get("stand", tag.isoformat())
    STATUS.write_text(json.dumps(status, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Gültige Pässe: {anzahl}. Störung: {'ja' if fehler else 'nein'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
