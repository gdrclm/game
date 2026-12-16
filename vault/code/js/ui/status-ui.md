# status-ui.js

Код — `js/ui/status-ui.js` · загрузка через `index.html`
Раздел — [[ui_controls]]

## Точки входа
`statusUi.playSleepTransition`, `statusUi.closePauseSlotMenu`, `statusUi.closePauseTravelMenu`, `statusUi.handlePauseSlotListClick`, `statusUi.handlePauseTravelListClick`, `statusUi.openPauseLoadMenu`, `statusUi.openPauseSaveMenu`, `statusUi.openPauseTravelMenu`, `statusUi.updateStats`, `statusUi.updateLocationSummaries` и ещё 10

## Читает
- [[code/js/ui/ui-system|ui/ui-system.js]] · `uiBridge.getGame`, `uiBridge.getCurrentProgression`, `uiBridge.getElements` и ещё 25
- [[code/js/expedition/progression|expedition/progression.js]] · `expeditionProgression.getIslandCraftRequirementSummary`, `expeditionProgression.getArchipelagoMetadata`, `expeditionProgression.fastTravelToIsland` и ещё 2
- [[code/js/economy/reward-scaling|economy/reward-scaling.js]] · `rewardScaling.getIslandPressureSummary`, `rewardScaling.getOutsidePreviewDrainMultiplier`, `rewardScaling.getOutsidePreviewRecoveryMultiplier` и ещё 1
- [[code/js/init|init.js]] · `gameLifecycle.loadGameFromSlot`, `gameLifecycle.startNewGame`
- [[code/js/expedition/weather-runtime|expedition/weather-runtime.js]] · `weatherRuntime.getWeatherLabel`
- [[code/js/inventory/item-effects|inventory/item-effects.js]] · `itemEffects.consumeTravelStep`

## Где используется
- [[code/js/ui/action-ui|ui/action-ui.js]] · `statusUi.playSleepTransition`

Неоднозначные имена — `expedition.finalIslandIndex`.
