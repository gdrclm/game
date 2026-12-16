# house-runtime.js

Код — `js/houses/house-runtime.js` · загрузка через `index.html`
Раздел — [[houses]]

## Точки входа
`houses.getHouseAtChunkTile`, `houses.canTraverseBetweenTiles`, `houses.createChunkHouses`, `houses.doesShapeTouchHouse`, `houses.collectVisibleInteriorHouses`, `houses.collectVisibleExteriorHouses`, `houses.drawInteriorHouseList`, `houses.drawExteriorHouseSouthList`, `houses.drawExteriorHouseNorthList`, `houses.isTileBlockedByHouse` и ещё 8

## Читает
- [[code/js/houses/render/house-drawer|houses/render/house-drawer.js]] · `houseRenderer.collectVisibleInteriorHouses`, `houseRenderer.collectVisibleExteriorHouses`, `houseRenderer.drawInteriorHouseList` и ещё 5
- [[code/js/houses/layout/house-placement|houses/layout/house-placement.js]] · `houseLayout.createChunkHouses`, `houseLayout.doesShapeTouchHouse`
- [[code/js/houses/layout/house-layout-core|houses/layout/house-layout-core.js]] · `houseLayout.tileKey`
- [[code/js/utils|utils.js]] · `utils.normalizeModulo`

## Где используется
- [[code/js/render/entity-renderer|render/entity-renderer.js]] · `houses.collectVisibleInteriorHouses`, `houses.collectVisibleExteriorHouses`, `houses.drawInteriorHouseList` и ещё 2
- [[code/js/interactions/interaction-router|interactions/interaction-router.js]] · `houses.canTraverseBetweenTiles`
- [[code/js/interactions/world-spawn-runtime|interactions/world-spawn-runtime.js]] · `houses.getHouseAtChunkTile`
- [[code/js/map/chunk-generator|map/chunk-generator.js]] · `houses.createChunkHouses`
- [[code/js/map/topology-painter|map/topology-painter.js]] · `houses.doesShapeTouchHouse`
- [[code/js/pathfinding|pathfinding.js]] · `houses.canTraverseBetweenTiles`
- [[code/js/world/tile-query|world/tile-query.js]] · `houses.getHouseAtChunkTile`
