# resource-registry.js

Код — `js/crafting/resource-registry.js` · загрузка через `index.html`
Раздел — [[crafting]]

## Точки входа
`resourceRegistry.getBaseResourceDefinition`, `resourceRegistry.buildCatalogEntries`, `resourceRegistry.getLegacyTerrainGatherItemIds`, `resourceRegistry.getTerrainGatherLegacyItemIds`, `resourceRegistry.baseResources`, `resourceRegistry.resourceSubtypeDefinitions`, `resourceRegistry.terrainGatherProfiles`, `resourceRegistry.resourceNodeDefinitions`, `resourceRegistry.resourceCatalogItems`, `resourceRegistry.createValidatedResourceRegistry` и ещё 15

## Читает
Прямых ссылок на другие файлы в карте нет.

## Где используется
- [[code/js/map/map-runtime|map/map-runtime.js]] · `resourceRegistry.getTerrainGatherLegacyItemIds`, `resourceRegistry.getBaseResourceDefinition`
- [[code/js/inventory/item-catalog|inventory/item-catalog.js]] · `resourceRegistry.buildCatalogEntries`
- [[code/js/render/chunk-renderer|render/chunk-renderer.js]] · `resourceRegistry.getLegacyTerrainGatherItemIds`
