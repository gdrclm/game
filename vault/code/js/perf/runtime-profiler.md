# runtime-profiler.js

Код — `js/perf/runtime-profiler.js` · загрузка через `index.html`
Раздел — [[perf]]

## Точки входа
`perf.measure`, `perf.incrementFrameStat`, `perf.recordFrame`, `perf.finishFrame`, `perf.setFrameStat`, `perf.updatePanel`, `perf.METRIC_NAMES`, `perf.FRAME_STAT_NAMES`, `perf.start`, `perf.end` и ещё 14

## Читает
- [[code/js/input|input.js]] · `input.planRouteToTarget`, `input.planRouteToSelectedTile`
- [[code/js/pathfinding|pathfinding.js]] · `pathfinding.canMoveTo`, `pathfinding.findPathResult`
- [[code/js/expedition/progression|expedition/progression.js]] · `expedition.getIslandChunkRecord`
- [[code/js/init|init.js]] · `gameLifecycle.initGame`
- [[code/js/movement|movement.js]] · `movement.startMovement`
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `render.render`
- [[code/js/state/save-load|state/save-load.js]] · `saveLoad.buildSaveSnapshot`

## Где используется
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `perf.measure`, `perf.setFrameStat`, `perf.recordFrame` и ещё 2
- [[code/js/render/entity-renderer|render/entity-renderer.js]] · `perf.incrementFrameStat`, `perf.measure`
- [[code/js/houses/render/house-drawer|houses/render/house-drawer.js]] · `perf.incrementFrameStat`
- [[code/js/map/chunk-generator|map/chunk-generator.js]] · `perf.measure`
- [[code/js/map/map-runtime|map/map-runtime.js]] · `perf.measure`
- [[code/js/pathfinding|pathfinding.js]] · `perf.measure`
- [[code/js/render/chunk-renderer|render/chunk-renderer.js]] · `perf.incrementFrameStat`
- [[code/js/render/interaction-renderer|render/interaction-renderer.js]] · `perf.incrementFrameStat`
- [[code/js/ui/ui-system|ui/ui-system.js]] · `perf.measure`

Неоднозначные имена — `interactions.getInteractionAtWorld`.
