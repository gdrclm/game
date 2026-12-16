# map-runtime.js

Код — `js/map/map-runtime.js` · загрузка через `index.html`
Раздел — [[map]]

## Точки входа
`mapRuntime.captureVisibleWorld`, `mapRuntime.clearPersistedExploration`, `mapRuntime.getPersistedWorldSeed`, `mapRuntime.restorePersistedExploration`, `mapRuntime.MAP_STORAGE_KEY`, `mapRuntime.getExploredTilesState`, `mapRuntime.captureChunk`, `mapRuntime.getExploredTiles`, `mapRuntime.buildExplorationHighlights`, `mapRuntime.revealChunkRecord` и ещё 4

## Читает
- [[code/js/crafting/resource-registry|crafting/resource-registry.js]] · `resourceRegistry.getTerrainGatherLegacyItemIds`, `resourceRegistry.getBaseResourceDefinition`
- [[code/js/crafting/station-runtime|crafting/station-runtime.js]] · `stationRuntime.normalizeStationId`, `stationRuntime.getStationLabel`
- [[code/js/render/camera-system|render/camera-system.js]] · `camera.isoToScreenTo`, `camera.isoToScreen`
- [[code/js/expedition/progression|expedition/progression.js]] · `expedition.getIslandRecord`
- [[code/js/perf/runtime-profiler|perf/runtime-profiler.js]] · `perf.measure`

## Где используется
- [[code/js/init|init.js]] · `mapRuntime.captureVisibleWorld`, `mapRuntime.clearPersistedExploration`, `mapRuntime.getPersistedWorldSeed` и ещё 1
- [[code/js/expedition/progression|expedition/progression.js]] · `mapRuntime.captureVisibleWorld`
- [[code/js/movement|movement.js]] · `mapRuntime.captureVisibleWorld`
