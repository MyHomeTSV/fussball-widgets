#!/usr/bin/env python3
"""Kinderschutz-Pass-Chips für die Trainerkarten der Fußballseiten.

Ablauf
------
1. Ein Flow in Office 365 liest jeden Tag die Pass-Liste (SharePoint, 14_Kinderschutz) und schickt
   GitHub ein Signal (repository_dispatch, Typ "kinderschutz-paesse") mit allen Pässen der
   Fußballabteilung: E-Mail und "Gültig bis".
2. Dieses Skript macht aus jeder E-Mail einen unkenntlichen Schlüssel (Prüfsumme, siehe schluessel()).
   Die E-Mail-Adressen werden NIRGENDS gespeichert oder ausgegeben, nur die Schlüssel.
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
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

ORDNER = Path(__file__).resolve().parent
DATEN = ORDNER / "paesse.json"      # nur Schlüssel und Ablaufdatum, keine Namen, keine Mails
STATUS = ORDNER / "status.json"
CSS = ORDNER / "chips.css"

SALZ = "TSV-Grossenkneten-Kinderschutz-Pass:"
MAX_TAGE_OHNE_FLOW = 3
BEREICH = "fußballabteilung"


def schluessel(mail: str) -> str:
    """Unkenntlicher, fester Schlüssel aus der TSV-Mailadresse (gleiche Regel wie in bauen.py)."""
    roh = (SALZ + mail.strip().lower()).encode("utf-8")
    return hashlib.sha256(roh).hexdigest()[:12]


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
    """Macht aus den Zeilen des Flows {schluessel: gueltig_bis}. Unlesbare Zeilen werden gezählt."""
    ergebnis, unlesbar = {}, 0
    for z in paesse:
        if not isinstance(z, dict):
            unlesbar += 1
            continue
        mail = str(z.get("mail") or z.get("E-Mail") or "").strip()
        bereich = str(z.get("bereich") or z.get("Bereich") or BEREICH).strip().lower()
        bis = datum(z.get("bis") or z.get("Gültig bis"))
        if bereich != BEREICH:
            continue  # Pässe außerhalb der Fußballabteilung zeigen wir nicht auf den Fußballseiten
        if "@" not in mail or bis is None:
            unlesbar += 1
            continue
        k = schluessel(mail)
        alt = ergebnis.get(k)
        if alt is None or bis > alt:  # bei zwei Pässen gilt der längere
            ergebnis[k] = bis
    return {k: v.isoformat() for k, v in sorted(ergebnis.items())}, unlesbar


def gueltige(paesse: dict, stichtag: dt.date) -> int:
    return sum(1 for bis in paesse.values() if dt.date.fromisoformat(bis) >= stichtag)


def css_bauen(paesse: dict, stichtag: dt.date) -> tuple[str, int]:
    gueltig = sorted(k for k, bis in paesse.items() if dt.date.fromisoformat(bis) >= stichtag)
    zeilen = [
        "/* Kinderschutz-Pass: sichtbare Chips. Automatisch erzeugt, nicht von Hand ändern. */",
        f"/* Stand {stichtag.strftime('%d.%m.%Y')}, gültige Pässe: {len(gueltig)} */",
    ]
    for k in gueltig:
        zeilen.append(f".tm-liz.ks-auto.ks-{k}{{display:inline-flex}}")
        zeilen.append(f".tm-lizen.ks-nur.ks-hat-{k}{{display:flex}}")
    return "\n".join(zeilen) + "\n", len(gueltig)


def main():
    tag = heute()
    daten = lade(DATEN, {"letztes_signal": None, "paesse": {}})
    status_alt = lade(STATUS, {})
    fehler = []

    try:
        signal = signal_lesen()
    except Exception as e:  # kaputtes Signal: alten Stand behalten
        signal = None
        fehler.append(f"Signal vom Flow nicht lesbar: {e}")

    if signal is not None:
        neu, unlesbar = auswerten(signal)
        vorher = gueltige(daten.get("paesse") or {}, tag)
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
    daten["paesse"] = {k: v for k, v in (daten.get("paesse") or {}).items() if dt.date.fromisoformat(v) >= grenze}

    css, anzahl = css_bauen(daten.get("paesse") or {}, tag)
    DATEN.write_text(json.dumps(daten, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    CSS.write_text(css, encoding="utf-8")

    status = {
        "stoerung": bool(fehler),
        "fehler": " ".join(fehler),
        "letztes_signal": letztes,
        "gueltige_paesse": anzahl,
        "unlesbare_zeilen": daten.get("unlesbare_zeilen", 0),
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
