# reward-scaling.js

Код — `js/economy/reward-scaling.js` · загрузка через `index.html`
Раздел — [[economy]]

## Точки входа
`rewardScaling.getIslandPressureSummary`, `rewardScaling.getOutsidePreviewDrainMultiplier`, `rewardScaling.getDrainMultiplier`, `rewardScaling.getRecoveryMultiplier`, `rewardScaling.getOutsidePreviewRecoveryMultiplier`, `rewardScaling.scaleDrain`, `rewardScaling.scaleRecovery`, `rewardScaling.getIslandPressureTier`, `rewardScaling.addIslandPressureSteps`, `rewardScaling.recordIslandTraversalStep` и ещё 12

## Читает
- [[code/js/inventory/item-effects|inventory/item-effects.js]] · `itemEffects.getModifierSnapshot`

## Где используется
- [[code/js/expedition/progression|expedition/progression.js]] · `rewardScaling.getDrainMultiplier`, `rewardScaling.getRecoveryMultiplier`, `rewardScaling.scaleDrain` и ещё 1
- [[code/js/ui/action-ui|ui/action-ui.js]] · `rewardScaling.getIslandPressureTier`, `rewardScaling.getWeather`, `rewardScaling.addIslandPressureSteps` и ещё 1
- [[code/js/ui/status-ui|ui/status-ui.js]] · `rewardScaling.getIslandPressureSummary`, `rewardScaling.getOutsidePreviewDrainMultiplier`, `rewardScaling.getOutsidePreviewRecoveryMultiplier` и ещё 1
- [[code/js/movement|movement.js]] · `rewardScaling.getOutsidePreviewDrainMultiplier`, `rewardScaling.getIslandPressureSummary`
- [[code/js/render/debug-renderer|render/debug-renderer.js]] · `rewardScaling.getIslandPressureSummary`
