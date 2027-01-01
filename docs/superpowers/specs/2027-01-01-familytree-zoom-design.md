# Stamboom: in- en uitzoomen (design)

## Waarom
De stamboompagina van een vogel (`bird_familytree.html`) tekent de boom op ware
grootte midden in de adminpagina. Er is geen limiet op het aantal generaties,
dus bij een lange lijn wordt de pagina heel breed/hoog en is browser-scrollen
de enige manier om rond te kijken. Dat werkt, maar voelt apart. Doel: de boom
prettig kunnen bekijken, zowel als geheel als in detail.

## Doelen
- De stamboom staat in een vast kader (ongeveer schermhoogte) onder de knoppen
  en de inteelt-uitslag; de rest van de pagina blijft staan.
- Zoomen met scrollwiel / trackpad / pinch, naar het punt onder de cursor.
- Rondkijken door te slepen (muis en touch).
- Knoppen rechtsboven in het kader: **+**, **−**, **Passend** (hele boom in
  beeld), **100%**.
- Bij openen: boom past in het kader (maar nooit groter dan 100%).
- PNG-download blijft de hele boom op ware grootte exporteren, ongeacht zoom.

## Niet-doelen
- Geen wijziging aan de boom zelf (kaartjes, data, aantal generaties, PDF).
- Geen wijziging aan de inteeltberekening.

## Anti-doelen
- De PNG-export mag niet ingezoomd/afgesneden worden.
- Normaal door de pagina scrollen mag niet onmogelijk worden: scrollen boven
  het kader zoomt, buiten het kader scrollt de pagina gewoon.

## Aanpakken
1. **Eigen klein script (gekozen).** Een eigen `static/js/familytree_zoom.js`
   (~100-150 regels) dat een CSS `transform: translate() scale()` op de
   Treant-container zet binnen een viewport met `overflow: hidden`. Pointer
   events voor slepen en pinch, `wheel` voor zoomen. Geen nieuwe dependency,
   past bij hoe de pagina nu al losse scripts laadt.
2. **Panzoom-library via CDN** (bijv. `@panzoom/panzoom`). Minder eigen code,
   maar weer een externe CDN-afhankelijkheid erbij op een pagina die er al vijf
   heeft, en we hebben maar een klein deel van de features nodig.
3. **Browser-scroll houden + alleen zoomknoppen (CSS `zoom`).** Simpelst, maar
   lost het "apart" gevoel niet op: de pagina blijft enorm en slepen ontbreekt.

Keuze: 1 (Claude's keuze; de gebruiker liet het "hoe" over).

## Hoe (in grote lijnen)
- Treant krijgt `scrollbar: "resize"` zodat `#family_tree` de volle
  afmetingen van de boom krijgt in plaats van eigen scrollbalken.
- `#family_tree` komt in een nieuwe wrapper `#family_tree_viewport`
  (vaste hoogte, bv. `calc(100vh - 200px)`, min. ~400px, `overflow: hidden`,
  `cursor: grab`, `touch-action: none`) met de knoppenbalk erin.
- Zoomgrenzen: ongeveer 10% tot 200%.
- Rekenlogica (zoom rond een punt, passend maken, grenzen) als pure functies,
  zodat ze los te testen zijn.
- `downloadFamilyTreeAsImage()` zet de transform tijdelijk uit tijdens de
  html2canvas-capture en herstelt hem daarna.
- Knoplabels via `{% trans %}`, met Nederlandse vertaling in de `.po`.

## Aan de bouwer
- Exacte kaderhoogte, zoomstappen en stijl van de knoppen (in lijn met de
  admin-interface).
- Hoe de JS-rekenlogica getest wordt (er is nu geen JS-testopzet; minimaal een
  Django-test dat de pagina het kader en script laadt).
