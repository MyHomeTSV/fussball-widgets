# Übergabe: Spiele und Tabelle auf den Mannschaftsseiten (Stand 06.12.2026)

Für den Chat „TSV Fußballseite Entwurf“ (Mannschaftsseiten, Vorschau, Contao).
Gebaut im Chat „Tabellen fussball.de“, abgestimmt mit Stefan am 05./06.12.2026.

## Kurz
Auf den 9 Mannschaftsseiten mit Tabelle steht statt des fussball.de-Tabellen-Widgets die **eigene Tabelle** von GitHub
(`tabellen/`, Daten holt GitHub selbst von fussball.de, keine Widgets mehr pro Saison/Runde anlegen).
Der Block „Spiele und Tabelle“ in `vorschau/<seite>.html` ist schon umgestellt. **Bitte so übernehmen und beim nächsten
Neubau der Seiten nicht überschreiben** – also die Vorlage/den Baukasten (Generator, Mannschaftsdaten, Contao-Code)
genauso anpassen, dass ein Neubau genau diesen Stand erzeugt.

## Entscheidungen von Stefan (bitte nicht ändern ohne Rückfrage)
- Keine Überschriften „Spiele“ und „Tabelle“ über den beiden Elementen, auch kein Liganame: beide beginnen direkt mit dem
  schwarzen Balken (fussball.de-Widget bzw. Tabellenkopf). Der Tabellenkopf hat dieselbe Höhe (52 px) und denselben
  Hintergrund wie der fussball.de-Balken.
- Spiele-Widget am PC 800 px hoch (vorher 1260/900). Freier Platz unter kurzen Jugendtabellen ist so gewollt („dann ist das halt so“).
- Am Handy: Spiele im Kasten 560 px mit Rahmen, weißem Auslaufen nach unten und dem Hinweis
  „Im Kasten wischen für weitere Spiele“ darunter. Reihenfolge bleibt: erst Spiele, dann Tabelle.
- Tabelle: alle Spalten, Trend-Pfeile, Vereinslogos, eigene Zeile hellrot **ohne** roten Balken; links Striche
  Aufstieg grün / Relegation orange / Abstieg rot; unten Stand und Legende. Keine Tabellenplatz-Kachel.
- Das Aussehen der Tabelle selbst wird nur in `tabellen/index.html` geändert (eine Datei für alle Seiten).
  Auf den Mannschaftsseiten steht nur der Einbau unten.
- Seiten ohne Tabelle (E-, F-, G-Jugend, Bambini, Ü32, Ü48) bleiben wie sie sind.

## Seiten
| Seite | `m=` (Tabelle) | Spiele-Widget `?w=` | feste Ersatzhöhe Tabelle |
|---|---|---|---|
| erste-herren.html | `1-herren` | `1-herren-spiele` | 820 px |
| zweite-herren.html | `2-herren` | `2-herren-spiele` | 730 px |
| dritte-herren.html | `3-herren` | `3-herren-spiele` | 730 px |
| a-jugend.html | `a-jugend` | `a-jugend-spiele` | 550 px |
| b-jugend.html | `b-jugend` | `b-jugend-spiele` | 420 px |
| c-jugend.html | `c1-jugend` | `c1-jugend-spiele` | 460 px |
| c-jugend-2.html | `c2-jugend` | `c2-jugend-spiele` | 420 px |
| d-jugend.html | `d1-jugend` | `d1-jugend-spiele` | 420 px |
| d-jugend-2.html | `d2-jugend` | `d2-jugend-spiele` | 460 px |

Ersatzhöhe = Höhe ohne Skript (ca. 100 px + 45 px je Mannschaft). Mit dem Skript passt sich die Höhe selbst an.

## 1. CSS (einmal pro Seite, direkt nach `.tm-w iframe{display:block;width:100%;border:0}`)
```css
/* Spiele-Kasten: am Handy als eigener, scrollbarer Kasten erkennbar (Stefan, 06.12.) */
.tm-spiele{position:relative}
.tm-wisch{display:none}
@media (max-width:700px){
.tm-w{gap:34px}
.tm-spiele{border:1px solid #cfcac4;border-radius:6px;overflow:hidden;box-shadow:inset 0 0 0 1px #fff}
.tm-spiele iframe{height:560px!important}
.tm-spiele::after{content:"";position:absolute;left:0;right:0;bottom:0;height:64px;pointer-events:none;background:linear-gradient(rgba(255,255,255,0),#fff 85%)}
.tm-wisch{display:block;margin:8px 0 0;font-size:14px;color:#666}
.tm-wisch .fa{color:#e3001b;margin-right:4px}
}
```

## 2. HTML-Block (Beispiel 1. Herren, für andere Seiten `?w=`, `m=`, Titel und Ersatzhöhe aus der Tabelle oben)
```html
<div class="tm-box tm-in"><div class="tm-w"><div><div class="tm-spiele"><iframe src="https://myhometsv.github.io/fussball-widgets/?w=1-herren-spiele" style="height:800px" loading="lazy" title="Spiele 1. Herren (fussball.de)"></iframe></div><div class="tm-wisch"><i class="fa fa-hand-o-up"></i> Im Kasten wischen für weitere Spiele</div></div><div><iframe class="tm-tab-auto" src="https://myhometsv.github.io/fussball-widgets/tabellen/?m=1-herren&amp;v=d" style="height:820px" loading="lazy" title="Tabelle 1. Herren"></iframe><script>/* Eigene Tabelle (GitHub MyHomeTSV/fussball-widgets/tabellen): Höhe passt sich dem Inhalt an. Ohne Skript bleibt die feste Höhe. */addEventListener("message",function(e){if(e.origin!=="https://myhometsv.github.io"||!e.data||!e.data.tsvTabelle)return;document.querySelectorAll("iframe.tm-tab-auto").forEach(function(f){if(f.contentWindow===e.source)f.style.height=Math.ceil(e.data.tsvTabelle)+"px";});});</script></div></div></div>
```

Das Skript im Block (nur Höhenanpassung, nimmt nur Nachrichten von myhometsv.github.io an):
```html
<script>/* Eigene Tabelle (GitHub MyHomeTSV/fussball-widgets/tabellen): Höhe passt sich dem Inhalt an. Ohne Skript bleibt die feste Höhe. */addEventListener("message",function(e){if(e.origin!=="https://myhometsv.github.io"||!e.data||!e.data.tsvTabelle)return;document.querySelectorAll("iframe.tm-tab-auto").forEach(function(f){if(f.contentWindow===e.source)f.style.height=Math.ceil(e.data.tsvTabelle)+"px";});});</script>
```

## 3. Contao
Derselbe Block und dasselbe CSS kommen später so in die Contao-Elemente der Mannschaftsseiten
(Contao nur auf Stefans ausdrückliche Bitte). Die Tabelle wird per iframe von `https://myhometsv.github.io/fussball-widgets/tabellen/` geladen.

## 4. Was bei Fehlern passiert (zur Info)
- Ist die eigene Tabelle älter als 8 Tage oder fehlt sie, zeigt die Seite von selbst das alte fussball.de-Tabellen-Widget
  (Rückfall, Nummern in `widgets.json`), notfalls einen Knopf zu fussball.de. Deshalb die Tabellen-Widgets in
  `widgets.json` vorerst **nicht löschen**.
- Störungen meldet GitHub per Mail an abteilungsleiter-fussball@ (Flows „Fußballseite: Störungen melden“ und „Abruf-Wächter“).

## 5. Prüfen nach dem Übernehmen
1. Generator/Vorlage anpassen, Seiten neu bauen.
2. `git diff vorschau/` – der Block „Spiele und Tabelle“ und das CSS dürfen sich gegenüber diesem Stand nicht ändern.
3. Eine Seite am PC und in `vorschau/handy.html` ansehen.

Ausführlich: `WIDGETS.md`, Abschnitt „Eigene Tabellen“.
