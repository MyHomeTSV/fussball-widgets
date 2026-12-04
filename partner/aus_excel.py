"""Logo-Laufband "Danke an alle, die uns unterstützen": partner.json und Logos aus der Excel erzeugen.

Quelle ist die Excel im SharePoint der Fußballabteilung:
  General/16_VeranstaltungenUndProjekte/2026-12 Homepage Relaunch Fußball/Sponsoren_Kleidung_Logos.xlsx
  Blatt "Kleidungssponsoren", Logos im Ordner 02_Logos daneben.

Aufruf:
  python3 aus_excel.py <Excel-Datei> <Ordner 02_Logos>

Regeln (aus der Übergabe Teil B vom 04.12.2026):
  - Je Firma ein Kasten. Mehrere Zeilen derselben Firma werden zusammengefasst (höchstens zwei Zeilen Text).
  - Nicht ins Band: Zeilen mit "Nachwuchsförderer (Kollektiv)" (stehen auf der Tafel) und Zeilen,
    deren Bemerkung "Vor dem Zwei-Jahres-Zeitraum" enthält und die keine Logo-Datei haben (Nr. 16).
  - Spalte "Im Band" (optional): "nein" nimmt eine Zeile heraus, "ja" nimmt sie auf jeden Fall auf.
  - Spalte "Zeile im Band" (optional): eigener Text statt der automatisch gebildeten Zeile.
  - Fehlt das Logo, steht der Firmenname als Schriftzug im Kasten.
"""
import json
import os
import re
import sys

from openpyxl import load_workbook
from PIL import Image, ImageChops

HIER = os.path.dirname(os.path.abspath(__file__))
LOGO_H = 160          # Höhe der Logodateien (doppelt so hoch wie angezeigt, für scharfe Darstellung)
LOGO_W_MAX = 480


def slug(text):
    t = text.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"), ("&", "und"), ("'", ""), ("’", "")):
        t = t.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def firma_kurz(name):
    """'Hof Wilkens, Amelhausen' -> 'Hof Wilkens'; Klammerzusätze weg."""
    name = re.sub(r"\s*\(.*?\)", "", name)
    return name.split(",")[0].strip()


def was_kurz(text):
    t = str(text or "").strip()
    t = re.split(r"\s*\(|:|,| für | der ", t)[0].strip()
    return re.sub(r"^Neuer\s+", "", t)


def mannschaft_kurz(text):
    t = re.sub(r"\s*\(.*?\)", "", str(text or "")).strip()
    return {"C2": "2. C-Jugend"}.get(t, t)


def jahr(datum):
    if hasattr(datum, "year"):
        return str(datum.year)
    t = str(datum or "").strip()
    m = re.findall(r"(20\d\d)", t)
    if not m:
        return ""
    if len(m) >= 2:
        return f"{m[0]}/{m[-1][2:]}"
    return m[0]


def logo_bearbeiten(quelle, ziel):
    """Weißen Rand abschneiden, auf Anzeigegröße bringen, als PNG speichern."""
    im = Image.open(quelle).convert("RGB")
    weiss = Image.new("RGB", im.size, (255, 255, 255))
    diff = ImageChops.difference(im, weiss).convert("L").point(lambda v: 255 if v > 28 else 0)
    box = diff.getbbox()
    if box:
        rand = max(4, int(min(im.size) * 0.01))
        box = (max(0, box[0] - rand), max(0, box[1] - rand), min(im.width, box[2] + rand), min(im.height, box[3] + rand))
        im = im.crop(box)
    f = min(LOGO_H / im.height, LOGO_W_MAX / im.width, 1.0)
    im = im.resize((max(1, round(im.width * f)), max(1, round(im.height * f))), Image.LANCZOS)
    im.save(ziel, optimize=True)


def main(excel, logo_ordner):
    ws = load_workbook(excel, data_only=True)["Kleidungssponsoren"]
    zeilen = list(ws.iter_rows(values_only=True))
    kopf_i = next(i for i, z in enumerate(zeilen) if z and "Sponsor" in [str(c or "").strip() for c in z])
    kopf = [str(c or "").strip() for c in zeilen[kopf_i]]
    sp = {k: i for i, k in enumerate(kopf) if k}

    def wert(z, name):
        i = sp.get(name)
        return z[i] if i is not None and i < len(z) else None

    firmen = {}
    reihenfolge = []
    for z in zeilen[kopf_i + 1:]:
        if not z or wert(z, "Nr.") in (None, "") or not wert(z, "Sponsor"):
            continue
        sponsor = str(wert(z, "Sponsor"))
        bemerkung = str(wert(z, "Bemerkung") or "")
        logo = str(wert(z, "Logo-Datei") or "").strip()
        im_band = str(wert(z, "Im Band") or "").strip().lower()
        if im_band == "nein":
            continue
        if im_band != "ja":
            if "Kollektiv" in sponsor:
                continue
            if "Vor dem Zwei-Jahres-Zeitraum" in bemerkung and not logo:
                continue
        name = firma_kurz(sponsor)
        eigene = str(wert(z, "Zeile im Band") or "").strip()
        zeile = eigene or " · ".join(x for x in (was_kurz(wert(z, "Was wurde gesponsert")),
                                                  mannschaft_kurz(wert(z, "Mannschaft")),
                                                  jahr(wert(z, "Datum"))) if x)
        key = slug(name)
        if key not in firmen:
            firmen[key] = {"name": name, "zeilen": [], "logo": "", "web": str(wert(z, "Webseite") or "").strip()}
            reihenfolge.append(key)
        f = firmen[key]
        if zeile not in f["zeilen"] and len(f["zeilen"]) < 2:
            f["zeilen"].append(zeile)
        if logo and not f["logo"]:
            quelle = os.path.join(logo_ordner, logo.split("02_Logos/", 1)[-1])
            if os.path.isfile(quelle):
                os.makedirs(os.path.join(HIER, "logos"), exist_ok=True)
                ziel = f"logos/{key}.png"
                logo_bearbeiten(quelle, os.path.join(HIER, ziel))
                f["logo"] = ziel
            else:
                print("Logo nicht gefunden:", quelle)

    daten = {"stand": str(ws["B2"].value or "").split("·")[0].replace("Stand", "").strip(),
             "partner": [firmen[k] for k in reihenfolge]}
    with open(os.path.join(HIER, "partner.json"), "w", encoding="utf-8") as fh:
        json.dump(daten, fh, ensure_ascii=False, indent=1)
    print(len(daten["partner"]), "Firmen im Band,", sum(1 for p in daten["partner"] if not p["logo"]), "ohne Logo")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
