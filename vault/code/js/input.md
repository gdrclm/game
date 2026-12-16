# input.js

Код — `js/input.js` · загрузка через `index.html`
Раздел — [[ui_controls]]

## Точки входа
`input.planRouteToSelectedTile`, `input.handleClick`, `input.handleKeyDown`, `input.planRouteToTarget`, `input.ensureExactRouteToSelectedTile`, `input.clearPlannedRoute`, `input.preloadChunkAndNeighbors`, `input.preloadChunksAlongRoute`, `handleClick`, `preloadChunkAndNeighbors` и ещё 13

## Читает
- [[code/js/ui/ui-system|ui/ui-system.js]] · `ui.renderAfterStateChange`, `ui.getRouteLengthLimit`, `ui.setActionMessage` и ещё 1
- [[code/js/movement|movement.js]] · `movement.endMovement`, `movement.startMovement`
- [[code/js/pathfinding|pathfinding.js]] · `pathfinding.findPathResult`, `pathfinding.calculatePathCost`
- [[code/js/ui/action-ui|ui/action-ui.js]] · `actionUi.tryCollectClickedRock`, `actionUi.describeSelectedWorldTarget`
- [[code/js/map/chunk-generator|map/chunk-generator.js]] · `chunkGenerator.prewarmChunks`
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `render.render`
- [[code/js/ui/map-ui|ui/map-ui.js]] · `mapUi.toggleMapPanel`
- [[code/js/utils|utils.js]] · `utils.screenToIso`

## Где используется
- [[code/js/init|init.js]] · `input.handleClick`, `input.handleKeyDown`
- [[code/js/perf/runtime-profiler|perf/runtime-profiler.js]] · `input.planRouteToTarget`, `input.planRouteToSelectedTile`
- [[code/js/movement|movement.js]] · `input.planRouteToSelectedTile`

Неоднозначные имена — `interactions.getInteractionAtWorld`, `interactions.resolveClickTarget`.
