# item-effects.js

Код — `js/inventory/item-effects.js` · загрузка через `index.html`
Раздел — [[inventory]]

## Точки входа
`itemEffects.getModifierSnapshot`, `itemEffects.getConsumableEffectForUse`, `itemEffects.applyInventoryConsumableEffect`, `itemEffects.buildRewardEffectDrops`, `itemEffects.buildItemEffectDrop`, `itemEffects.isBridgeBuilderItem`, `itemEffects.getBuildDirectionCandidates`, `itemEffects.getBuildableBridgeTarget`, `itemEffects.consumeTravelStep`, `itemEffects.getTrapWardCharges` и ещё 10

## Читает
- [[code/js/ui/ui-system|ui/ui-system.js]] · `uiBridge.getStatValue`, `uiBridge.setStatValue`, `uiBridge.getAdjustedRecoveryAmount` и ещё 6
- [[code/js/expedition/bridge-runtime|expedition/bridge-runtime.js]] · `bridgeRuntime.getBridgeMaxDurability`, `bridgeRuntime.repairBridgeAt`, `bridgeRuntime.getWeakenedBridgeState` и ещё 2
- [[code/js/content-registry|content-registry.js]] · `content.travelZoneRegistry`, `content.isPassableTile`
- [[code/js/render/chunk-renderer|render/chunk-renderer.js]] · `chunkRenderer.invalidateChunkRenderCache`
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `render.markSceneLayersDirty`
- [[code/js/ui/station-ui|ui/station-ui.js]] · `stationUi.openCraftPanel`

## Где используется
- [[code/js/ui/ui-system|ui/ui-system.js]] · `itemEffects.getConsumableEffectForUse`, `itemEffects.applyChestBuffsToLootPlan`, `itemEffects.getTrapWardCharges` и ещё 8
- [[code/js/economy/pricing|economy/pricing.js]] · `itemEffects.getModifierSnapshot`
- [[code/js/economy/reward-scaling|economy/reward-scaling.js]] · `itemEffects.getModifierSnapshot`
- [[code/js/expedition/progression|expedition/progression.js]] · `itemEffects.getModifierSnapshot`
- [[code/js/pathfinding|pathfinding.js]] · `itemEffects.getModifierSnapshot`
- [[code/js/ui/status-ui|ui/status-ui.js]] · `itemEffects.consumeTravelStep`
