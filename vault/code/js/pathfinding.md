# pathfinding.js

Код — `js/pathfinding.js` · загрузка через `index.html`
Раздел — [[physics]]

## Точки входа
- `findPathResult(startX, startY, targetX, targetY, options = {})` — строит маршрут между клетками и возвращает объект с path, totalCost, reachedTarget и stoppedReason. options задаёт режим preview/exact и ограничения по шагам и стоимости.
- `canTraverseWorldStep(fromX, fromY, toX, toY)` — возвращает boolean для одного соседнего шага. Исполнение использует эту проверку в [[code/js/movement|movement.js]].

`pathfinding.invalidateCaches`, `pathfinding.findPathResult`, `pathfinding.canMoveTo`, `pathfinding.calculatePathCost`, `pathfinding.canTraverseWorldStep`, `pathfinding.getTileType`, `pathfinding.findPath`, `isTraversableTile`, `canTraverse`, `canMoveTo` и ещё 40

## Читает
- [[code/js/content-registry|content-registry.js]] · `content.isPassableTile`, `content.tileRegistry`, `content.travelZoneRegistry`
- [[code/js/expedition/boat-runtime|expedition/boat-runtime.js]] · `boatRuntime.canTraverseTileInfo`
- [[code/js/expedition/progression|expedition/progression.js]] · `expedition.getTraversalWeight`
- [[code/js/houses/house-runtime|houses/house-runtime.js]] · `houses.canTraverseBetweenTiles`
- [[code/js/inventory/item-effects|inventory/item-effects.js]] · `itemEffects.getModifierSnapshot`
- [[code/js/inventory/item-registry|inventory/item-registry.js]] · `itemRegistry.itemDefinitions`
- [[code/js/perf/runtime-profiler|perf/runtime-profiler.js]] · `perf.measure`

## Где используется
- [[code/js/input|input.js]] · `pathfinding.findPathResult`, `pathfinding.calculatePathCost`
- [[code/js/perf/runtime-profiler|perf/runtime-profiler.js]] · `pathfinding.canMoveTo`, `pathfinding.findPathResult`
- [[code/js/expedition/boat-runtime|expedition/boat-runtime.js]] · `pathfinding.invalidateCaches`
- [[code/js/expedition/bridge-runtime|expedition/bridge-runtime.js]] · `pathfinding.invalidateCaches`
- [[code/js/interactions/interaction-router|interactions/interaction-router.js]] · `pathfinding.findPathResult`
- [[code/js/map/chunk-generator|map/chunk-generator.js]] · `pathfinding.invalidateCaches`
- [[code/js/movement|movement.js]] · `pathfinding.canTraverseWorldStep`
- [[code/js/world/chunk-store|world/chunk-store.js]] · `pathfinding.invalidateCaches`
