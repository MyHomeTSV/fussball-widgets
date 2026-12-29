# Übergabe: Spiele und Tabelle auf den Mannschaftsseiten (Stand 06.12.2026, abends)

Für den Chat „TSV Fußballseite Entwurf“ (Mannschaftsseiten, Vorschau, Contao).
Gebaut im Chat „Tabellen fussball.de“, abgestimmt mit Stefan am 05./06.12.2026.

## Kurz
Auf **allen Mannschaftsseiten mit Spielen** (15 Seiten, auch E-, F-, G-Jugend und Ü32) steht statt des fussball.de-Spiele-Widgets
die eigene Liste **„Nächste Spiele“** von GitHub (`spieltag/mannschaft.html?m=…`). Auf den 11 Seiten mit Tabelle steht daneben
die **eigene Tabelle** (`tabellen/?m=…&v=d`). Die Daten holt GitHub selbst bei fussball.de; Widgets müssen nicht mehr pro
Saison oder Runde angelegt werden.

Die Blöcke in `<seite>.html` (Vorschau, seit 29.12.2026 nur noch im SharePoint unter `04_Code/Vorschau/`) sind schon umgestellt. **Bitte so übernehmen und beim nächsten Neubau der Seiten nicht
überschreiben** – also die Vorlage/den Baukasten (Generator, Mannschaftsdaten, Contao-Code) so anpassen, dass ein Neubau genau
diesen Stand erzeugt.

## Entscheidungen von Stefan (bitte nicht ändern ohne Rückfrage)
- Seiten mit Tabelle: keine Überschriften „Spiele“ und „Tabelle“, auch kein Liganame. Beide Elemente beginnen direkt mit dem
  schwarzen 52-px-Balken („Nächste Spiele“ bzw. Tabellenkopf, gleicher Hintergrund wie bei fussball.de).
- Nächste Spiele: Karten mit Wochentag/Datum, Uhrzeit, Wettbewerb, Gegner mit Logo, „Heim am Esch“/„Auswärts in …“ und Platz.
  Am PC so viele Spiele, wie neben die Tabelle (bzw. den Nachbarkasten) passen, mindestens 4; am Handy 4, darunter die Tabelle.
  Hallenturniere kommen mit hinein (eine Karte je Turnier). Kein „letztes Spiel“/Ergebnis (entschieden 06.12.).
- Knopf „Alle Spiele ›“ im Balken bzw. „Alle Spiele und Ergebnisse ›“ unten: zeigt im selben Kasten das fussball.de-Widget
  der Mannschaft (Ergebnisse mit dem Pfeil links), „‹ Nächste Spiele“ schaltet zurück. Kein drittes Element.
- Der frühere Wisch-Kasten am Handy (560 px, „Im Kasten wischen …“) ist entfallen, ebenso sein CSS.
- Tabelle: alle Spalten, Trend-Pfeile, Vereinslogos, eigene Zeile hellrot **ohne** roten Balken; links Striche
  Aufstieg grün / Relegation orange / Abstieg rot; unten Stand und Legende.
- Aussehen nur an einer Stelle ändern: Spiele in `spieltag/mannschaft.html`, Tabelle in `tabellen/index.html`
  (je eine Datei für alle Seiten). Auf den Mannschaftsseiten steht nur der Einbau unten.
- E-Jugend (seit 07.12.2026): spielt in der Kreisklasse mit Tabelle, Aufbau wie D-Jugend; die Spielform steht als eigener
  Kasten „Spielform“ darunter (Bild mit drei Kacheln, ohne „Ohne Tabelle“).
- Seiten ohne Tabelle (F-, G-Jugend, Ü32) behalten ihren Aufbau mit Überschrift „Spiele“ und Nachbarkasten
  (Spielform bzw. Hinweis); nur das Spiele-Widget ist durch „Nächste Spiele“ ersetzt. F- und G-Jugend: seit 07.12.2026 eine
  gemeinsame Liste je Altersklasse mit Filterknöpfen statt Reitern (`f-jugend`, `g-jugend`). Bambini und Ü48 haben keine Spiele und bleiben unverändert.

## Seiten
| Seite | Spiele `mannschaft.html?m=` | Tabelle `tabellen/?m=` | Ersatzhöhe Tabelle |
|---|---|---|---|
| erste-herren.html | `1-herren` | `1-herren` | 820 px |
| zweite-herren.html | `2-herren` | `2-herren` | 730 px |
| dritte-herren.html | `3-herren` | `3-herren` | 730 px |
| a-jugend.html | `a-jugend` | `a-jugend` | 550 px |
| b-jugend.html | `b-jugend` | `b-jugend` | 420 px |
| c-jugend.html | `c1-jugend` | `c1-jugend` | 460 px |
| c-jugend-2.html | `c2-jugend` | `c2-jugend` | 420 px |
| d-jugend.html | `d1-jugend` | `d1-jugend` | 420 px |
| d-jugend-2.html | `d2-jugend` | `d2-jugend` | 460 px |
| e-jugend.html | `e1-jugend` | `e1-jugend` | 460 px |
| e-jugend-2.html | `e2-jugend` | `e2-jugend` | 420 px |
| f-jugend.html | `f-jugend` (Sammelliste mit Filter, seit 07.12.) | – | – |
| g-jugend.html | `g-jugend` (Sammelliste mit Filter, seit 07.12.) | – | – |
| ue32.html | `ue32` | – | – |

Ersatzhöhe Spiele überall 470 px. Ersatzhöhe = Höhe ohne Skript; mit dem Skript passen sich die Höhen selbst an.
Der Knopf „Alle Spiele“ nutzt das Widget `<m>-spiele` aus `widgets.json` – diese Spiele-Widgets also **nicht löschen**.

## 1. CSS (einmal pro Seite mit Tabelle, direkt nach `.tm-w iframe{display:block;width:100%;border:0}`)
```css
/* Spiele und Tabelle untereinander (Handy): etwas mehr Abstand */
@media (max-width:700px){
.tm-w{gap:34px}
}
```
Die alten Regeln `.tm-spiele…` und `.tm-wisch…` werden nicht mehr gebraucht.

## 2. HTML-Block mit Tabelle (Beispiel 1. Herren; für andere Seiten `m=`, Titel und Ersatzhöhe aus der Tabelle oben)
```html
<div class="tm-box tm-in"><div class="tm-w"><div><iframe class="tm-sp-auto" src="https://myhometsv.github.io/fussball-widgets/spieltag/mannschaft.html?m=1-herren" style="height:470px" loading="lazy" title="Nächste Spiele 1. Herren"></iframe></div><div><iframe class="tm-tab-auto" src="https://myhometsv.github.io/fussball-widgets/tabellen/?m=1-herren&amp;v=d" style="height:820px" loading="lazy" title="Tabelle 1. Herren"></iframe><script>/* Eigene Tabelle und nächste Spiele (GitHub MyHomeTSV/fussball-widgets): Höhen passen sich an, neben der Tabelle bzw. dem Nachbarkasten stehen so viele Spiele, wie daneben passen. Ohne Skript bleiben die festen Höhen. */(function(){if(window.tsvSpieleSkript)return;window.tsvSpieleSkript=1;var Q="https://myhometsv.github.io";function platz(){document.querySelectorAll("iframe.tm-sp-auto").forEach(function(s){if(!s.contentWindow||!s.offsetParent)return;var sp=s.closest(".tm-w>div"),n=0;if(sp){var o=sp.getBoundingClientRect().top,v=s.getBoundingClientRect().top-o;[].forEach.call(sp.parentNode.children,function(d){if(d!==sp&&Math.abs(d.getBoundingClientRect().top-o)<5){var u=0;[].forEach.call(d.children,function(c){u=Math.max(u,c.getBoundingClientRect().bottom-o);});n=Math.max(n,u-v);}});}s.contentWindow.postMessage({tsvPlatz:Math.max(0,Math.round(n))},Q);});}addEventListener("message",function(e){if(e.origin!==Q||!e.data)return;var h=e.data.tsvTabelle||e.data.tsvSpiele;if(!h)return;var k=e.data.tsvTabelle?"iframe.tm-tab-auto":"iframe.tm-sp-auto";document.querySelectorAll(k).forEach(function(f){if(f.contentWindow===e.source)f.style.height=Math.ceil(h)+"px";});platz();});addEventListener("resize",platz);document.addEventListener("change",function(){setTimeout(platz,50);});if(window.ResizeObserver){var r=new ResizeObserver(platz);document.querySelectorAll(".tm-w>div").forEach(function(d){r.observe(d);});}})();</script></div></div></div>
```

## 3. Seiten ohne Tabelle (Beispiel F-Jugend; bis 07.12. auch E-Jugend)
Statt des bisherigen `<iframe src="…/?w=e1-jugend-spiele" …>` steht:
```html
<iframe class="tm-sp-auto" src="https://myhometsv.github.io/fussball-widgets/spieltag/mannschaft.html?m=e1-jugend" style="height:470px" loading="lazy" title="Nächste Spiele 1. E-Jugend (U11)"></iframe>
```
direkt danach (bei Reitern nur einmal pro Seite, nach dem ersten iframe) das Skript aus Abschnitt 4.

## 4. Das Skript (einmal pro Seite, nimmt nur Nachrichten von myhometsv.github.io an)
Passt die Höhen von Tabelle und Spielen an und sagt der Spiele-Liste, wie viel Platz neben ihr ist.
Es ersetzt das frühere Tabellen-Skript („Eigene Tabelle (GitHub …)“). Läuft es zweimal, arbeitet es nur einmal.
```html
<script>/* Eigene Tabelle und nächste Spiele (GitHub MyHomeTSV/fussball-widgets): Höhen passen sich an, neben der Tabelle bzw. dem Nachbarkasten stehen so viele Spiele, wie daneben passen. Ohne Skript bleiben die festen Höhen. */(function(){if(window.tsvSpieleSkript)return;window.tsvSpieleSkript=1;var Q="https://myhometsv.github.io";function platz(){document.querySelectorAll("iframe.tm-sp-auto").forEach(function(s){if(!s.contentWindow||!s.offsetParent)return;var sp=s.closest(".tm-w>div"),n=0;if(sp){var o=sp.getBoundingClientRect().top,v=s.getBoundingClientRect().top-o;[].forEach.call(sp.parentNode.children,function(d){if(d!==sp&&Math.abs(d.getBoundingClientRect().top-o)<5){var u=0;[].forEach.call(d.children,function(c){u=Math.max(u,c.getBoundingClientRect().bottom-o);});n=Math.max(n,u-v);}});}s.contentWindow.postMessage({tsvPlatz:Math.max(0,Math.round(n))},Q);});}addEventListener("message",function(e){if(e.origin!==Q||!e.data)return;var h=e.data.tsvTabelle||e.data.tsvSpiele;if(!h)return;var k=e.data.tsvTabelle?"iframe.tm-tab-auto":"iframe.tm-sp-auto";document.querySelectorAll(k).forEach(function(f){if(f.contentWindow===e.source)f.style.height=Math.ceil(h)+"px";});platz();});addEventListener("resize",platz);document.addEventListener("change",function(){setTimeout(platz,50);});if(window.ResizeObserver){var r=new ResizeObserver(platz);document.querySelectorAll(".tm-w>div").forEach(function(d){r.observe(d);});}})();</script>
```

## 5. Contao
Dieselben Blöcke und dasselbe CSS kommen später so in die Contao-Elemente der Mannschaftsseiten
(Contao nur auf Stefans ausdrückliche Bitte).

## 6. Was bei Fehlern passiert (zur Info)
- Spiele: Ist der Abruf gestört oder älter als 3 Tage, zeigt die Liste von selbst das fussball.de-Spiele-Widget.
  Keine Spiele angesetzt (Winter-/Sommerpause): Hinweis „Gerade sind keine Spiele angesetzt“.
- Tabelle: Ist sie älter als 8 Tage oder fehlt sie, erscheint das alte fussball.de-Tabellen-Widget (Nummern in `widgets.json`),
  notfalls ein Knopf zu fussball.de. Auch die Tabellen-Widgets deshalb vorerst **nicht löschen**.
- Störungen meldet GitHub per Mail an das Sammelpostfach der Abteilungsleitung (Flows „Fußballseite: Störungen melden“ und „Abruf-Wächter“).

## 7. Prüfen nach dem Übernehmen
1. Generator/Vorlage anpassen, Seiten neu bauen.
2. Die neu gebauten Seiten in `04_Code/Vorschau/` (SharePoint) mit der vorigen Fassung vergleichen – die Blöcke „Spiele und Tabelle“/„Spiele“, das Skript und das CSS dürfen sich gegenüber diesem Stand
   nicht ändern.
3. Eine Seite mit Tabelle und eine ohne (z. B. F-Jugend mit Filter) am PC und in `04_Code/Vorschau/handy.html` ansehen.

Ausführlich: `WIDGETS.md`, Abschnitte „Eigene Tabellen“ und „Nächste Spiele“.
