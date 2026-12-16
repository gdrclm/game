# player-renderer.js

Код — `js/render/player-renderer.js` · загрузка через `index.html`
Раздел — [[render]]

## Точки входа
`playerRenderer.drawPlayer`, `playerRenderer.getCurrentFrame`, `playerRenderer.resetFacing`, `playerRenderer.setFacingFromDelta`, `playerRenderer.getDrawMetrics`, `playerRenderer.getFrameByDirection`, `playerRenderer.setFacing`

## Читает
- [[code/js/render/camera-system|render/camera-system.js]] · `camera.isoToScreenTo`, `camera.isoToScreen`
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `render.render`
- [[code/js/ui/ui-system|ui/ui-system.js]] · `ui.markDirty`

## Где используется
- [[code/js/init|init.js]] · `playerRenderer.resetFacing`
- [[code/js/movement|movement.js]] · `playerRenderer.setFacingFromDelta`
- [[code/js/render/entity-renderer|render/entity-renderer.js]] · `playerRenderer.drawPlayer`
- [[code/js/ui/inventory-ui|ui/inventory-ui.js]] · `playerRenderer.getCurrentFrame`
