"""Holt die neuesten Instagram-Beitraege von @tsvgrossenknetenfussball direkt bei Instagram (Meta Graph API).

Laeuft automatisch bei GitHub (.github/workflows/instagram.yml), alle 15 Minuten.
Schreibt instagram/beitraege.json und speichert die Bilder in instagram/bilder/.
Klappt der Abruf nicht, bleibt der letzte Stand einfach stehen.

Zugang: Meta-App "TSV Fussball Website" im Business-Portfolio "TSV Grossenkneten Fussball",
Systemnutzer "TSVWebsiteAbruf" (nur Lesen). Der Schluessel liegt als GitHub-Secret META_TOKEN
im Projekt (Settings > Secrets and variables > Actions) und laeuft nicht ab.
Neuer Schluessel: Business Suite > Einstellungen > Systemnutzer > TSVWebsiteAbruf > Token generieren
(App "TSV Fussball Website", Ablauf "Nie", Berechtigung instagram_basic), dann das Secret ersetzen.

Beitraege, die nicht auf die Homepage sollen: Link oder Nummer in ausblenden.txt eintragen.
"""
import io
import json
import os
import re
import sys
import urllib.parse
import urllib.request

IG_KONTO_ID = "17841448820472762"  # @tsvgrossenknetenfussball (Business Suite > Einstellungen > Instagram-Konten)
API = "https://graph.facebook.com/v21.0"
ANZAHL = 6  # so viele Beitraege werden gespeichert, die Seite zeigt davon standardmaessig 4
BILD_HOEHE = 700  # Bilder werden auf diese Hoehe verkleinert (wie bisher)

ORDNER = os.path.dirname(os.path.abspath(__file__))
BILDER = os.path.join(ORDNER, "bilder")
LISTE = os.path.join(ORDNER, "beitraege.json")
AUSBLENDEN = os.path.join(ORDNER, "ausblenden.txt")


def laden(url, token=None, roh=False):
    kopf = {"User-Agent": "TSV-Grossenkneten-Homepage"}
    if token:
        kopf["Authorization"] = "Bearer " + token  # Schluessel nie in die Adresse, damit er in keinem Protokoll landet
    req = urllib.request.Request(url, headers=kopf)
    with urllib.request.urlopen(req, timeout=60) as r:
        daten = r.read()
    return daten if roh else json.loads(daten.decode("utf-8"))


def ausgeblendet():
    if not os.path.exists(AUSBLENDEN):
        return []
    eintraege = []
    with open(AUSBLENDEN, encoding="utf-8") as f:
        for zeile in f:
            zeile = zeile.split("#", 1)[0].strip()
            if zeile:
                eintraege.append(zeile.rstrip("/"))
    return eintraege


def kurztext(text, laenge=140):
    text = re.sub(r"#\S+", "", text or "")
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > laenge:
        text = text[: laenge - 1].rsplit(" ", 1)[0] + " …"
    return text


def verkleinern(inhalt):
    """Bild auf BILD_HOEHE verkleinern. Fehlt Pillow, wird das Original gespeichert."""
    try:
        from PIL import Image
    except ImportError:
        return inhalt
    try:
        bild = Image.open(io.BytesIO(inhalt)).convert("RGB")
        if bild.height > BILD_HOEHE:
            breite = round(bild.width * BILD_HOEHE / bild.height)
            bild = bild.resize((breite, BILD_HOEHE), Image.LANCZOS)
        puffer = io.BytesIO()
        bild.save(puffer, "JPEG", quality=85, progressive=True)
        return puffer.getvalue()
    except Exception as fehler:
        print("Bild nicht verkleinert:", fehler)
        return inhalt


def main():
    token = os.environ.get("META_TOKEN", "").strip()
    if not token:
        print("FEHLER: GitHub-Secret META_TOKEN fehlt, alter Stand bleibt.")
        return 1

    felder = "id,caption,media_type,media_url,thumbnail_url,permalink,timestamp"
    url = API + "/" + IG_KONTO_ID + "/media?" + urllib.parse.urlencode({"fields": felder, "limit": 12})
    try:
        antwort = laden(url, token)
    except Exception as fehler:  # Instagram nicht erreichbar: alten Stand behalten
        code = getattr(fehler, "code", None)
        meldung = ""
        try:
            meldung = json.loads(fehler.read().decode("utf-8")).get("error", {}).get("message", "")
        except Exception:
            pass
        print("Abruf fehlgeschlagen, alter Stand bleibt:", code or fehler, meldung)
        # Waechter: Antwortet Meta mit 4xx (Schluessel ungueltig/widerrufen, Rechte fehlen),
        # schlaegt der Job fehl und GitHub schickt eine Mail. Kurze Netz- oder Serverfehler loesen keinen Alarm aus.
        return 1 if isinstance(code, int) and 400 <= code < 500 else 0

    sperre = ausgeblendet()
    beitraege = []
    for p in antwort.get("data", []):
        link = (p.get("permalink") or "").rstrip("/")
        if any(s == p.get("id") or s == link for s in sperre):
            continue
        art = {"VIDEO": "video", "CAROUSEL_ALBUM": "album"}.get(p.get("media_type"), "bild")
        bild_url = p.get("thumbnail_url") if art == "video" else p.get("media_url")
        if not bild_url:
            bild_url = p.get("thumbnail_url") or p.get("media_url")
        if not bild_url:
            continue
        beitraege.append({
            "id": p["id"],
            "datum": (p.get("timestamp") or "")[:10],
            "link": p.get("permalink"),
            "art": art,
            "text": kurztext(p.get("caption")),
            "bild_url": bild_url,
        })
        if len(beitraege) >= ANZAHL:
            break

    if not beitraege:
        print("FEHLER: Keine Beitraege erhalten (Antwort leer oder Aufbau geaendert?), alter Stand bleibt.")
        return 1

    os.makedirs(BILDER, exist_ok=True)
    behalten = set()
    for b in beitraege:
        datei = b["id"] + ".jpg"
        ziel = os.path.join(BILDER, datei)
        if not os.path.exists(ziel):
            try:
                inhalt = laden(b["bild_url"], roh=True)
            except Exception as fehler:
                print("Bild nicht geladen:", b["id"], fehler)
                b.pop("bild_url", None)
                continue
            with open(ziel, "wb") as f:
                f.write(verkleinern(inhalt))
        b.pop("bild_url", None)
        b["bild"] = "bilder/" + datei
        behalten.add(datei)

    beitraege = [b for b in beitraege if "bild" in b]
    for datei in os.listdir(BILDER):
        if datei not in behalten:
            os.remove(os.path.join(BILDER, datei))

    with open(LISTE, "w", encoding="utf-8") as f:
        json.dump({"konto": "tsvgrossenknetenfussball", "beitraege": beitraege}, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(len(beitraege), "Beitraege gespeichert.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
