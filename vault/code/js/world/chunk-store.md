# chunk-store.js

Код — `js/world/chunk-store.js` · загрузка через `index.html`
Раздел — [[world]]

## Точки входа
`worldChunkStore.getChunkCoordinatesForWorld`, `worldChunkStore.getLocalCoordinatesForWorld`, `worldChunkStore.getChunk`, `worldChunkStore.getChunkKey`, `worldChunkStore.storeChunk`, `worldChunkStore.unloadChunk`

## Читает
- [[code/js/map/chunk-generator|map/chunk-generator.js]] · `chunkGenerator.ensureChunkGenerationLevel`
- [[code/js/pathfinding|pathfinding.js]] · `pathfinding.invalidateCaches`

## Где используется
- [[code/js/world/tile-query|world/tile-query.js]] · `worldChunkStore.getChunkCoordinatesForWorld`, `worldChunkStore.getChunk`, `worldChunkStore.getLocalCoordinatesForWorld`
