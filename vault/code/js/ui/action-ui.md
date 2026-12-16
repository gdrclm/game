# action-ui.js

Код — `js/ui/action-ui.js` · загрузка через `index.html`
Раздел — [[ui_controls]]

## Точки входа
`actionUi.handleActionClick`, `actionUi.describeSelectedWorldTarget`, `actionUi.getActionAvailability`, `actionUi.handleWalkAction`, `actionUi.tryCollectClickedRock`, `actionUi.getDefaultActionHint`, `actionUi.getGatherableTerrainTarget`, `actionUi.collectTerrainResource`, `actionUi.setActionButtonState`, `actionUi.updateActionButtons` и ещё 3

## Читает · показано 10 из 11
- [[code/js/ui/ui-system|ui/ui-system.js]] · `uiBridge.formatRouteCost`, `uiBridge.getFocusMultiplier`, `uiBridge.getCriticalDepletionMultiplier` и ещё 18
- [[code/js/economy/reward-scaling|economy/reward-scaling.js]] · `rewardScaling.getIslandPressureTier`, `rewardScaling.getWeather`, `rewardScaling.addIslandPressureSteps` и ещё 1
- [[code/js/expedition/bridge-runtime|expedition/bridge-runtime.js]] · `expedition.getBridgeDurability`, `expedition.getBridgeMaxDurability`, `expedition.getPlacedBridgeRecord`
- [[code/js/interactions/world-spawn-runtime|interactions/world-spawn-runtime.js]] · `interactions.syncResourceNodeInteractionState`, `interactions.isResourceNodeInteraction`, `interactions.consumeResourceNodeInteraction`
- [[code/js/movement|movement.js]] · `movement.consumeActionTempo`, `movement.startMovement`
- [[code/js/effects-system|effects-system.js]] · `effects.spawnInventoryUse`
- [[code/js/expedition/progression|expedition/progression.js]] · `expedition.scaleTraversalDrain`
- [[code/js/inventory/item-registry|inventory/item-registry.js]] · `itemRegistry.createInventoryItem`
- [[code/js/render/chunk-renderer|render/chunk-renderer.js]] · `chunkRenderer.invalidateChunkRenderCache`
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `render.markSceneLayersDirty`

## Где используется
- [[code/js/ui/mobile-ui|ui/mobile-ui.js]] · `actionUi.handleWalkAction`, `actionUi.getActionAvailability`, `actionUi.handleActionClick`
- [[code/js/input|input.js]] · `actionUi.tryCollectClickedRock`, `actionUi.describeSelectedWorldTarget`
- [[code/js/ui/inventory-ui|ui/inventory-ui.js]] · `actionUi.handleActionClick`

Неоднозначные имена — `interactions.getInteractionAtWorld`.
