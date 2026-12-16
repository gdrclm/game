# item-registry.js

Код — `js/inventory/item-registry.js` · загрузка через `index.html`
Раздел — [[inventory]]

## Точки входа
`itemRegistry.getItemDefinition`, `itemRegistry.createInventoryItem`, `itemRegistry.itemDefinitions`, `itemRegistry.getTierByIsland`, `itemRegistry.getQuestCategoryLabel`, `itemRegistry.getItemQuestCategories`, `itemRegistry.definitionMatchesRequirement`, `itemRegistry.itemMatchesRequirement`, `itemRegistry.requirementMatchesItem`, `itemRegistry.evaluateRequirementMatches` и ещё 10

## Читает
- [[code/js/inventory/inventory-runtime|inventory/inventory-runtime.js]] · `inventoryRuntime.getInventory`, `inventoryRuntime.getUnlockedInventorySlots`, `inventoryRuntime.normalizeInventoryItem`

## Где используется
- [[code/js/expedition/boat-runtime|expedition/boat-runtime.js]] · `itemRegistry.getItemDefinition`
- [[code/js/expedition/bridge-runtime|expedition/bridge-runtime.js]] · `itemRegistry.getItemDefinition`
- [[code/js/pathfinding|pathfinding.js]] · `itemRegistry.itemDefinitions`
- [[code/js/ui/action-ui|ui/action-ui.js]] · `itemRegistry.createInventoryItem`
