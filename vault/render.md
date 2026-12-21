# render

Камера, чанки, сущности и эффекты на экране.

[[00_INDEX]] · [[map]] · [[ui_controls]]

Atlas-4 в `docs/context/review/atlas4/`. Проверка изометрии и масштаба без изменения физики — `view4.cjs` и `handoff4.py`. Ограничения в HANDOFF.md.

## Код и ориентиры

- [[code/js/effects-system|effects-system.js]] · `js/effects-system.js` · getActiveEffects / clearAllEffects
- [[code/js/render/camera-system|render/camera-system.js]] · `js/render/camera-system.js` · getZoom / setZoom
- [[code/js/render/chunk-renderer|render/chunk-renderer.js]] · `js/render/chunk-renderer.js` · drawChunkLayers / drawChunk
- [[code/js/render/debug-renderer|render/debug-renderer.js]] · `js/render/debug-renderer.js` · drawCraftAvailabilityChip / drawDebugOverlay
- [[code/js/render/effect-renderer|render/effect-renderer.js]] · `js/render/effect-renderer.js` · drawRewardFloat / drawEffects
- [[code/js/render/entity-renderer|render/entity-renderer.js]] · `js/render/entity-renderer.js` · drawWorldOverlays / drawSceneEntities
- [[code/js/render/interaction-renderer|render/interaction-renderer.js]] · `js/render/interaction-renderer.js` · drawInteractionList / drawInteractions
- [[code/js/render/player-renderer|render/player-renderer.js]] · `js/render/player-renderer.js` · drawPlayer / resetFacing
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `js/render/scene-renderer.js` · stopCameraAnimation / settleCameraOnPlayer
