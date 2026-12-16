# ui controls

Ввод игрока и обновление панелей. Для изменения действия проверь обработчик ввода и соответствующее представление.

[[00_INDEX]] · [[physics]] · [[interactions]]

## Код и ориентиры

- `js/input.js` · handleKeyDown / preloadChunksAlongRoute
- `js/ui/action-ui.js` · updateActionButtonsSafe / handleInspectActionSafe
- `js/ui/dialogue-ui.js` · syncDialogueState
- `js/ui/inventory-ui.js` · selectInventorySlot / handleInventoryClick
- `js/ui/map-ui.js` · handleMapPointerLeave / syncMapState
- `js/ui/merchant-ui.js` · hireCourierForQuest / handleMerchantPanelClick
- `js/ui/mobile-ui.js` · bindEvents / initialize
- `js/ui/quest-ui.js` · renderQuestTracker / syncQuestState
- `js/ui/station-ui.js` · closeStationPanel / handleStationPanelClick
- `js/ui/status-ui.js` · applyMovementStepCosts / applyPathCompletionCosts
- `js/ui/ui-system.js` · applyMovementStepCosts / applyPathCompletionCosts
