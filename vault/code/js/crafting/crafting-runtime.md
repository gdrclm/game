# crafting-runtime.js

Код — `js/crafting/crafting-runtime.js` · загрузка через `index.html`
Раздел — [[crafting]]

## Точки входа
- `evaluateRecipe(recipeId, options = {})` — проверяет рецепт, возвращает план или причину отказа. stockEntries или mode: abstract выбирают абстрактные запасы. В игровом инвентаре отдельная проверка вместимости находится в `evaluateRecipeAgainstInventory(recipeId, options = {})`.
- `craftRecipe(recipeId, options = {})` — выполняет крафт в выбранном режиме и возвращает результат операции. При изменении состава рецепта см. [[code/js/crafting/recipe-registry|recipe-registry.js]].

`craftingRuntime.evaluateRecipeAgainstInventory`, `craftingRuntime.buildStockEntry`, `craftingRuntime.normalizeCraftStockEntries`, `craftingRuntime.countStockEntry`, `craftingRuntime.resolveAvailableStations`, `craftingRuntime.getCompiledRecipe`, `craftingRuntime.getCompiledRecipes`, `craftingRuntime.getRecipesForStation`, `craftingRuntime.evaluateRecipeAgainstStock`, `craftingRuntime.craftRecipeAgainstStock` и ещё 9

## Читает
- [[code/js/crafting/recipe-registry|recipe-registry.js]] · определения рецептов
- [[code/js/crafting/station-runtime|station-runtime.js]] · активные станции
- [[code/js/inventory/inventory-runtime|inventory-runtime.js]] · состояние игрового инвентаря

## Где используется
- [[code/js/render/debug-renderer|render/debug-renderer.js]] · `craftingRuntime.evaluateRecipeAgainstInventory`
