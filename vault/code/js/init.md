# init.js

Код — `js/init.js` · загрузка через `index.html`
Раздел — [[01_Architecture]]

## Точки входа
`gameLifecycle.initGame`, `gameLifecycle.loadGameFromSlot`, `gameLifecycle.startNewGame`, `ui.lastActionMessage`, `ui.lastActionContextKey`, `gameLifecycle.initializeGame`, `cancelPostFirstRenderStartupWork`, `scheduleStartupIdleCallback`, `stopActiveGameLoops`, `getChunkCoordinatesAroundPlayer` и ещё 19

## Читает · показано 10 из 11
- [[code/js/map/map-runtime|map/map-runtime.js]] · `mapRuntime.captureVisibleWorld`, `mapRuntime.clearPersistedExploration`, `mapRuntime.getPersistedWorldSeed` и ещё 1
- [[code/js/state/save-load|state/save-load.js]] · `saveLoad.applySnapshotToState`, `saveLoad.resetRuntimeState`, `saveLoad.clearStorage` и ещё 1
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `render.stopCameraAnimation`, `render.centerCameraOn`, `render.render`
- [[code/js/input|input.js]] · `input.handleClick`, `input.handleKeyDown`
- [[code/js/map/chunk-generator|map/chunk-generator.js]] · `chunkGenerator.resetGenerationRuntime`, `chunkGenerator.prewarmChunks`
- [[code/js/ui/ui-system|ui/ui-system.js]] · `ui.initializeLayout`, `ui.handleResize`
- [[code/js/effects-system|effects-system.js]] · `effects.clearAllEffects`
- [[code/js/expedition/progression|expedition/progression.js]] · `expedition.resetArchipelago`
- [[code/js/movement|movement.js]] · `movement.endMovement`
- [[code/js/render/player-renderer|render/player-renderer.js]] · `playerRenderer.resetFacing`

## Где используется
- [[code/js/ui/status-ui|ui/status-ui.js]] · `gameLifecycle.loadGameFromSlot`, `gameLifecycle.startNewGame`
- [[code/js/perf/runtime-profiler|perf/runtime-profiler.js]] · `gameLifecycle.initGame`

Неоднозначные имена — `ui.lastActionMessage`, `ui.lastActionContextKey`.
