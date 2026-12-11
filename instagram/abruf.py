"""Holt die neuesten Instagram-Beitraege von @tsvgrossenknetenfussball ueber Behold.

Laeuft automatisch bei GitHub (.github/workflows/instagram.yml).
Schreibt instagram/beitraege.json und speichert die Bilder in instagram/bilder/.
Klappt der Abruf nicht, bleibt der letzte Stand einfach stehen.

Beitraege, die nicht auf die Homepage sollen: Link oder Nummer in ausblenden.txt eintragen.
"""
import json
import os
import re
import sys
import urllib.request

FEED_URL = "https://feeds.behold.so/HglPO5FBWzqjLeaLkGRS"
ANZAHL = 6  # so viele Beitraege werden gespeichert, die Seite zeigt davon standardmaessig 4

ORDNER = os.path.dirname(os.path.abspath(__file__))
BILDER = os.path.join(ORDNER, "bilder")
LISTE = os.path.join(ORDNER, "beitraege.json")
AUSBLENDEN = os.path.join(ORDNER, "ausblenden.txt")


def laden(url, roh=False):
    req = urllib.request.Request(url, headers={"User-Agent": "TSV-Grossenkneten-Homepage"})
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


def main():
    try:
        feed = laden(FEED_URL)
    except Exception as fehler:  # Behold nicht erreichbar: alten Stand behalten
        print("Abruf fehlgeschlagen, alter Stand bleibt:", fehler)
        # Waechter (11.12.2026): Antwortet Behold mit 4xx (Feed geloescht, Konto/Verbindung zu Instagram abgelaufen),
        # schlaegt der Job fehl und GitHub schickt eine Mail. Kurze Netz- oder Serverfehler loesen keinen Alarm aus.
        code = getattr(fehler, "code", None)
        return 1 if isinstance(code, int) and 400 <= code < 500 else 0

    sperre = ausgeblendet()
    beitraege = []
    for p in feed.get("posts", []):
        link = (p.get("permalink") or "").rstrip("/")
        if p.get("visibility", "visible") != "visible":
            continue
        if any(s == p.get("id") or s == link for s in sperre):
            continue
        bild_url = ((p.get("sizes") or {}).get("medium") or {}).get("mediaUrl")
        if not bild_url:
            continue
        beitraege.append({
            "id": p["id"],
            "datum": (p.get("timestamp") or "")[:10],
            "link": p.get("permalink"),
            "art": {"VIDEO": "video", "CAROUSEL_ALBUM": "album"}.get(p.get("mediaType"), "bild"),
            "text": kurztext(p.get("prunedCaption") or p.get("caption")),
            "bild_url": bild_url,
        })
        if len(beitraege) >= ANZAHL:
            break

    if not beitraege:
        print("FEHLER: Keine Beitraege erhalten (Behold-Feed leer oder Aufbau geaendert?), alter Stand bleibt.")
        return 1

    os.makedirs(BILDER, exist_ok=True)
    behalten = set()
    for b in beitraege:
        datei = b["id"] + ".jpg"
        ziel = os.path.join(BILDER, datei)
        if not os.path.exists(ziel):
            try:
                inhalt = laden(b.pop("bild_url"), roh=True)
            except Exception as fehler:
                print("Bild nicht geladen:", b["id"], fehler)
                continue
            with open(ziel, "wb") as f:
                f.write(inhalt)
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
