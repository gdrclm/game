# tile-query.js

Код — `js/world/tile-query.js` · загрузка через `index.html`
Раздел — [[world]]

## Точки входа
`worldTileQuery.getTileInfo`, `worldTileQuery.updatePlayerContext`

## Читает
- [[code/js/expedition/progression|expedition/progression.js]] · `expedition.getTraversalZoneKey`, `expedition.getTraversalLabel`, `expedition.getTraversalBand` и ещё 2
- [[code/js/content-registry|content-registry.js]] · `content.getTileLabel`, `content.getTileMovementFactor`, `content.getTileRouteBand` и ещё 1
- [[code/js/world/chunk-store|world/chunk-store.js]] · `worldChunkStore.getChunkCoordinatesForWorld`, `worldChunkStore.getChunk`, `worldChunkStore.getLocalCoordinatesForWorld`
- [[code/js/houses/house-runtime|houses/house-runtime.js]] · `houses.getHouseAtChunkTile`

## Где используется
Прямых ссылок из других файлов в карте нет.

Неоднозначные имена — `interactions.getInteractionAtChunkTile`, `interactions.getAdjacentInteraction`.
