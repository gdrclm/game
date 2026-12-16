# world-spawn-runtime.js

Код — `js/interactions/world-spawn-runtime.js` · загрузка через `index.html`
Раздел — [[interactions]]

## Точки входа
`interactions.syncResourceNodeInteractionState`, `worldSpawnRuntime.createChunkInteractions`, `worldSpawnRuntime.buildInteractionTileMap`, `worldSpawnRuntime.addGroundItemDrop`, `worldSpawnRuntime.replaceGroundItemAtWorld`, `worldSpawnRuntime.removeInteraction`, `interactions.isResourceNodeInteraction`, `interactions.consumeResourceNodeInteraction`, `interactionShared.tileKey`, `interactionShared.isGroundItemInteraction` и ещё 14

## Читает
- [[code/js/content-registry|content-registry.js]] · `content.isGroundTile`, `content.getTileRouteBand`, `content.getTravelZoneDefinition`
- [[code/js/loot-system|loot-system.js]] · `loot.isItemStackable`, `loot.createChestLootPlan`
- [[code/js/crafting/station-runtime|crafting/station-runtime.js]] · `stationRuntime.isStationAvailableByProgression`
- [[code/js/houses/house-runtime|houses/house-runtime.js]] · `houses.getHouseAtChunkTile`
- [[code/js/houses/layout/house-layout-core|houses/layout/house-layout-core.js]] · `houseLayout.tileKey`
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `render.markSceneLayersDirty`

## Где используется
- [[code/js/interaction-system|interaction-system.js]] · `worldSpawnRuntime.createChunkInteractions`, `worldSpawnRuntime.buildInteractionTileMap`, `worldSpawnRuntime.addGroundItemDrop` и ещё 2
- [[code/js/ui/action-ui|ui/action-ui.js]] · `interactions.syncResourceNodeInteractionState`, `interactions.isResourceNodeInteraction`, `interactions.consumeResourceNodeInteraction`
- [[code/js/render/debug-renderer|render/debug-renderer.js]] · `interactions.syncResourceNodeInteractionState`
- [[code/js/render/interaction-renderer|render/interaction-renderer.js]] · `interactions.syncResourceNodeInteractionState`
