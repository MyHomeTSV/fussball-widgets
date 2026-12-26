# Schaufenster Fußball

Wechselnde Themen oben auf der Fußballseite (rechts neben der Überschrift, am Handy darunter). Seit 26.12.2026.
Die Homepage (Contao-Element 9048) lädt `themen.json` und die Bilder aus diesem Ordner. Eine Änderung hier ist sofort öffentlich, in Contao ist dafür nichts zu tun.
Kommen die Daten nicht an, zeigt die Seite den Ehrenamt-Dank. Im Browser der Besucher wird nichts gespeichert.

## Felder in `themen.json`

- `id`: kurzer Name ohne Leerzeichen und Umlaute. `name`: nur für uns.
- `status`: `an` oder `aus`. Ein ausgeschaltetes Thema ansehen: tsv-grossenkneten.de/fussball?schaufenster=ID (mehrere mit Komma).
- `start`, `ende`: erster und letzter Tag (JJJJ-MM-TT), leer = ohne Grenze.
- `prio`: 1 = sehr wichtig, 2 = wichtig, 3 = normal. 1 kommt viermal, 2 zweimal so oft nach vorn wie 3 (`gewicht`).
- `zuerst: true`: steht immer an erster Stelle. `immer: true`: nur dieses Thema wird gezeigt.
- `titel` (höchstens etwa 40 Zeichen), `text` (höchstens etwa 100 Zeichen), `knopf`.
- `ziel`: Sprung auf der Seite (`#sf-foerdertafel`, `#sf-ausstatten`, `#sf-spenden`, `#sf-spielen`, `#mitmachen`, `#eltern`, `#spieltag`, `#partner`) oder eine ganze Adresse (öffnet ein neues Fenster).
- `bild` und `lage` (Ausschnitt). Neue Bilder immer unter neuem Namen, etwa 700 × 700 Pixel, Hauptmotiv in der oberen Hälfte.
- `motiv` (freiwillig): `schrift` legt `schrift` und `schild` auf das Foto, außerdem `wintercup`, `jahr`, `herzen`, `signet`, `zehn`.

Bis zu `blaettern_max` Themen lassen sich durchblättern, es läuft nichts von selbst. Kinder nur zeigen, wenn die Fotofreigabe vorliegt.
