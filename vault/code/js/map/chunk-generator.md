# chunk-generator.js

Код — `js/map/chunk-generator.js` · загрузка через `index.html`
Раздел — [[map]]

## Точки входа
`chunkGenerator.prewarmChunks`, `chunkGenerator.ensureChunkGenerationLevel`, `chunkGenerator.resetGenerationRuntime`, `chunkGenerator.generateChunk`, `chunkGenerator.getHouseCellSet`, `chunkGenerator.canAssignTravelZone`, `chunkGenerator.assignTravelZone`, `chunkGenerator.clearTravelZoneArea`, `chunkGenerator.isDecoratableTravelTile`, `chunkGenerator.countNeighborsByType` и ещё 23

## Читает
- [[code/js/content-registry|content-registry.js]] · `content.isPassableTile`, `content.getTravelZoneDefinition`
- [[code/js/expedition/progression|expedition/progression.js]] · `expedition.getIslandRecord`, `expedition.getIslandChunkRecord`
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `render.markSceneLayersDirty`, `render.render`
- [[code/js/houses/house-runtime|houses/house-runtime.js]] · `houses.createChunkHouses`
- [[code/js/pathfinding|pathfinding.js]] · `pathfinding.invalidateCaches`
- [[code/js/perf/runtime-profiler|perf/runtime-profiler.js]] · `perf.measure`
- [[code/js/render/chunk-renderer|render/chunk-renderer.js]] · `chunkRenderer.invalidateChunkRenderCache`
- [[code/js/utils|utils.js]] · `utils.createSeededRandom`

## Где используется
- [[code/js/init|init.js]] · `chunkGenerator.resetGenerationRuntime`, `chunkGenerator.prewarmChunks`
- [[code/js/expedition/progression|expedition/progression.js]] · `chunkGenerator.prewarmChunks`
- [[code/js/input|input.js]] · `chunkGenerator.prewarmChunks`
- [[code/js/map-generator|map-generator.js]] · `chunkGenerator.generateChunk`
- [[code/js/movement|movement.js]] · `chunkGenerator.prewarmChunks`
- [[code/js/world/chunk-store|world/chunk-store.js]] · `chunkGenerator.ensureChunkGenerationLevel`

Неоднозначные имена — `interactions.buildInteractionTileMap`, `interactions.createChunkInteractions`, `map.chunkGenerator`.
