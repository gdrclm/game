# ui-system.js

Код — `js/ui/ui-system.js` · загрузка через `index.html`
Раздел — [[ui_controls]]

## Точки входа
`uiBridge.renderAfterStateChange`, `uiBridge.setActionMessage`, `uiBridge.getElements`, `uiBridge.getHouseEncounter`, `uiBridge.getStatValue`, `uiBridge.getGame`, `uiBridge.getUi`, `uiBridge.formatRouteCost`, `uiBridge.getItemDefinition`, `uiBridge.getItemDescription` и ещё 78

## Читает · показано 10 из 13
- [[code/js/inventory/item-effects|inventory/item-effects.js]] · `itemEffects.getConsumableEffectForUse`, `itemEffects.applyChestBuffsToLootPlan`, `itemEffects.getTrapWardCharges` и ещё 8
- [[code/js/expedition/bridge-runtime|expedition/bridge-runtime.js]] · `expedition.getBridgeDurability`, `expedition.getBridgeMaxDurability`, `expedition.getPlacedBridgeRecord` и ещё 1
- [[code/js/content-registry|content-registry.js]] · `content.getTileLabel`, `content.getRouteBandLabel`, `content.isPassableTile`
- [[code/js/expedition/progression|expedition/progression.js]] · `expeditionProgression.decorateProgressionWithCraftRequirements`, `expedition.scaleDrain`, `expedition.scaleRecovery`
- [[code/js/render/camera-system|render/camera-system.js]] · `camera.centerCameraOn`, `camera.getZoom`, `camera.setZoom`
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `render.getTimeOfDayDefinition`, `render.render`, `render.hasPendingRender`
- [[code/js/dialogue/dialogue-runtime|dialogue/dialogue-runtime.js]] · `dialogueRuntime.canStartDialogue`, `dialogueRuntime.startDialogue`
- [[code/js/effects-system|effects-system.js]] · `effects.spawnInventoryUse`, `effects.spawnChestResolution`
- [[code/js/loot-system|loot-system.js]] · `loot.isItemStackable`, `loot.createInventoryItem`
- [[code/js/economy/shop-runtime|economy/shop-runtime.js]] · `shopRuntime.persistMerchantState`

## Где используется · показано 10 из 16
- [[code/js/ui/status-ui|ui/status-ui.js]] · `uiBridge.getGame`, `uiBridge.getCurrentProgression`, `uiBridge.getElements` и ещё 25
- [[code/js/ui/action-ui|ui/action-ui.js]] · `uiBridge.formatRouteCost`, `uiBridge.getFocusMultiplier`, `uiBridge.getCriticalDepletionMultiplier` и ещё 18
- [[code/js/ui/inventory-ui|ui/inventory-ui.js]] · `uiBridge.getGame`, `uiBridge.setActionMessage`, `uiBridge.getDefaultActionHint` и ещё 12
- [[code/js/inventory/item-effects|inventory/item-effects.js]] · `uiBridge.getStatValue`, `uiBridge.setStatValue`, `uiBridge.getAdjustedRecoveryAmount` и ещё 6
- [[code/js/movement|movement.js]] · `ui.markDirty`, `uiBridge.getStatValue`, `uiBridge.setStatValue` и ещё 5
- [[code/js/ui/merchant-ui|ui/merchant-ui.js]] · `uiBridge.getUi`, `uiBridge.getHouseEncounter`, `uiBridge.getElements` и ещё 5
- [[code/js/ui/mobile-ui|ui/mobile-ui.js]] · `uiBridge.getUi`, `uiBridge.getElements`, `uiBridge.getUnlockedInventorySlots` и ещё 2
- [[code/js/input|input.js]] · `ui.renderAfterStateChange`, `ui.getRouteLengthLimit`, `ui.setActionMessage` и ещё 1
- [[code/js/ui/map-ui|ui/map-ui.js]] · `uiBridge.setActionMessage`, `uiBridge.renderAfterStateChange`, `uiBridge.getTileLabel` и ещё 1
- [[code/js/ui/station-ui|ui/station-ui.js]] · `uiBridge.getUi`, `uiBridge.getHouseEncounter`, `uiBridge.setActionMessage` и ещё 1

Неоднозначные имена — `ui.lastActionMessage`, `interactions.removeInteraction`, `ui.lastActionContextKey`.
