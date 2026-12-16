# progression.js

Код — `js/expedition/progression.js` · загрузка через `index.html`
Раздел — [[expedition]]

## Точки входа
`expedition.getIslandChunkRecord`, `expedition.getTraversalWeight`, `expeditionProgression.getIslandCraftRequirementSummary`, `expedition.getIslandRecord`, `expedition.scaleTraversalDrain`, `expeditionProgression.decorateProgressionWithCraftRequirements`, `expeditionProgression.getArchipelagoMetadata`, `expeditionProgression.getIslandRecord`, `expeditionProgression.fastTravelToIsland`, `expeditionProgression.getTraversalZoneKey` и ещё 39

## Читает
- [[code/js/content-registry|content-registry.js]] · `content.isPassableTile`, `content.getTileMovementFactor`, `content.getTravelZoneDefinition` и ещё 2
- [[code/js/economy/reward-scaling|economy/reward-scaling.js]] · `rewardScaling.getDrainMultiplier`, `rewardScaling.getRecoveryMultiplier`, `rewardScaling.scaleDrain` и ещё 1
- [[code/js/expedition/boat-runtime|expedition/boat-runtime.js]] · `boatRuntime.canTraverseTileInfo`, `boatRuntime.getWaterTraversalMultiplier`, `boatRuntime.getWaterTraversalBand` и ещё 1
- [[code/js/expedition/expedition-shared|expedition/expedition-shared.js]] · `expeditionShared.chunkKey`, `expeditionShared.finalIslandIndex`
- [[code/js/expedition/island-layout|expedition/island-layout.js]] · `islandLayout.buildPlacedIsland`, `islandLayout.resetLayoutState`
- [[code/js/expedition/weather-runtime|expedition/weather-runtime.js]] · `weatherRuntime.getWeather`
- [[code/js/inventory/item-effects|inventory/item-effects.js]] · `itemEffects.getModifierSnapshot`
- [[code/js/map/chunk-generator|map/chunk-generator.js]] · `chunkGenerator.prewarmChunks`
- [[code/js/map/map-runtime|map/map-runtime.js]] · `mapRuntime.captureVisibleWorld`

## Где используется · показано 10 из 12
- [[code/js/ui/status-ui|ui/status-ui.js]] · `expeditionProgression.getIslandCraftRequirementSummary`, `expeditionProgression.getArchipelagoMetadata`, `expeditionProgression.fastTravelToIsland` и ещё 2
- [[code/js/world/tile-query|world/tile-query.js]] · `expedition.getTraversalZoneKey`, `expedition.getTraversalLabel`, `expedition.getTraversalBand` и ещё 2
- [[code/js/ui/ui-system|ui/ui-system.js]] · `expeditionProgression.decorateProgressionWithCraftRequirements`, `expedition.scaleDrain`, `expedition.scaleRecovery`
- [[code/js/expedition/bridge-runtime|expedition/bridge-runtime.js]] · `expeditionProgression.getIslandRecord`, `expeditionProgression.getTraversalZoneKey`
- [[code/js/map/chunk-generator|map/chunk-generator.js]] · `expedition.getIslandRecord`, `expedition.getIslandChunkRecord`
- [[code/js/map/topology-painter|map/topology-painter.js]] · `expedition.peekIslandChunkRecord`, `expedition.getIslandChunkRecord`
- [[code/js/init|init.js]] · `expedition.resetArchipelago`
- [[code/js/map/map-runtime|map/map-runtime.js]] · `expedition.getIslandRecord`
- [[code/js/movement|movement.js]] · `expeditionProgression.getIslandCraftRequirementSummary`
- [[code/js/pathfinding|pathfinding.js]] · `expedition.getTraversalWeight`
