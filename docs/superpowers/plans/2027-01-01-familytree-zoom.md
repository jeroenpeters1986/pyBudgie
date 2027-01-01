# Stamboom zoom & pan Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** De stamboompagina toont de boom in een vast kader waarin je kunt zoomen (wiel/pinch/knoppen) en slepen, en die bij openen passend wordt getoond.

**Architecture:** Een eigen script `familytree_zoom.js` zet een CSS `translate() scale()` op `#family_tree` (de Treant-container) binnen een nieuwe viewport-div met `overflow: hidden`. De rekenlogica (zoom rond een punt, passend maken, grenzen) zijn pure functies die los met Node getest worden; de DOM-koppeling wordt met een Django-test en handmatig in de browser gecontroleerd.

**Tech Stack:** Django 6.1 admin-template, Treant.js (lokale kopie `budgie_bird/static/js/treant.js`), vanilla JS (ES5/ES2015 zonder build), html2canvas, Node 14 (alleen lokaal, voor de JS-unit-test).

**Spec:** `docs/superpowers/specs/2027-01-01-familytree-zoom-design.md`

## Global Constraints

- Geen nieuwe externe/CDN-dependency.
- Zoomgrenzen: `MIN_SCALE = 0.1`, `MAX_SCALE = 2`; knopstap `ZOOM_STEP = 1.2`.
- Passend maken vergroot nooit boven 100% (`scale <= 1`).
- PNG-download exporteert altijd de hele boom op ware grootte, ongeacht zoom/pan.
- Scrollwiel boven het kader zoomt; buiten het kader scrollt de pagina normaal.
- Boom, data, PDF-export en inteeltberekening blijven ongewijzigd.
- Knoplabels/tooltips via `{% trans %}` met NL-vertaling in `pybudgie/locale/nl/LC_MESSAGES/django.po`.
- De JS-test draait met Node 14 (geen `node:test`, gebruik `assert`), niet in CI.

## Review Focus

1. Boom kleiner dan het kader (vogel zonder ouders) → "Passend" blaast hem niet op boven 100% en centreert hem. (Task 1: `fitState` caps op 1.)
2. Zeer diepe boom (8+ generaties) → passend maken komt niet onder 10%; zoom stopt bij 10% en 200%. (Task 1: clamp-tests.)
3. PNG downloaden terwijl ingezoomd en verschoven → volledige boom op 100%, daarna staat de zoom weer zoals hij was. (Task 2: handmatige check.)
4. Scrollen met het wiel buiten het kader → pagina scrollt gewoon; binnen het kader springt de pagina niet mee. (Task 2: handmatige check.)
5. Foto's die later laden → passend maken gebeurt pas nadat Treant klaar is (`callback.onTreeLoaded`), zodat de boom niet verkeerd geschaald wordt. (Task 2: handmatige check.)

---

### Task 1: Pure zoomberekeningen + Node-test

**Files:**
- Create: `budgie_bird/static/js/familytree_zoom.js`
- Create: `budgie_bird/tests/js/familytree_zoom_test.js` (buiten `static/`, zodat het niet met collectstatic meegaat)

**Interfaces:**
- Produces (op `window.FamilyTreeZoom` in de browser, via `module.exports` in Node):
  - `MIN_SCALE = 0.1`, `MAX_SCALE = 2`, `ZOOM_STEP = 1.2`, `FIT_PADDING = 20`
  - `clampScale(scale: number) -> number`
  - `zoomAt(state: {scale, x, y}, factor: number, px: number, py: number) -> {scale, x, y}` — nieuwe schaal = `clampScale(state.scale * factor)`; het punt `(px, py)` (in viewport-coördinaten) blijft op dezelfde plek: `x' = px - (px - x) * (newScale / scale)`, idem `y`.
  - `fitState(contentW, contentH, viewW, viewH) -> {scale, x, y}` — `scale = clampScale(min(1, (viewW - 2*FIT_PADDING)/contentW, (viewH - 2*FIT_PADDING)/contentH))`, gecentreerd: `x = (viewW - contentW*scale)/2`, idem `y`.
  - `transformFor(state) -> string` — `"translate(Xpx, Ypx) scale(S)"`.
  - `init(viewport: HTMLElement, content: HTMLElement) -> controller` — alleen de signatuur in deze task (body in Task 2); exporteer hem wel al.
- Wrapper-patroon: IIFE die aan `module.exports` hangt als `typeof module !== "undefined"`, anders aan `window.FamilyTreeZoom`.

- [ ] **Step 1: Schrijf de falende test** `budgie_bird/tests/js/familytree_zoom_test.js` met `require("assert")` en `require("../../static/js/familytree_zoom.js")`:
  - `clampScale(0.01) === 0.1`, `clampScale(5) === 2`, `clampScale(0.5) === 0.5`
  - `zoomAt({scale:1,x:0,y:0}, 2, 100, 50)` → `{scale:2, x:-100, y:-50}`
  - `zoomAt({scale:2,x:0,y:0}, 2, 0, 0).scale === 2` (grens 200%)
  - `zoomAt({scale:0.1,x:10,y:10}, 0.5, 0, 0)` → `{scale:0.1, x:10, y:10}` (grens 10%, niets verschuift)
  - `fitState(200, 100, 1000, 800)` → `{scale:1, x:400, y:350}` (kleine boom: niet groter dan 100%, gecentreerd)
  - `fitState(2000, 1000, 1040, 540)` → `scale === 0.5`, `x === 20`, `y === 20`
  - `fitState(100000, 100, 1000, 800).scale === 0.1`
  - `transformFor({scale:0.5,x:20,y:-3}) === "translate(20px, -3px) scale(0.5)"`
  - eindig met `console.log("familytree_zoom: all tests passed")`

- [ ] **Step 2: Draai de test en zie hem falen**
  Run: `node budgie_bird/tests/js/familytree_zoom_test.js`
  Expected: `Cannot find module` error.

- [ ] **Step 3: Implementeer de pure functies** in `budgie_bird/static/js/familytree_zoom.js` volgens de Interfaces hierboven; `init` is voorlopig een lege functie.

- [ ] **Step 4: Draai de test**
  Run: `node budgie_bird/tests/js/familytree_zoom_test.js`
  Expected: `familytree_zoom: all tests passed`

- [ ] **Step 5: Commit**
  ```bash
  git add budgie_bird/static/js/familytree_zoom.js budgie_bird/tests/js/familytree_zoom_test.js
  git commit -m "feat: zoom math for family tree viewer"
  ```

### Task 2: Kader, interactie en koppeling in de stamboompagina

**Files:**
- Modify: `budgie_bird/static/js/familytree_zoom.js` (body van `init`)
- Modify: `budgie_bird/templates/budgie_bird/admin/bird_familytree.html`
- Modify: `pybudgie/locale/nl/LC_MESSAGES/django.po`
- Test: `budgie_bird/tests/test_admin.py`

**Interfaces:**
- Consumes: alles uit Task 1.
- Produces: `FamilyTreeZoom.init(viewport, content)` geeft een controller terug met:
  - `zoomIn()`, `zoomOut()` — `zoomAt` met `ZOOM_STEP` resp. `1/ZOOM_STEP` rond het midden van de viewport
  - `fit()` — `fitState(content.scrollWidth, content.scrollHeight, viewport.clientWidth, viewport.clientHeight)`
  - `reset()` — naar schaal 1 rond het midden van de viewport
  - `withTransformCleared(fn: () => Promise) -> Promise` — zet `content.style.transform = ""`, wacht op `fn()`, herstelt de transform (ook bij een fout).

- [ ] **Step 1: Schrijf de falende Django-test** `test_admin_bird_familytree_has_zoom_viewer` in `BirdAppAdminTest` (zelfde login/bird-opzet als `test_admin_bird_familytree`). Assertions:
  - `assertContains(response, 'id="family_tree_viewport"')`
  - `assertContains(response, "js/familytree_zoom.js")`
  - `assertContains(response, 'scrollbar: "resize"')`
  - `assertContains(response, "onTreeLoaded")`
  - `assertContains(response, 'title="Inzoomen"')`, `'title="Uitzoomen"'`, `">Passend<"` (LANGUAGE_CODE is `nl`)

- [ ] **Step 2: Draai de test en zie hem falen**
  Run: `.venv/bin/python manage.py test budgie_bird.tests.test_admin.BirdAppAdminTest.test_admin_bird_familytree_has_zoom_viewer --settings=pybudgie.config.settings_test`
  Expected: FAIL op `family_tree_viewport`.

- [ ] **Step 3: Implementeer `init`** in `familytree_zoom.js`:
  - State `{scale:1,x:0,y:0}`; elke wijziging → `content.style.transform = transformFor(state)`; `content.style.transformOrigin = "0 0"`.
  - `wheel` op viewport (`{passive:false}`): `preventDefault()`, factor `Math.exp(-event.deltaY * 0.002)`, zoom rond de cursorpositie relatief aan `viewport.getBoundingClientRect()`.
  - Pointer events op viewport: één pointer = slepen (`x/y += delta`), class `is-dragging` op viewport zolang er gesleept wordt; twee pointers = pinch (factor = verhouding afstanden, rond het midden tussen de vingers). `setPointerCapture` bij `pointerdown`.
  - Klikken op knoppen in de toolbar mag geen sleepactie starten (negeer `pointerdown` met `event.target.closest(".family-tree-toolbar")`).

- [ ] **Step 4: Pas de template aan** (`bird_familytree.html`):
  - Laad `{% static 'js/familytree_zoom.js' %}` na `treant.js`.
  - Verpak `<div id="family_tree"></div>` in `<div id="family_tree_viewport">` met daarin een `<div class="family-tree-toolbar">` met vier `<button type="button">`s: `+` (`title="{% trans 'Zoom in' %}"`), `−` (`title="{% trans 'Zoom out' %}"`), `{% trans 'Fit to screen' %}`, `100%`.
  - CSS: viewport `position: relative; height: calc(100vh - 220px); min-height: 400px; overflow: hidden; border: 1px solid #ccc; border-radius: 4px; cursor: grab; touch-action: none; background: #fafafa`; `.is-dragging { cursor: grabbing; user-select: none; }`; toolbar `position: absolute; top: 8px; right: 8px; z-index: 10`, knoppen in admin-stijl.
  - Treant-config: `scrollbar: "resize"` en `callback: { onTreeLoaded: function () { familyTreeZoom.fit(); } }`, met `const familyTreeZoom = FamilyTreeZoom.init(viewportEl, document.getElementById("family_tree"))` vóór `new Treant(...)`. Koppel de vier knoppen aan `zoomIn/zoomOut/fit/reset`.
  - `downloadFamilyTreeAsImage()`: wikkel de html2canvas-aanroep in `familyTreeZoom.withTransformCleared(() => html2canvas(...).then(...))`.

- [ ] **Step 5: Vertalingen** — voeg aan `django.po` toe: `"Zoom in"` → `"Inzoomen"`, `"Zoom out"` → `"Uitzoomen"`, `"Fit to screen"` → `"Passend"`. Run: `.venv/bin/python manage.py compilemessages --settings=pybudgie.config.settings_test`.

- [ ] **Step 6: Draai de tests**
  Run: `.venv/bin/python manage.py test --noinput --settings=pybudgie.config.settings_test && node budgie_bird/tests/js/familytree_zoom_test.js && .venv/bin/pylama`
  Expected: alle tests OK (68), JS-test `all tests passed`, pylama zonder meldingen.

- [ ] **Step 7: Handmatige check in de browser** (runserver op poort 9000, stamboom van een vogel met meerdere generaties en foto's):
  - Bij openen past de boom in het kader; een vogel zonder ouders staat gecentreerd op 100%.
  - Wiel/trackpad zoomt naar de cursor; buiten het kader scrollt de pagina normaal.
  - Slepen verschuift de boom, zonder tekst te selecteren.
  - `+`, `−`, Passend en 100% doen wat ze zeggen; zoom stopt bij 10% en 200%.
  - PNG downloaden terwijl ingezoomd/verschoven geeft de hele boom op ware grootte; daarna staat de zoom weer zoals daarvoor.
  - "Toon notities en kenmerken" werkt nog en de boom wordt weer passend getoond.

- [ ] **Step 8: Commit**
  ```bash
  git add budgie_bird/static/js/familytree_zoom.js budgie_bird/templates/budgie_bird/admin/bird_familytree.html budgie_bird/tests/test_admin.py pybudgie/locale/nl/LC_MESSAGES/django.po
  git commit -m "feat: zoom and pan in family tree view"
  ```
  (Voeg `django.mo` alleen toe als die al in git staat: `git ls-files '*.mo'`.)
