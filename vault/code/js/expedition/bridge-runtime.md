# bridge-runtime.js

Код — `js/expedition/bridge-runtime.js` · загрузка через `index.html`
Раздел — [[expedition]]

## Точки входа
`expedition.getPlacedBridgeRecord`, `expedition.getBridgeMaxDurability`, `expedition.getBridgeDurability`, `expedition.placeBridgeAt`, `bridgeRuntime.getWeakenedBridgeState`, `bridgeRuntime.buildBridgePlacementProfile`, `bridgeRuntime.getBridgeMaxDurability`, `bridgeRuntime.repairBridgeAt`, `expedition.isFragileBridgeTile`, `expedition.handleTileTransition` и ещё 24

## Читает
- [[code/js/expedition/progression|expedition/progression.js]] · `expeditionProgression.getIslandRecord`, `expeditionProgression.getTraversalZoneKey`
- [[code/js/inventory/item-registry|inventory/item-registry.js]] · `itemRegistry.getItemDefinition`
- [[code/js/pathfinding|pathfinding.js]] · `pathfinding.invalidateCaches`
- [[code/js/render/chunk-renderer|render/chunk-renderer.js]] · `chunkRenderer.invalidateChunkRenderCache`
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `render.markSceneLayersDirty`

## Где используется
- [[code/js/inventory/item-effects|inventory/item-effects.js]] · `bridgeRuntime.getBridgeMaxDurability`, `bridgeRuntime.repairBridgeAt`, `bridgeRuntime.getWeakenedBridgeState` и ещё 2
- [[code/js/ui/ui-system|ui/ui-system.js]] · `expedition.getBridgeDurability`, `expedition.getBridgeMaxDurability`, `expedition.getPlacedBridgeRecord` и ещё 1
- [[code/js/ui/action-ui|ui/action-ui.js]] · `expedition.getBridgeDurability`, `expedition.getBridgeMaxDurability`, `expedition.getPlacedBridgeRecord`
- [[code/js/movement|movement.js]] · `expedition.handleTileTransition`
- [[code/js/render/chunk-renderer|render/chunk-renderer.js]] · `expedition.isFragileBridgeTile`
