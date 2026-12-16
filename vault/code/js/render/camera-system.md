# camera-system.js

Код — `js/render/camera-system.js` · загрузка через `index.html`
Раздел — [[render]]

## Точки входа
`camera.isoToScreen`, `camera.isoToScreenTo`, `camera.getZoom`, `camera.centerCameraOn`, `camera.projectIso`, `camera.projectIsoTo`, `camera.updateCamera`, `camera.isCameraSettled`, `camera.stopCameraAnimation`, `camera.setZoom` и ещё 12

## Читает
Прямых ссылок на другие файлы в карте нет.

## Где используется · показано 10 из 11
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `camera.getZoom`, `camera.updateCamera`, `camera.isCameraSettled` и ещё 3
- [[code/js/ui/ui-system|ui/ui-system.js]] · `camera.centerCameraOn`, `camera.getZoom`, `camera.setZoom`
- [[code/js/houses/render/house-drawer|houses/render/house-drawer.js]] · `camera.isoToScreenTo`, `camera.isoToScreen`
- [[code/js/map/map-runtime|map/map-runtime.js]] · `camera.isoToScreenTo`, `camera.isoToScreen`
- [[code/js/render/chunk-renderer|render/chunk-renderer.js]] · `camera.projectIsoTo`, `camera.projectIso`
- [[code/js/render/effect-renderer|render/effect-renderer.js]] · `camera.isoToScreenTo`, `camera.isoToScreen`
- [[code/js/render/entity-renderer|render/entity-renderer.js]] · `camera.isoToScreenTo`, `camera.isoToScreen`
- [[code/js/render/interaction-renderer|render/interaction-renderer.js]] · `camera.isoToScreenTo`, `camera.isoToScreen`
- [[code/js/render/player-renderer|render/player-renderer.js]] · `camera.isoToScreenTo`, `camera.isoToScreen`
- [[code/js/render/debug-renderer|render/debug-renderer.js]] · `camera.isoToScreenTo`
