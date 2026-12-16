# mobile-ui.js

Код — `js/ui/mobile-ui.js` · загрузка через `index.html`
Раздел — [[ui_controls]]

## Точки входа
`mobileUi.openPanel`, `mobileUi.initialize`, `mobileUi.closePanel`, `mobileUi.sync`

## Читает
- [[code/js/ui/ui-system|ui/ui-system.js]] · `uiBridge.getUi`, `uiBridge.getElements`, `uiBridge.getUnlockedInventorySlots` и ещё 2
- [[code/js/ui/action-ui|ui/action-ui.js]] · `actionUi.handleWalkAction`, `actionUi.getActionAvailability`, `actionUi.handleActionClick`
- [[code/js/ui/inventory-ui|ui/inventory-ui.js]] · `inventoryUi.renderInventory`, `inventoryUi.syncSelectionPanel`
- [[code/js/inventory/inventory-runtime|inventory/inventory-runtime.js]] · `inventoryRuntime.getInventory`
- [[code/js/movement|movement.js]] · `movement.startMovement`
- [[code/js/quests/quest-runtime|quests/quest-runtime.js]] · `questRuntime.getActiveQuests`
- [[code/js/ui/quest-ui|ui/quest-ui.js]] · `questUi.syncQuestState`

## Где используется
- [[code/js/ui/map-ui|ui/map-ui.js]] · `mobileUi.openPanel`
