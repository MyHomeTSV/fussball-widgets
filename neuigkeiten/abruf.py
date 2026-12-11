"""Holt die neuesten Fussball-Berichte von der TSV-Homepage fuer den Bereich "Neuigkeiten" der Fussball-Startseite.

Laeuft automatisch bei GitHub (.github/workflows/neuigkeiten.yml).
Liest die Liste https://www.tsv-grossenkneten.de/aktuelles-fussball (Titel, Datum, Link, Vorschaubild).
Hat ein Bericht dort kein Vorschaubild, wird das erste Bild aus dem Bericht selbst genommen.
Die Bilder werden verkleinert und unter eigenem Namen in neuigkeiten/bilder/ gespeichert
(nicht direkt von der Homepage eingebunden: Werbeblocker sperren z. B. Bilder aus dem Ordner "werbung").
Schreibt neuigkeiten/berichte.json. Klappt der Abruf nicht, bleibt der letzte Stand einfach stehen.
Die Instagram-Beitraege kommen weiter aus instagram/beitraege.json, gemischt wird erst auf der Seite.

Berichte, die nicht auf die Startseite sollen: Link (details/...) in ausblenden.txt eintragen.
"""
import hashlib
import html
import io
import json
import os
import re
import sys
import urllib.parse
import urllib.request

SITE = "https://www.tsv-grossenkneten.de/"
LISTE_URL = SITE + "aktuelles-fussball"
ANZAHL = 8          # so viele Berichte werden gespeichert (die Seite zeigt davon nur die passenden)
BREITE = 800        # Bildbreite in Pixel, reicht fuer die grosse Kachel am PC

ORDNER = os.path.dirname(os.path.abspath(__file__))
BILDER = os.path.join(ORDNER, "bilder")
DATEI = os.path.join(ORDNER, "berichte.json")
AUSBLENDEN = os.path.join(ORDNER, "ausblenden.txt")


def laden(url, roh=False):
    req = urllib.request.Request(url, headers={"User-Agent": "TSV-Grossenkneten-Homepage (fussball-widgets)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        daten = r.read()
    return daten if roh else daten.decode("utf-8", "replace")


def ausgeblendet():
    if not os.path.exists(AUSBLENDEN):
        return []
    with open(AUSBLENDEN, encoding="utf-8") as f:
        return [z.split("#", 1)[0].strip().rstrip("/") for z in f if z.split("#", 1)[0].strip()]


def text(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def eintraege(seite):
    """Zerlegt die Nachrichtenliste in einzelne Berichte (Contao-Vorlage layout_simple_isotope)."""
    teile = re.split(r'<div class="layout_[a-z_]+[^"]*"', seite)[1:]
    for t in teile:
        a = re.search(r'<h2 class="name">\s*<a href="([^"]+)"[^>]*>(.*?)</a>', t, re.S)
        zeit = re.search(r'<time[^>]*datetime="([^"]+)"', t)
        if not a or not zeit:
            continue
        bild = re.search(r'<figure class="image_container[^"]*">.*?<img src="([^"]+)"', t, re.S)
        yield {
            "link": html.unescape(a.group(1)),
            "titel": text(a.group(2)),
            "datum": zeit.group(1)[:10],
            "bild_quelle": html.unescape(bild.group(1)) if bild else "",
        }


def erstes_bild(link):
    """Erstes Bild im Bericht selbst (Bild oder Link auf ein Bild, z. B. Galerie/Lightbox)."""
    seite = laden(urllib.parse.urljoin(SITE, link))
    i = seite.find("mod_newsreader")
    teil = seite[i:i + 60000] if i >= 0 else seite
    m = re.search(r'(?:src|href)="((?:files|assets)/[^"]+\.(?:jpe?g|png|webp))"', teil, re.I)
    return html.unescape(m.group(1)) if m else ""


def bild_speichern(quelle, name):
    """Laedt das Bild, verkleinert es auf BREITE und speichert es als JPEG. Gibt den Dateinamen zurueck."""
    from PIL import Image  # erst hier, damit der Abruf ohne Pillow wenigstens die Liste behaelt
    url = urllib.parse.urljoin(SITE, quelle)
    roh = laden(url, roh=True)
    bild = Image.open(io.BytesIO(roh))
    bild = bild.convert("RGB")
    if bild.width > BREITE:
        bild = bild.resize((BREITE, round(bild.height * BREITE / bild.width)), Image.LANCZOS)
    kennung = hashlib.sha1(url.encode("utf-8")).hexdigest()[:8]
    datei = f"{name}-{kennung}.jpg"
    bild.save(os.path.join(BILDER, datei), "JPEG", quality=80, optimize=True, progressive=True)
    return datei


def main():
    try:
        seite = laden(LISTE_URL)
    except Exception as fehler:
        print("Homepage nicht erreichbar, alter Stand bleibt:", fehler)
        return 0

    sperre = ausgeblendet()
    liste = [b for b in eintraege(seite) if b["link"].rstrip("/") not in sperre]
    liste.sort(key=lambda b: b["datum"], reverse=True)
    liste = liste[:ANZAHL]
    if not liste:
        # Waechter: Seite erreichbar, aber keine Berichte erkannt -> Aufbau der Homepage geaendert.
        # Der Job schlaegt dann fehl, GitHub schickt eine Mail; auf der Seite bleibt der alte Stand stehen.
        print("FEHLER: Keine Berichte gefunden (Aufbau oder Adresse der Seite geaendert?). Alter Stand bleibt, bitte abruf.py pruefen.")
        return 1

    alt = {}
    if os.path.exists(DATEI):
        try:
            for b in json.load(open(DATEI, encoding="utf-8")).get("berichte", []):
                alt[b["link"]] = b
        except Exception:
            pass

    os.makedirs(BILDER, exist_ok=True)
    behalten = set()
    berichte = []
    for b in liste:
        name = re.sub(r"[^a-z0-9-]+", "-", b["link"].rsplit("/", 1)[-1].lower()).strip("-")[:60] or "bericht"
        quelle = b.pop("bild_quelle")
        frueher = alt.get(b["link"])
        datei = ""
        # schon vorhanden und gleiche Quelle: nicht neu laden
        if frueher and frueher.get("quelle") == quelle and frueher.get("bild") and os.path.exists(os.path.join(ORDNER, frueher["bild"])):
            datei = frueher["bild"].split("/", 1)[1]
        else:
            try:
                if not quelle:
                    quelle = erstes_bild(b["link"])
                if quelle:
                    datei = bild_speichern(quelle, name)
            except Exception as fehler:
                print("Bild nicht geladen:", b["link"], fehler)
                if frueher and frueher.get("bild") and os.path.exists(os.path.join(ORDNER, frueher["bild"])):
                    datei = frueher["bild"].split("/", 1)[1]
        b["quelle"] = quelle
        b["bild"] = ("bilder/" + datei) if datei else ""
        b["link"] = urllib.parse.urljoin(SITE, b["link"])
        if datei:
            behalten.add(datei)
        berichte.append(b)

    for datei in os.listdir(BILDER):
        if datei not in behalten:
            os.remove(os.path.join(BILDER, datei))

    # alte Links sind absolut gespeichert: fuer den Vergleich beim naechsten Lauf relativ halten
    for b in berichte:
        b["link"] = b["link"].replace(SITE, "")
    with open(DATEI, "w", encoding="utf-8") as f:
        json.dump({"quelle": LISTE_URL, "basis": SITE, "berichte": berichte}, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(len(berichte), "Berichte gespeichert,", len(behalten), "Bilder.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
