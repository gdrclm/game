# interaction-renderer.js

Код — `js/render/interaction-renderer.js` · загрузка через `index.html`
Раздел — [[render]]

## Точки входа
`interactionRenderer.collectVisibleInteractions`, `interactionRenderer.drawInteractionList`, `interactionRenderer.drawInteractions`

## Читает
- [[code/js/render/camera-system|render/camera-system.js]] · `camera.isoToScreenTo`, `camera.isoToScreen`
- [[code/js/interactions/world-spawn-runtime|interactions/world-spawn-runtime.js]] · `interactions.syncResourceNodeInteractionState`
- [[code/js/perf/runtime-profiler|perf/runtime-profiler.js]] · `perf.incrementFrameStat`

## Где используется
- [[code/js/render/entity-renderer|render/entity-renderer.js]] · `interactionRenderer.collectVisibleInteractions`, `interactionRenderer.drawInteractionList`
- [[code/js/render/debug-renderer|render/debug-renderer.js]] · `interactionRenderer.collectVisibleInteractions`
