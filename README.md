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

- Quelle: kostenloses Behold-Konto des Vereins (abteilungsleiter-fussball@tsv-grossenkneten.de), Feed „Homepage Fussball“, verbunden mit @tsvgrossenknetenfussball.
- GitHub holt die Beiträge zweimal am Tag (`.github/workflows/instagram.yml`) und speichert Bilder und Liste in `instagram/`. Die Homepage lädt also nichts direkt von Instagram oder Behold.
- Beitrag nicht auf der Homepage zeigen: Instagram-Link in `instagram/ausblenden.txt` eintragen.
- Fällt Behold aus, bleiben die letzten Beiträge stehen. Instagram-Verbindung abgelaufen: bei Behold anmelden, unter Sources neu verbinden.
- Von Hand aktualisieren: Actions > „Instagram-Beitraege holen“ > Run workflow.
