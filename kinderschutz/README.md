# Kinderschutz-Pass auf den Trainerkarten (seit 07.12.2026, Testphase)

Auf den Mannschaftsseiten bekommt jede Trainerkarte mit TSV-Mailadresse einen versteckten Chip
„TSV Kinderschutz-Pass“. Sichtbar wird er nur, wenn die Person einen gültigen Pass hat.

## Ablauf

1. **Quelle** ist die Pass-Liste im SharePoint der Fußballabteilung:
   `General/14_Kinderschutz/03_Kinderschutz-Pass/Pässe/Kinderschutz-Pässe Liste.xlsx`.
2. **Flow in Office 365** „Kinderschutz-Pass: Homepage-Abgleich“ (Power Automate, eingerichtet 07.12.2026, täglich 02:30 UTC,
   Umgebung Default, Excel-Verbindung stefan.meyer@, GitHub-Verbindung MyHomeTSV): liest die Tabelle `Paesse`, wählt Name,
   E-Mail, Gültig bis und Bereich aus (Aktion „Auswählen“) und schickt GitHub über den
   Baustein „GitHub – Create a repository dispatch event“ ein Signal.
   - Owner `MyHomeTSV`, Repository `fussball-widgets`, Event Name `kinderschutz-paesse`
   - Event Payload: `{"paesse": [ {"name": "...", "mail": "...", "bis": "03.12.2027", "bereich": "Fußballabteilung"}, ... ]}`
3. **GitHub** (`.github/workflows/kinderschutz.yml`, `abgleich.py`):
   - macht aus Name und Mail unkenntliche Schlüssel (Prüfsummen). Namen und Mails werden nirgends gespeichert.
   - Erkannt wird am Namen (Reihenfolge, Groß/klein, Umlaute egal, Spitzname in Klammern zählt) ODER an der
     Mail. Eine private Mail im Pass ist also kein Problem, solange der Name passt.
   - schreibt `paesse.json` (nur Schlüssel und Ablaufdatum), `chips.css` und `status.json`.
   - läuft zusätzlich jeden Tag ohne Signal, damit abgelaufene Pässe von selbst verschwinden.
4. **Hinweis „ohne_karte“** in `status.json`: gültige Pässe, zu denen keine Karte auf den Fußballseiten passt
   (Tippfehler, zweiter Vorname, anderer Spitzname, steht auf keiner Seite). Keine Störung, sondern Routine:
   in `mannschaften.json` bei der Person `"ks_namen": ["…"]` oder `"ks_mail": "…"` ergänzen und neu bauen.
5. **Seiten** binden `chips.css` per `@import` im Element 01 ein (kein JavaScript, das filtert Contao heraus).
   Code dafür: `bauen.py` der Mannschaftsseiten (`KS_SALZ`, `ks_namen`, `ks_schluessel`, `ks_chip`, `lizenzen`),
   auf der Fußball-Startseite bekommen die Vorstandskarten den Chip über `ks_chip` (bauen_start.py).

Die Schlüssel-Regel (`SALZ` hier, `KS_SALZ` in bauen.py) muss an beiden Stellen gleich bleiben.

## Sicherungen

- Signal mit weniger als der Hälfte der bisher gültigen Pässe (ab 4 Pässen): alter Stand bleibt, Störung.
- Länger als 3 Tage kein Signal: Störung. Abgelaufene Chips verschwinden trotzdem.
- Mail: Vorlage `kinderschutz-stoerung` (SharePoint 00_Organisatorisches/05_Vorlagen/E-Mail, freigegeben 07.12.2026) über den Flow
  „Fußballseite: Störungen melden“ an das Sammelpostfach der Abteilungsleitung.
- Meldung über den Commit-Text (`STOERUNG …` / `WIEDER OK …`) im Feed
  `https://github.com/MyHomeTSV/fussball-widgets/commits/main/kinderschutz/status.json.atom`,
  wie beim Spieltag-Kalender.

## Wer bekommt einen Chip?

Alle Trainerkarten der Mannschaftsseiten und die Vorstandskarten der Fußball-Startseite. Bei Trainern unter 18
zählt der volle Name aus den Daten (auf der Karte steht nur das Kürzel). Zusätze, die nicht angezeigt werden:
`"ks_namen"` (weitere Schreibweisen) und `"ks_mail"` (z. B. private Mail aus dem Pass).

## Startbestand (erledigt)

Seit dem ersten Lauf des Flows am 07.12.2026 kommt der Bestand aus der Liste.

### Früher

Bis der Flow läuft, steht in `paesse.json` ein Startbestand von Hand (Stand 07.12.2026: 3 Pässe, Laufzeit je ein Jahr).
Solange noch nie ein Signal kam, wird keine Störung gemeldet.
