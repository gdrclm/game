# house-drawer.js

Код — `js/houses/render/house-drawer.js` · загрузка через `index.html`
Раздел — [[houses]]

## Точки входа
`houseRenderer.collectVisibleInteriorHouses`, `houseRenderer.collectVisibleExteriorHouses`, `houseRenderer.drawInteriorHouseList`, `houseRenderer.drawExteriorHouseSouthList`, `houseRenderer.drawExteriorHouseNorthList`, `houseRenderer.drawInteriorHouses`, `houseRenderer.drawExteriorHouseSouthParts`, `houseRenderer.drawExteriorHouseNorthParts`

## Читает
- [[code/js/render/camera-system|render/camera-system.js]] · `camera.isoToScreenTo`, `camera.isoToScreen`
- [[code/js/houses/render/house-variant-cache|houses/render/house-variant-cache.js]] · `houseRenderer.getHouseVariant`
- [[code/js/perf/runtime-profiler|perf/runtime-profiler.js]] · `perf.incrementFrameStat`

## Где используется
- [[code/js/houses/house-runtime|houses/house-runtime.js]] · `houseRenderer.collectVisibleInteriorHouses`, `houseRenderer.collectVisibleExteriorHouses`, `houseRenderer.drawInteriorHouseList` и ещё 5
