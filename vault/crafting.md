# crafting

Рецепты, компоненты, контейнеры и выполнение крафта.

[[00_INDEX]] · [[inventory]] · [[economy]]

## Код и ориентиры

- `js/crafting/component-registry.js` · getMerchantInterestForInventoryItemId / matchesMerchantInterest
- `js/crafting/compression-runtime.js` · evaluateCompressionForSourceItem / compressSourceItem
- `js/crafting/container-registry.js` · isContainerItem / getFillTargetStateId
- `js/crafting/craft-balance-runtime.js` · buildCraftTreeBalanceAudit / validateCraftTreeBalance
- `js/crafting/crafting-runtime.js` · unlockRecipe / unlockStation
- `js/crafting/island-need-profile.js` · expandNeedBucket / getExpandedNeedWindow
- `js/crafting/recipe-registry.js` · getRecipesForIsland / getRecipesByResultId
- `js/crafting/resource-registry.js` · getTerrainGatherLegacyItemIds / getLegacyTerrainGatherItemIds
- `js/crafting/station-runtime.js` · resolveAvailableStations / getActiveStationContext
