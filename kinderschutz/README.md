# Kinderschutz-Pass auf den Trainerkarten (seit 07.12.2026, Testphase)

Auf den Mannschaftsseiten bekommt jede Trainerkarte mit TSV-Mailadresse einen versteckten Chip
„TSV Kinderschutz-Pass“. Sichtbar wird er nur, wenn die Person einen gültigen Pass hat.

## Ablauf

1. **Quelle** ist die Pass-Liste im SharePoint der Fußballabteilung:
   `General/14_Kinderschutz/03_Kinderschutz-Pass/Pässe/Kinderschutz-Pässe Liste.xlsx`.
2. **Flow in Office 365** (Power Automate, täglich nachts): liest die Liste und schickt GitHub über den
   Baustein „GitHub – Create a repository dispatch event“ ein Signal.
   - Owner `MyHomeTSV`, Repository `fussball-widgets`, Event Name `kinderschutz-paesse`
   - Event Payload: `{"paesse": [ {"mail": "...", "bis": "03.12.2027", "bereich": "Fußballabteilung"}, ... ]}`
3. **GitHub** (`.github/workflows/kinderschutz.yml`, `abgleich.py`):
   - macht aus jeder Mail einen unkenntlichen Schlüssel (Prüfsumme). Mailadressen werden nirgends gespeichert.
   - schreibt `paesse.json` (nur Schlüssel und Ablaufdatum), `chips.css` und `status.json`.
   - läuft zusätzlich jeden Tag ohne Signal, damit abgelaufene Pässe von selbst verschwinden.
4. **Seiten** binden `chips.css` per `@import` im Element 01 ein (kein JavaScript, das filtert Contao heraus).
   Code dafür: `bauen.py` der Mannschaftsseiten (`KS_SALZ`, `ks_schluessel`, `lizenzen`).

Die Schlüssel-Regel (`SALZ` hier, `KS_SALZ` in bauen.py) muss an beiden Stellen gleich bleiben.

## Sicherungen

- Signal mit weniger als der Hälfte der bisher gültigen Pässe (ab 4 Pässen): alter Stand bleibt, Störung.
- Länger als 3 Tage kein Signal: Störung. Abgelaufene Chips verschwinden trotzdem.
- Meldung über den Commit-Text (`STOERUNG …` / `WIEDER OK …`) im Feed
  `https://github.com/MyHomeTSV/fussball-widgets/commits/main/kinderschutz/status.json.atom`,
  wie beim Spieltag-Kalender.

## Wer bekommt einen Chip?

Nur Karten mit TSV-Mailadresse. Hat ein Trainer keine Mail auf der Karte, kann in `mannschaften.json`
das Feld `"ks_mail"` gesetzt werden (wird nicht angezeigt). Es muss die Mailadresse sein, mit der die
Person den Pass gemacht hat.

## Startbestand

Bis der Flow läuft, steht in `paesse.json` ein Startbestand von Hand (Stand 07.12.2026: 3 Pässe).
Solange noch nie ein Signal kam, wird keine Störung gemeldet.
