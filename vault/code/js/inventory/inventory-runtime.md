# inventory-runtime.js

Код — `js/inventory/inventory-runtime.js` · загрузка через `index.html`
Раздел — [[inventory]]

## Точки входа
`inventoryRuntime.getInventory`, `inventoryRuntime.getUnlockedInventorySlots`, `inventoryRuntime.normalizeInventoryItem`, `inventoryRuntime.getItemSpoilageState`, `inventoryRuntime.processPerishableItems`, `inventoryRuntime.getSelectedInventoryItem`, `inventoryRuntime.getItemDefinition`, `inventoryRuntime.getItemBulk`, `inventoryRuntime.getInventoryBulkUsage`, `inventoryRuntime.getInventoryBulkCapacity` и ещё 12

## Читает
Прямых ссылок на другие файлы в карте нет.

## Где используется
- [[code/js/inventory/item-registry|inventory/item-registry.js]] · `inventoryRuntime.getInventory`, `inventoryRuntime.getUnlockedInventorySlots`, `inventoryRuntime.normalizeInventoryItem`
- [[code/js/movement|movement.js]] · `inventoryRuntime.processPerishableItems`
- [[code/js/ui/inventory-ui|ui/inventory-ui.js]] · `inventoryRuntime.getItemSpoilageState`
- [[code/js/ui/mobile-ui|ui/mobile-ui.js]] · `inventoryRuntime.getInventory`

Неоднозначные имена — `interactions.replaceGroundItemAtWorld`, `interactions.addGroundItemDrop`.
