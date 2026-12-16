# movement.js

Код — `js/movement.js` · загрузка через `index.html`
Раздел — [[physics]]

## Точки входа
`movement.startMovement`, `movement.endMovement`, `movement.consumeActionTempo`, `movement.advanceTimeOfDay`, `ui.lastActionContextKey`, `getMovementNow`, `getChunkKey`, `getPlayerChunkState`, `getChunkLoadingMarginKey`, `isInsideChunkLoadingMargin` и ещё 60

## Читает · показано 10 из 14
- [[code/js/ui/ui-system|ui/ui-system.js]] · `ui.markDirty`, `uiBridge.getStatValue`, `uiBridge.setStatValue` и ещё 5
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `render.advanceTimeOfDay`, `render.stopCameraAnimation`, `render.settleCameraOnPlayer` и ещё 2
- [[code/js/economy/reward-scaling|economy/reward-scaling.js]] · `rewardScaling.getOutsidePreviewDrainMultiplier`, `rewardScaling.getIslandPressureSummary`
- [[code/js/economy/courier-runtime|economy/courier-runtime.js]] · `courierRuntime.processDueCourierJobs`
- [[code/js/expedition/boat-runtime|expedition/boat-runtime.js]] · `expedition.handleBoatTransition`
- [[code/js/expedition/bridge-runtime|expedition/bridge-runtime.js]] · `expedition.handleTileTransition`
- [[code/js/expedition/progression|expedition/progression.js]] · `expeditionProgression.getIslandCraftRequirementSummary`
- [[code/js/expedition/weather-runtime|expedition/weather-runtime.js]] · `weatherRuntime.getWeatherLabel`
- [[code/js/input|input.js]] · `input.planRouteToSelectedTile`
- [[code/js/inventory/inventory-runtime|inventory/inventory-runtime.js]] · `inventoryRuntime.processPerishableItems`

## Где используется
- [[code/js/input|input.js]] · `movement.endMovement`, `movement.startMovement`
- [[code/js/ui/action-ui|ui/action-ui.js]] · `movement.consumeActionTempo`, `movement.startMovement`
- [[code/js/init|init.js]] · `movement.endMovement`
- [[code/js/perf/runtime-profiler|perf/runtime-profiler.js]] · `movement.startMovement`
- [[code/js/ui/mobile-ui|ui/mobile-ui.js]] · `movement.startMovement`
- [[code/js/ui/ui-system|ui/ui-system.js]] · `movement.advanceTimeOfDay`

Неоднозначные имена — `interactions.isAdjacentToInteraction`, `ui.lastActionContextKey`, `ui.lastActionMessage`.
