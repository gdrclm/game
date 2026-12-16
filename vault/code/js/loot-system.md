# loot-system.js

Код — `js/loot-system.js` · загрузка через `index.html`
Раздел — [[inventory]]

## Точки входа
`loot.isItemStackable`, `loot.createInventoryItem`, `loot.createChestLootPlan`, `loot.SPECIAL_DROP_ICONS`, `loot.getItemDefinition`, `loot.describeItem`, `loot.getConsumableEffect`, `loot.getItemBaseValue`, `loot.getMerchantBuyPrice`, `loot.getMerchantSellPrice` и ещё 17

## Читает
- [[code/js/quests/bag-upgrade-runtime|quests/bag-upgrade-runtime.js]] · `bagUpgradeRuntime.getActiveBagQuestGenerationBias`

## Где используется
- [[code/js/interactions/world-spawn-runtime|interactions/world-spawn-runtime.js]] · `loot.isItemStackable`, `loot.createChestLootPlan`
- [[code/js/ui/ui-system|ui/ui-system.js]] · `loot.isItemStackable`, `loot.createInventoryItem`
