# scene-renderer.js

Код — `js/render/scene-renderer.js` · загрузка через `index.html`
Раздел — [[render]]

## Точки входа
`render.render`, `render.markSceneLayersDirty`, `render.getTimeOfDayDefinition`, `render.stopCameraAnimation`, `render.renderWithInterpolation`, `render.hasPendingRender`, `render.advanceTimeOfDay`, `render.centerCameraOn`, `render.settleCameraOnPlayer`, `render.requestRender` и ещё 69

## Читает
- [[code/js/render/camera-system|render/camera-system.js]] · `camera.getZoom`, `camera.updateCamera`, `camera.isCameraSettled` и ещё 3
- [[code/js/perf/runtime-profiler|perf/runtime-profiler.js]] · `perf.measure`, `perf.setFrameStat`, `perf.recordFrame` и ещё 2
- [[code/js/expedition/weather-runtime|expedition/weather-runtime.js]] · `weatherRuntime.drawCurrentWeatherOverlay`, `weatherRuntime.getWeatherForIsland`, `weatherRuntime.getWeather`
- [[code/js/render/chunk-renderer|render/chunk-renderer.js]] · `chunkRenderer.getChunkWorldBounds`, `chunkRenderer.getChunkRenderSignature`, `chunkRenderer.drawChunkLayers`
- [[code/js/render/entity-renderer|render/entity-renderer.js]] · `entityRenderer.drawWorldEntities`, `entityRenderer.hasOverlayContent`, `entityRenderer.drawWorldOverlays`
- [[code/js/render/debug-renderer|render/debug-renderer.js]] · `debugRenderer.drawDebugOverlay`, `debugRenderer.updateDebugPanel`
- [[code/js/effects-system|effects-system.js]] · `effects.pruneExpiredEffects`
- [[code/js/ui/ui-system|ui/ui-system.js]] · `ui.refreshDirty`

## Где используется · показано 10 из 14
- [[code/js/movement|movement.js]] · `render.advanceTimeOfDay`, `render.stopCameraAnimation`, `render.settleCameraOnPlayer` и ещё 2
- [[code/js/init|init.js]] · `render.stopCameraAnimation`, `render.centerCameraOn`, `render.render`
- [[code/js/ui/ui-system|ui/ui-system.js]] · `render.getTimeOfDayDefinition`, `render.render`, `render.hasPendingRender`
- [[code/js/map/chunk-generator|map/chunk-generator.js]] · `render.markSceneLayersDirty`, `render.render`
- [[code/js/effects-system|effects-system.js]] · `render.render`
- [[code/js/expedition/bridge-runtime|expedition/bridge-runtime.js]] · `render.markSceneLayersDirty`
- [[code/js/houses/render/house-svg-utils|houses/render/house-svg-utils.js]] · `render.render`
- [[code/js/input|input.js]] · `render.render`
- [[code/js/interactions/world-spawn-runtime|interactions/world-spawn-runtime.js]] · `render.markSceneLayersDirty`
- [[code/js/inventory/item-effects|inventory/item-effects.js]] · `render.markSceneLayersDirty`

Неоднозначные имена — `expedition.finalIslandIndex`.
