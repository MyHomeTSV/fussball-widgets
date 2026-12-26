# Widgets für die Homepage (Stand 03.12.2026)

In Contao steht je Widget ein iframe mit der Adresse aus der Tabelle. Die Adresse enthält einen festen Namen.
Welches fussball.de-Widget dahintersteckt, steht in `widgets.json`. Muss ein Widget getauscht werden, ändert man nur dort die `id`; die Homepage bleibt unverändert.

| Mannschaft | Widget | Adresse für den iframe |
|---|---|---|
| Verein | Spiele Verein | https://myhometsv.github.io/fussball-widgets/?w=verein-spiele |
| 1. Herren | Letzte/Nächste Spiele | https://myhometsv.github.io/fussball-widgets/?w=1-herren-spiele |
| 1. Herren | Tabelle | https://myhometsv.github.io/fussball-widgets/?w=1-herren-tabelle |
| 1. Herren | Nächstes Spiel | https://myhometsv.github.io/fussball-widgets/?w=1-herren-naechstes-spiel |
| 2. Herren | Letzte/Nächste Spiele | https://myhometsv.github.io/fussball-widgets/?w=2-herren-spiele |
| 2. Herren | Tabelle | https://myhometsv.github.io/fussball-widgets/?w=2-herren-tabelle |
| 3. Herren | Letzte/Nächste Spiele | https://myhometsv.github.io/fussball-widgets/?w=3-herren-spiele |
| 3. Herren | Tabelle | https://myhometsv.github.io/fussball-widgets/?w=3-herren-tabelle |
| Ü32 | Letzte/Nächste Spiele | https://myhometsv.github.io/fussball-widgets/?w=ue32-spiele |
| A-Jugend U19 | Letzte/Nächste Spiele | https://myhometsv.github.io/fussball-widgets/?w=a-jugend-spiele |
| A-Jugend U19 | Tabelle | https://myhometsv.github.io/fussball-widgets/?w=a-jugend-tabelle |
| B-Jugend U17 | Letzte/Nächste Spiele | https://myhometsv.github.io/fussball-widgets/?w=b-jugend-spiele |
| B-Jugend U17 | Tabelle | https://myhometsv.github.io/fussball-widgets/?w=b-jugend-tabelle |
| 1. C-Jugend U15 | Letzte/Nächste Spiele | https://myhometsv.github.io/fussball-widgets/?w=c1-jugend-spiele |
| 1. C-Jugend U15 | Tabelle | https://myhometsv.github.io/fussball-widgets/?w=c1-jugend-tabelle |
| 2. C-Jugend U15 | Letzte/Nächste Spiele | https://myhometsv.github.io/fussball-widgets/?w=c2-jugend-spiele |
| 2. C-Jugend U15 | Tabelle | https://myhometsv.github.io/fussball-widgets/?w=c2-jugend-tabelle |
| 1. D-Jugend U13 | Letzte/Nächste Spiele | https://myhometsv.github.io/fussball-widgets/?w=d1-jugend-spiele |
| 1. D-Jugend U13 | Tabelle | https://myhometsv.github.io/fussball-widgets/?w=d1-jugend-tabelle |
| 2. D-Jugend U13 | Letzte/Nächste Spiele | https://myhometsv.github.io/fussball-widgets/?w=d2-jugend-spiele |
| 2. D-Jugend U13 | Tabelle | https://myhometsv.github.io/fussball-widgets/?w=d2-jugend-tabelle |
| 1. E-Jugend U11 | Letzte/Nächste Spiele | https://myhometsv.github.io/fussball-widgets/?w=e1-jugend-spiele |
| 2. E-Jugend U11 | Letzte/Nächste Spiele | https://myhometsv.github.io/fussball-widgets/?w=e2-jugend-spiele |
| F-Jugend U9 | Letzte/Nächste Spiele | https://myhometsv.github.io/fussball-widgets/?w=f-jugend-u9-spiele |
| F-Jugend U8 I | Letzte/Nächste Spiele | https://myhometsv.github.io/fussball-widgets/?w=f-jugend-u8-1-spiele |
| F-Jugend U8 II | Letzte/Nächste Spiele | https://myhometsv.github.io/fussball-widgets/?w=f-jugend-u8-2-spiele |
| G-Jugend U7 I | Letzte/Nächste Spiele | https://myhometsv.github.io/fussball-widgets/?w=g-jugend-u7-1-spiele |
| G-Jugend U7 II | Letzte/Nächste Spiele | https://myhometsv.github.io/fussball-widgets/?w=g-jugend-u7-2-spiele |

## Spieltag-Kalender

Eigener Kalender aller Mannschaften für den roten Spieltag-Streifen: https://myhometsv.github.io/fussball-widgets/spieltag/
Braucht kein Widget bei fussball.de und keine Pflege zur neuen Saison. Nur wenn eine Mannschaft neu gemeldet wird, ggf. eine Regel in `spieltag/mannschaften.json` ergänzen (eine Mail an das Sammelpostfach der Abteilungsleitung weist darauf hin). Details im README. Wann die Abrufe laufen, steuert der Taktgeber-Flow in Office 365 (README, Abschnitt „Wann laufen die Abrufe?“).

## Tabellen der Jugend

A- bis D-Jugend haben seit 03.12.2026 Tabellen-Widgets wie die Herren (Festlegung von Stefan). Jugendtabellen wechseln mit jeder Runde (Herbst, Frühjahr), deshalb müssen diese sechs Widgets zweimal im Jahr neu angelegt werden (siehe Pflege). Die aktuellen gelten für die Herbst-Staffeln 2026/27.

E- bis G-Jugend spielen nach den NFV-Regeln ohne öffentliche Tabellen. Die Links unten bleiben als Rückfall, falls ein Widget einmal fehlt.

| Mannschaft | Link „Tabelle bei fussball.de“ |
|---|---|
| A-Jugend U19 | https://www.fussball.de/mannschaft/jsg-grossenkneten-u19-tsv-grossenkneten-niedersachsen/-/team-id/011MIACTUS000000VTVG0001VTR8C1K7 |
| B-Jugend U17 | https://www.fussball.de/mannschaft/jsg-grossenkneten-u17-tsv-grossenkneten-niedersachsen/-/team-id/011MID9C4O000000VTVG0001VTR8C1K7 |
| 1. C-Jugend U15 | https://www.fussball.de/mannschaft/jsg-grossenkneten-u15-i-tsv-grossenkneten-niedersachsen/-/team-id/011MI9GQI4000000VTVG0001VTR8C1K7 |
| 2. C-Jugend U15 | https://www.fussball.de/mannschaft/jsg-grossenkneten-u15-ii-tsv-grossenkneten-niedersachsen/-/team-id/02TIPIA7KO000000VS5489BSVUALD4UK |
| 1. D-Jugend U13 | https://www.fussball.de/mannschaft/jsg-grossenkneten-u13-i-tsv-grossenkneten-niedersachsen/-/team-id/011MICRLBK000000VTVG0001VTR8C1K7 |
| 2. D-Jugend U13 | https://www.fussball.de/mannschaft/jsg-grossenkneten-u13-ii-tsv-grossenkneten-niedersachsen/-/team-id/0166BDIH7G000000VV0AG80NVUJG11OK |
| 1. E-Jugend U11 | https://www.fussball.de/mannschaft/tsv-grossenkneten-u11-i-tsv-grossenkneten-niedersachsen/-/team-id/02ELE0DF2O000000VS5489B1VUG7DPRH |
| 2. E-Jugend U11 | https://www.fussball.de/mannschaft/tsv-grossenkneten-u11-ii-tsv-grossenkneten-niedersachsen/-/team-id/02ELE0RSHS000000VS5489B1VUG7DPRH |

## Eigene Tabellen (statt Tabellen-Widgets, ab 05.12.2026, zuerst nur Vorschau 1. Herren)

Daten holt GitHub selbst von fussball.de (`tabellen/`, Details in `tabellen/abruf.py`). Kein Neuanlegen zur neuen Saison oder Runde.
Fehlt die eigene Tabelle oder ist sie älter als 8 Tage, zeigt die Seite von selbst das Tabellen-Widget aus dieser Liste (Rückfall).

Einbau auf einer Mannschaftsseite (Beispiel 1. Herren, Namen wie in `tabellen/mannschaften.json`):

```html
<iframe class="tm-tab-auto" src="https://myhometsv.github.io/fussball-widgets/tabellen/?m=1-herren&amp;v=d" style="height:820px" loading="lazy" title="Tabelle 1. Herren"></iframe>
```
Dazu einmal pro Seite das Skript aus `tabellen/UEBERGABE_mannschaftsseiten.md` (Abschnitt 4), es passt die Höhen an.

Über Spielen und Tabelle steht keine Überschrift: beide beginnen direkt mit dem schwarzen Balken (gleiche Höhe und gleicher Hintergrund wie bei fussball.de). Das kleine Skript passt die Höhe an die Tabelle an (Handy und PC). Ohne Skript bleiben 820 px, das reicht für 16 Mannschaften.
Namen für `m=`: 1-herren, 2-herren, 3-herren, a-jugend, b-jugend, c1-jugend, c2-jugend, d1-jugend, d2-jugend, e1-jugend, e2-jugend (E-Jugend seit 07.12.2026, ohne fussball.de-Tabellen-Widget: Rückfall ist der Knopf zu fussball.de).

## Nächste Spiele (statt Spiele-Widgets auf den Mannschaftsseiten, ab 06.12.2026)

Eigene Liste der nächsten Spiele je Mannschaft: `https://myhometsv.github.io/fussball-widgets/spieltag/mannschaft.html?m=<name>`.
Daten: `spieltag/je_mannschaft/<name>.json`, holt der Spieltag-Abruf (bis 16 Wochen voraus, Tests in `spieltag/test/`).
Namen: die 11 aus `tabellen/mannschaften.json` und für Seiten ohne Tabelle die aus `mannschaftsseiten` in `spieltag/mannschaften.json`
(ue32, e1-jugend, e2-jugend) sowie die Sammellisten `f-jugend` und `g-jugend` (seit 07.12.2026: alle Spiele der Altersklasse
in einer Liste mit Filter je Mannschaft, Kürzel aus dem fussball.de-Namen; neue oder wegfallende Mannschaften kommen von selbst).
Der Knopf „Alle Spiele“ zeigt das Widget `<name>-spiele` aus dieser Liste, bei den Sammellisten das Widget der gefilterten
Mannschaft (Zuordnung `widgets` in `spieltag/mannschaften.json`); ist der Abruf gestört oder älter als 3 Tage, erscheint es von selbst.
Einbau, Skript und Höhen: `tabellen/UEBERGABE_mannschaftsseiten.md`.

## Logo-Laufband „Danke an alle, die uns unterstützen“

Band mit den Firmen und Förderern, die Mannschaften oder das Stadion ausgestattet haben (Trikots, Jacken, Bälle, seit 20.12.2026 der Defibrillator der Volksbank, seit 21.12.2026 auch Förderprogramme wie LAGFA-Mikroförderung und Lotto-Sport-Stiftung). Satz darüber in Contao (Element 9060): „Sie alle haben unsere Mannschaften und unser Stadion schon unterstützt.“ https://myhometsv.github.io/fussball-widgets/partner/
In Contao als iframe, Höhe 158 px: `<iframe src="https://myhometsv.github.io/fussball-widgets/partner/" style="display:block;width:100%;height:158px;border:0" loading="lazy" title="Firmen und Förderer, die unsere Mannschaften und unser Stadion unterstützen"></iframe>`

- Läuft langsam durch und hält an, wenn man mit der Maus darüberfährt; am Handy langsamer. Wer „weniger Bewegung“ eingestellt hat, sieht eine ruhige Reihe zum Wischen.
- Die Kästen sind bewusst nicht verlinkt, auch wenn in der Excel eine Webseite steht.
- Fehlt ein Logo, steht der Firmenname als Schriftzug im Kasten.

**Pflege:** Einzige Quelle ist die Excel `Sponsoren_Kleidung_Logos.xlsx` im SharePoint (16_VeranstaltungenUndProjekte/2026-12 Homepage Relaunch Fußball, Blatt „Kleidungssponsoren“, Logos in `02_Logos`). Neue Zeile eintragen (auch Förderer wie Stiftungen oder Förderprogramme, wenn wir mit ihnen werben dürfen), Logo in `02_Logos/Mannschaftssponsoren` legen. Danach im Chat Bescheid sagen: Claude lädt Excel und Logos, führt `partner/aus_excel.py <Excel> <Ordner 02_Logos>` aus und lädt `partner.json` und `partner/logos` hoch. Am Code muss niemand etwas ändern.

Regeln von `aus_excel.py`: je Firma ein Kasten (mehrere Zeilen derselben Firma werden zusammengefasst), Zeile darunter „Was · Mannschaft · Jahr“. Nicht ins Band kommen „Nachwuchsförderer (Kollektiv)“ (die stehen auf der Tafel) und alte Einträge ohne Logo „vor dem Zwei-Jahres-Zeitraum“. Optionale Spalten in der Excel: „Im Band“ (ja/nein) und „Zeile im Band“ (eigener Text).

## Schaufenster Fußball (seit 26.12.2026)

Wechselnde Themen oben auf der Fußballseite. Themen und Bilder liegen in `schaufenster/`, Pflege siehe `schaufenster/README.md`.

## Laufband „Zukunft vereint“ (seit 26.12.2026)

Logos der Partner und Unterstützer der Spendenaktion, unten in der Kachel „Zukunft vereint“ auf der Startseite des Gesamtvereins (tsv-grossenkneten.de, Karussell). Liegt in `zukunft-vereint/`, eigene Liste, unabhängig vom Laufband der Fußballseite (`partner/`). Neues Logo: Bild (höchstens 420 × 150 Pixel, weißer Hintergrund) in `zukunft-vereint/logos/` ablegen und in `zukunft-vereint/partner.json` eintragen, sofort live. Die Startseite nutzt außerdem `schaufenster/bilder/ortspokal.jpg`, `wintercup-eisbaer2.jpg` und `uw-foerdertafel-nah.jpg`: diese Dateien nicht löschen oder umbenennen.

`tsv-startseite/bilder/`: Bilder der beiden Fußball-Kacheln und der Fanshop-Kachel im selben Karussell (Jubelfoto, zwei Handyansichten, Fanshop-Artikel). Nicht löschen, umbenennen oder überschreiben.

## Pflege

- Herren-Tabellen (1., 2., 3. Herren): zu jeder neuen Saison im Sommer bei fussball.de (Vereinskonto, Meine Widgets) neu anlegen, Website `https://myhometsv.github.io/fussball-widgets/`, und die neue id in `widgets.json` eintragen.
- Spiele-Widgets laufen von selbst weiter. Nur wenn eine Mannschaft bei fussball.de neu gemeldet wird, braucht sie ein neues Widget (id in `widgets.json` tauschen).
- Jugend-Tabellen (A bis D): zu jeder neuen Runde (Frühjahr und Herbst) bei fussball.de unter Meine Widgets neu anlegen (Typ Tabelle, passende Staffel, Website wie oben), Namen nach dem Muster „Homepage - A-Jugend U19 - Tabelle Frühjahr 26/27“, und die neue id in `widgets.json` eintragen. Die Homepage muss dafür nicht geändert werden.
