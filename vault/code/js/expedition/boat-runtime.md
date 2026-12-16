# boat-runtime.js

Код — `js/expedition/boat-runtime.js` · загрузка через `index.html`
Раздел — [[expedition]]

## Точки входа
`boatRuntime.canTraverseTileInfo`, `boatRuntime.getWaterTraversalMultiplier`, `boatRuntime.getWaterTraversalBand`, `boatRuntime.getWaterTraversalLabel`, `expedition.handleBoatTransition`, `boatRuntime.getBoatTraversalState`, `boatRuntime.buildBoatTraversalProfile`, `boatRuntime.getActiveBoatRecord`, `boatRuntime.hasActiveBoatTraversal`, `boatRuntime.hasRepairableBoatTraversal` и ещё 20

## Читает
- [[code/js/inventory/item-registry|inventory/item-registry.js]] · `itemRegistry.getItemDefinition`
- [[code/js/pathfinding|pathfinding.js]] · `pathfinding.invalidateCaches`

## Где используется
- [[code/js/expedition/progression|expedition/progression.js]] · `boatRuntime.canTraverseTileInfo`, `boatRuntime.getWaterTraversalMultiplier`, `boatRuntime.getWaterTraversalBand` и ещё 1
- [[code/js/movement|movement.js]] · `expedition.handleBoatTransition`
- [[code/js/pathfinding|pathfinding.js]] · `boatRuntime.canTraverseTileInfo`
