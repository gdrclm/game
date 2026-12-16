# entity-renderer.js

Код — `js/render/entity-renderer.js` · загрузка через `index.html`
Раздел — [[render]]

## Точки входа
`entityRenderer.drawWorldEntities`, `entityRenderer.drawWorldOverlays`, `entityRenderer.hasOverlayContent`, `entityRenderer.drawRoute`, `entityRenderer.drawSelectedWorldTile`, `entityRenderer.drawSceneEntities`, `fillScreenPoint`, `getScreenViewportBounds`, `rectContainsPoint`, `getRouteRenderStride` и ещё 16

## Читает
- [[code/js/houses/house-runtime|houses/house-runtime.js]] · `houses.collectVisibleInteriorHouses`, `houses.collectVisibleExteriorHouses`, `houses.drawInteriorHouseList` и ещё 2
- [[code/js/effects-system|effects-system.js]] · `effects.getNow`, `effects.getActiveEffects`
- [[code/js/perf/runtime-profiler|perf/runtime-profiler.js]] · `perf.incrementFrameStat`, `perf.measure`
- [[code/js/render/camera-system|render/camera-system.js]] · `camera.isoToScreenTo`, `camera.isoToScreen`
- [[code/js/render/interaction-renderer|render/interaction-renderer.js]] · `interactionRenderer.collectVisibleInteractions`, `interactionRenderer.drawInteractionList`
- [[code/js/content-registry|content-registry.js]] · `content.getRouteBandDefinition`
- [[code/js/render/effect-renderer|render/effect-renderer.js]] · `effectRenderer.drawEffects`
- [[code/js/render/player-renderer|render/player-renderer.js]] · `playerRenderer.drawPlayer`

## Где используется
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `entityRenderer.drawWorldEntities`, `entityRenderer.hasOverlayContent`, `entityRenderer.drawWorldOverlays`
