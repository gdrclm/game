# station-runtime.js

Код — `js/crafting/station-runtime.js` · загрузка через `index.html`
Раздел — [[crafting]]

## Точки входа
`stationRuntime.getStationLabel`, `stationRuntime.normalizeStationId`, `stationRuntime.isStationAvailableByProgression`, `stationRuntime.resolveAvailableStations`, `stationRuntime.stationDefinitions`, `stationRuntime.normalizeStationList`, `stationRuntime.stationMatches`, `stationRuntime.getStationDefinition`, `stationRuntime.getStationDefinitions`, `stationRuntime.buildStationSourceContext` и ещё 10

## Читает
Прямых ссылок на другие файлы в карте нет.

## Где используется
- [[code/js/map/map-runtime|map/map-runtime.js]] · `stationRuntime.normalizeStationId`, `stationRuntime.getStationLabel`
- [[code/js/render/debug-renderer|render/debug-renderer.js]] · `stationRuntime.resolveAvailableStations`, `stationRuntime.getStationLabel`
- [[code/js/interactions/world-spawn-runtime|interactions/world-spawn-runtime.js]] · `stationRuntime.isStationAvailableByProgression`
