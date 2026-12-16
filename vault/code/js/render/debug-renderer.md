# debug-renderer.js

Код — `js/render/debug-renderer.js` · загрузка через `index.html`
Раздел — [[render]]

## Точки входа
`debugRenderer.updateDebugPanel`, `debugRenderer.drawDebugOverlay`, `buildResourceNodeSummary`, `buildCraftAvailabilitySummary`, `updateDebugPanel`, `drawResourceNodeOverlays`, `drawCraftAvailabilityChip`, `drawDebugOverlay`

## Читает
- [[code/js/crafting/station-runtime|crafting/station-runtime.js]] · `stationRuntime.resolveAvailableStations`, `stationRuntime.getStationLabel`
- [[code/js/crafting/crafting-runtime|crafting/crafting-runtime.js]] · `craftingRuntime.evaluateRecipeAgainstInventory`
- [[code/js/crafting/recipe-registry|crafting/recipe-registry.js]] · `recipeRegistry.getActiveRecipeDefinitions`
- [[code/js/economy/reward-scaling|economy/reward-scaling.js]] · `rewardScaling.getIslandPressureSummary`
- [[code/js/expedition/weather-runtime|expedition/weather-runtime.js]] · `weatherRuntime.getWeatherLabel`
- [[code/js/interactions/world-spawn-runtime|interactions/world-spawn-runtime.js]] · `interactions.syncResourceNodeInteractionState`
- [[code/js/render/camera-system|render/camera-system.js]] · `camera.isoToScreenTo`
- [[code/js/render/interaction-renderer|render/interaction-renderer.js]] · `interactionRenderer.collectVisibleInteractions`
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `render.getTimeOfDayDefinition`

## Где используется
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `debugRenderer.drawDebugOverlay`, `debugRenderer.updateDebugPanel`

Неоднозначные имена — `expedition.finalIslandIndex`.
