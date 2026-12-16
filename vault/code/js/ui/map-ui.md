# map-ui.js

Код — `js/ui/map-ui.js` · загрузка через `index.html`
Раздел — [[ui_controls]]

## Точки входа
`mapUi.toggleMapPanel`, `mapUi.isMapOpen`, `mapUi.renderMapPanel`, `mapUi.setMapZoom`, `mapUi.changeMapZoom`, `mapUi.syncMapState`, `mapUi.setMapInteractionMode`

## Читает
- [[code/js/ui/ui-system|ui/ui-system.js]] · `uiBridge.setActionMessage`, `uiBridge.renderAfterStateChange`, `uiBridge.getTileLabel` и ещё 1
- [[code/js/ui/mobile-ui|ui/mobile-ui.js]] · `mobileUi.openPanel`

## Где используется
- [[code/js/input|input.js]] · `mapUi.toggleMapPanel`
