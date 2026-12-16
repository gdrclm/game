# chunk-renderer.js

Код — `js/render/chunk-renderer.js` · загрузка через `index.html`
Раздел — [[render]]

## Точки входа
`chunkRenderer.invalidateChunkRenderCache`, `chunkRenderer.getChunkWorldBounds`, `chunkRenderer.getChunkRenderSignature`, `chunkRenderer.drawChunkLayers`, `chunkRenderer.createRenderCanvas`, `chunkRenderer.ensureChunkRenderCache`, `chunkRenderer.getChunkCacheInvalidationCount`, `chunkRenderer.buildChunkRenderCache`, `chunkRenderer.drawChunk`, `createRenderCanvas` и ещё 24

## Читает
- [[code/js/content-registry|content-registry.js]] · `content.drawTileAtContext`, `content.getTravelZoneDefinition`
- [[code/js/render/camera-system|render/camera-system.js]] · `camera.projectIsoTo`, `camera.projectIso`
- [[code/js/crafting/resource-registry|crafting/resource-registry.js]] · `resourceRegistry.getLegacyTerrainGatherItemIds`
- [[code/js/expedition/bridge-runtime|expedition/bridge-runtime.js]] · `expedition.isFragileBridgeTile`
- [[code/js/perf/runtime-profiler|perf/runtime-profiler.js]] · `perf.incrementFrameStat`

## Где используется
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `chunkRenderer.getChunkWorldBounds`, `chunkRenderer.getChunkRenderSignature`, `chunkRenderer.drawChunkLayers`
- [[code/js/expedition/bridge-runtime|expedition/bridge-runtime.js]] · `chunkRenderer.invalidateChunkRenderCache`
- [[code/js/inventory/item-effects|inventory/item-effects.js]] · `chunkRenderer.invalidateChunkRenderCache`
- [[code/js/map/chunk-generator|map/chunk-generator.js]] · `chunkRenderer.invalidateChunkRenderCache`
- [[code/js/ui/action-ui|ui/action-ui.js]] · `chunkRenderer.invalidateChunkRenderCache`

Неоднозначные имена — `expedition.finalIslandIndex`.
