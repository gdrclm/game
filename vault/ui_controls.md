# ui controls

Ввод игрока и обновление панелей. Для изменения действия проверь обработчик ввода и соответствующее представление.

[[00_INDEX]] · [[physics]] · [[interactions]]

## Код и ориентиры

- [[code/js/input|input.js]] · `js/input.js` · handleKeyDown / preloadChunksAlongRoute
- [[code/js/ui/action-ui|ui/action-ui.js]] · `js/ui/action-ui.js` · updateActionButtonsSafe / handleInspectActionSafe
- [[code/js/ui/dialogue-ui|ui/dialogue-ui.js]] · `js/ui/dialogue-ui.js` · syncDialogueState
- [[code/js/ui/inventory-ui|ui/inventory-ui.js]] · `js/ui/inventory-ui.js` · selectInventorySlot / handleInventoryClick
- [[code/js/ui/map-ui|ui/map-ui.js]] · `js/ui/map-ui.js` · handleMapPointerLeave / syncMapState
- [[code/js/ui/merchant-ui|ui/merchant-ui.js]] · `js/ui/merchant-ui.js` · hireCourierForQuest / handleMerchantPanelClick
- [[code/js/ui/mobile-ui|ui/mobile-ui.js]] · `js/ui/mobile-ui.js` · bindEvents / initialize
- [[code/js/ui/quest-ui|ui/quest-ui.js]] · `js/ui/quest-ui.js` · renderQuestTracker / syncQuestState
- [[code/js/ui/station-ui|ui/station-ui.js]] · `js/ui/station-ui.js` · closeStationPanel / handleStationPanelClick
- [[code/js/ui/status-ui|ui/status-ui.js]] · `js/ui/status-ui.js` · applyMovementStepCosts / applyPathCompletionCosts
- [[code/js/ui/ui-system|ui/ui-system.js]] · `js/ui/ui-system.js` · applyMovementStepCosts / applyPathCompletionCosts
