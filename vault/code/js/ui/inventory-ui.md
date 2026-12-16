# inventory-ui.js

Код — `js/ui/inventory-ui.js` · загрузка через `index.html`
Раздел — [[ui_controls]]

## Точки входа
`inventoryUi.renderInventory`, `inventoryUi.syncSelectionPanel`, `inventoryUi.buildInventorySlot`, `inventoryUi.buildOptionStatusFromEvaluation`, `inventoryUi.buildCraftStationGroup`, `inventoryUi.resolveRecipeStationDescriptor`, `inventoryUi.drawPortrait`, `inventoryUi.groupCraftOptionsByStation`, `inventoryUi.selectInventorySlot`, `inventoryUi.handleInventoryClick` и ещё 3

## Читает
- [[code/js/ui/ui-system|ui/ui-system.js]] · `uiBridge.getGame`, `uiBridge.setActionMessage`, `uiBridge.getDefaultActionHint` и ещё 12
- [[code/js/inventory/inventory-runtime|inventory/inventory-runtime.js]] · `inventoryRuntime.getItemSpoilageState`
- [[code/js/render/player-renderer|render/player-renderer.js]] · `playerRenderer.getCurrentFrame`
- [[code/js/ui/action-ui|ui/action-ui.js]] · `actionUi.handleActionClick`

## Где используется
- [[code/js/ui/mobile-ui|ui/mobile-ui.js]] · `inventoryUi.renderInventory`, `inventoryUi.syncSelectionPanel`
