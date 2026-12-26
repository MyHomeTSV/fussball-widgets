# fussball-widgets

Eine Seite für alle fussball.de-Widgets der Fußballabteilung des TSV Großenkneten.

Aufruf: `https://myhometsv.github.io/fussball-widgets/?id=WIDGET-ID&type=TYP`

| TYP | Widget bei fussball.de |
|---|---|
| `team-matches` | Letzte/Nächste Spiele Mannschaft |
| `table` | Tabelle |
| `club-matches` | Letzte/Nächste Spiele Verein |
| `next-match` | Nächstes Spiel |

Neue Widgets im Vereinskonto bei fussball.de anlegen (Meine Widgets), als Website
`https://myhometsv.github.io/fussball-widgets/` eintragen und die Widget-ID hier im Aufruf verwenden.
Auf der Homepage (Contao) wird die Adresse als iframe eingebunden.

Die älteren Einzelseiten (z. B. Tabelle-1.-Herren) bleiben unverändert.

## Instagram-Kacheln „Neu auf Instagram“

Seite: `https://myhometsv.github.io/fussball-widgets/instagram/` (Standard 4 Kacheln, `?n=3` bis `?n=6` möglich)

In Contao als iframe:
`<iframe src="https://myhometsv.github.io/fussball-widgets/instagram/" style="width:100%;aspect-ratio:4/1;border:0" loading="lazy" title="Neu auf Instagram"></iframe>`

- Quelle: direkt Instagram über die Meta-App „TSV Fußball Website“ im Business-Portfolio „TSV Großenkneten Fußball“ (seit 15.12.2026, vorher Behold). Zugang über den Systemnutzer „TSVWebsiteAbruf“ (nur Lesen); der Schlüssel liegt als Secret `META_TOKEN` im Projekt und läuft nicht ab.
- Die Beiträge werden alle 15 Minuten von 6 bis 23:45 Uhr geholt, angestoßen vom Taktgeber (siehe unten „Wann laufen die Abrufe?“), und GitHub speichert Bilder und Liste in `instagram/`. Die Homepage lädt also nichts direkt von Instagram.
- Beitrag nicht auf der Homepage zeigen: Instagram-Link in `instagram/ausblenden.txt` eintragen.
- Fällt der Abruf aus, bleiben die letzten Beiträge stehen. Ist der Schlüssel ungültig (z. B. widerrufen), schlägt der Ablauf fehl und GitHub schickt eine Mail. Neuer Schlüssel: Business Suite > Einstellungen > Systemnutzer > TSVWebsiteAbruf > Token generieren (App „TSV Fußball Website“, Ablauf „Nie“, Berechtigung `instagram_basic`), dann Secret `META_TOKEN` ersetzen.
- Von Hand aktualisieren: Actions > „Instagram-Beitraege holen“ > Run workflow.

## Spieltag-Kalender (roter Spieltag-Streifen, Element 03_spieltag)

Seite: `https://myhometsv.github.io/fussball-widgets/spieltag/` (auf weißem Hintergrund: `?hg=hell`)

In Contao als iframe (Höhe 268px, am Handy 292px):
`<iframe src="https://myhometsv.github.io/fussball-widgets/spieltag/" style="display:block;width:100%;height:268px;border:0" loading="lazy" title="Spiele unserer Mannschaften in dieser Woche"></iframe>`

- Zeigt die Kalenderwoche Montag bis Sonntag, mit Pfeil bis zu 4 Wochen weiter. Filter Alle / Herren / Jugend.
- Jede Karte: Uhrzeit, Wettbewerb, unsere Mannschaft, Gegner mit Logo, Spielstätte und „Heim am Esch“ bzw. „Auswärts in …“. Turniere (Halle, F/G) stehen als eine Karte.
- Quelle: Vereinsspielplan bei fussball.de, abgefragt über einen Datumsbereich. Hängt nicht an der Saison, muss im Sommer nicht neu angelegt werden. Ergebnisse werden nicht gelesen.
- Die Spiele werden montags bis freitags 3-mal geholt (6:45, 11:45, 17:45 Uhr), samstags und sonntags 6-mal (6:45, 8:45, 10:45, 12:45, 15:45, 18:45 Uhr), nachts nie, angestoßen vom Taktgeber (siehe unten „Wann laufen die Abrufe?“; Ablauf `.github/workflows/spieltag.yml`, Skript `spieltag/abruf.py`), Logos liegen in `spieltag/logos/`.
- `spieltag/mannschaften.json`: fussball.de-Name → unsere Mannschaft (z. B. „JSG Großenkneten U15 I“ → „1. C-Jugend U15“). Fehlt eine Regel, erscheint die Mannschaft mit allgemeinem Namen und steht in `status.json` unter `unbekannt`.
- `spieltag/orte.json`: unsere Spielorte (Am Esch, Hauptstraße, Huntlosen). Alles andere gilt als auswärts.
- Störung: Liefert fussball.de mindestens 4 Stunden nichts Lesbares (frühestens beim zweiten Fehlversuch in Folge), steht in `spieltag/status.json` `"stoerung": true`, die Seite zeigt dann das normale fussball.de-Widget (`?w=verein-spiele`). Der Commit heißt dann „STOERUNG Spieltag-Kalender: …“. Ein Flow in Office 365 liest diese Commits und schreibt an das Sammelpostfach der Abteilungsleitung (Vorlage `spieltag-stoerung`, Steckbrief im SharePoint unter 05_Vorlagen/E-Mail/eingang).
- Von Hand aktualisieren: Actions > „Spieltag-Kalender holen“ > Run workflow.

## Wann laufen die Abrufe? Taktgeber in Office 365 (seit 16.12.2026)

GitHub hält die eingestellten Zeitpläne nicht zuverlässig ein (im Dezember 2026 lief jeder Abruf oft nur einmal am Tag).
Deshalb stößt ein Flow im Office 365 des TSV die Abrufe zu festen Zeiten an, so wie beim Kinderschutz-Pass:

- Flow „Fußballseite: Taktgeber für die Abrufe“ in Power Automate, Lösung „Fussballabteilung Automatisierungen“. Er nutzt die vorhandene GitHub-Verbindung von Power Automate (kein eigener Schlüssel, kein Ablaufdatum) und schickt ein Startsignal an dieses Projekt (`repository_dispatch`).
- Läuft alle 15 Minuten von 6:00 bis 23:45 Uhr deutscher Zeit und schickt jeweils die fälligen Signale:
  - `takt-instagram`: jedes Mal,
  - `takt-spieltag`: Mo–Fr 6:45, 11:45, 17:45 Uhr, Sa/So 6:45, 8:45, 10:45, 12:45, 15:45, 18:45 Uhr,
  - `takt-neuigkeiten`: 6:45, 9:45, 12:45, 15:45, 18:45, 21:45 Uhr,
  - `takt-tabellen`: 22:45 Uhr.
- Zeiten ändern: im Flow im Schritt „Faellige_Abrufe“. Die Abläufe in `.github/workflows/` müssen dafür nicht geändert werden.
- Die Zeitpläne (`cron`) in `.github/workflows/` bleiben als Reserve stehen. Laufen sie zusätzlich, schadet das nicht.
- Der Kinderschutz-Abgleich hat seinen eigenen Flow und hängt nicht am Taktgeber.
- Geprüft am 16. und 17.12.2026: alle Läufe pünktlich (wenige Sekunden nach der Planzeit) und fehlerfrei. In GitHub erkennt man die Läufe des Taktgebers unter Actions am Auslöser `repository_dispatch`.

## Meldungen per Mail (seit 07.12.2026)

Mails an das Sammelpostfach der Abteilungsleitung kommen nur, wenn wirklich jemand entscheiden muss:
- Störung eines Abrufs bzw. wieder in Ordnung,
- eine unbekannte Mannschaft spielt eine **Meisterschaft** (neue Mannschaft oder Umbenennung zur Saison),
- eine bekannte Mannschaft fehlt in der Vereinsliste, eine Tabelle pausiert ungewöhnlich lange,
- der Wochenvergleich mit fussball.de findet Abweichungen (siehe unten) oder ist seit über zwei Wochen nicht gelaufen.

Still (ohne Mail) behandelt werden Hallen-, Turnier-, Freundschafts- und Pokaleinträge, für die fussball.de eigene
„Mannschaften“ anlegt: Die Startseite zeigt sie unter der Altersklasse (z. B. „C-Jugend U15“), die Mannschaftsseite nur,
wenn es in der Altersklasse genau eine Seite gibt. Sie stehen in `spieltag/status.json` unter `ohne_zuordnung_still`
bzw. in `tabellen/status.json` unter `uebergangen` (dort nach 4 Wochen neu geprüft).

## Wochenvergleich mit fussball.de (seit 26.12.2026)

Prüft einmal in der Woche, ob Spielpläne und Tabellen der Homepage stimmen, damit ein Fehler nicht wochenlang unbemerkt bleibt.

- Läuft montags direkt nach „Tabellen holen“ (ca. 22:50 Uhr), Ablauf `.github/workflows/vergleich.yml`, Skript `vergleich/vergleich.py`. Braucht keine eigene Uhrzeit im Taktgeber.
- Verglichen werden alle künftigen Spiele (Datum, Uhrzeit, Gegner, Absagen, Turniere, richtige Mannschaftsseite), jede Zeile jeder Tabelle und ob die Homepage den neuesten Stand ausliefert.
- Er liest bei fussball.de andere Seiten als die Abrufe und nutzt einen eigenen Leser, damit er nicht dieselben Fehler macht.
- Bei Abweichungen holt er die Daten frisch und vergleicht noch einmal. Nur was dann noch falsch ist, wird gemeldet. An der Homepage ändert er nichts.
- Ergebnis: `vergleich/bericht.json`. Bei Abweichungen beginnt der Commit mit „HINWEIS Tabellen: Wochenvergleich …“, der vorhandene Flow „Fußballseite: Störungen melden“ schickt daraus die Mail (Betreff „Tabellen Fußballseite: Hinweis“, auch wenn es um Spielpläne geht). Der Flow wurde dafür nicht geändert. Mailweg mit einer Testmail geprüft am 26.12.2026.
- Von Hand starten: Actions > „Wochenvergleich mit fussball.de“ > Run workflow.
