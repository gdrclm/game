# content-registry.js

Код — `js/content-registry.js` · загрузка через `index.html`
Раздел — [[01_Architecture]]

## Точки входа
`content.isPassableTile`, `content.getTravelZoneDefinition`, `content.getTileLabel`, `content.getTileRouteBand`, `content.travelZoneRegistry`, `content.getTileMovementFactor`, `content.tileRegistry`, `content.isGroundTile`, `content.getRouteBandDefinition`, `content.getRouteBandLabel` и ещё 62

## Читает
Прямых ссылок на другие файлы в карте нет.

## Где используется
- [[code/js/expedition/progression|expedition/progression.js]] · `content.isPassableTile`, `content.getTileMovementFactor`, `content.getTravelZoneDefinition` и ещё 2
- [[code/js/world/tile-query|world/tile-query.js]] · `content.getTileLabel`, `content.getTileMovementFactor`, `content.getTileRouteBand` и ещё 1
- [[code/js/interactions/world-spawn-runtime|interactions/world-spawn-runtime.js]] · `content.isGroundTile`, `content.getTileRouteBand`, `content.getTravelZoneDefinition`
- [[code/js/pathfinding|pathfinding.js]] · `content.isPassableTile`, `content.tileRegistry`, `content.travelZoneRegistry`
- [[code/js/ui/ui-system|ui/ui-system.js]] · `content.getTileLabel`, `content.getRouteBandLabel`, `content.isPassableTile`
- [[code/js/inventory/item-effects|inventory/item-effects.js]] · `content.travelZoneRegistry`, `content.isPassableTile`
- [[code/js/map/chunk-generator|map/chunk-generator.js]] · `content.isPassableTile`, `content.getTravelZoneDefinition`
- [[code/js/render/chunk-renderer|render/chunk-renderer.js]] · `content.drawTileAtContext`, `content.getTravelZoneDefinition`
- [[code/js/interactions/interaction-router|interactions/interaction-router.js]] · `content.isPassableTile`
- [[code/js/render/entity-renderer|render/entity-renderer.js]] · `content.getRouteBandDefinition`

Неоднозначные имена — `expedition.finalIslandIndex`.
