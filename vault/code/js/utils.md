# utils.js

Код — `js/utils.js` · загрузка через `index.html`
Раздел — [[01_Architecture]]

## Точки входа
`utils.createSeededRandom`, `utils.normalizeModulo`, `utils.screenToIso`, `utils.generateWorldSeed`, `normalizeModulo`, `screenToIso`, `hashCoordinates`, `createSeededRandom`, `generateWorldSeed`

## Читает
- [[code/js/render/camera-system|render/camera-system.js]] · `camera.getZoom`

## Где используется
- [[code/js/expedition/expedition-shared|expedition/expedition-shared.js]] · `utils.createSeededRandom`
- [[code/js/expedition/island-layout|expedition/island-layout.js]] · `utils.createSeededRandom`
- [[code/js/expedition/weather-runtime|expedition/weather-runtime.js]] · `utils.createSeededRandom`
- [[code/js/houses/house-runtime|houses/house-runtime.js]] · `utils.normalizeModulo`
- [[code/js/init|init.js]] · `utils.generateWorldSeed`
- [[code/js/input|input.js]] · `utils.screenToIso`
- [[code/js/map/chunk-generator|map/chunk-generator.js]] · `utils.createSeededRandom`
- [[code/js/ui/ui-system|ui/ui-system.js]] · `utils.createSeededRandom`
