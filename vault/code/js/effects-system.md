# effects-system.js

Код — `js/effects-system.js` · загрузка через `index.html`
Раздел — [[render]]

## Точки входа
`effects.spawnInventoryUse`, `effects.getNow`, `effects.getActiveEffects`, `effects.pruneExpiredEffects`, `effects.spawnChestResolution`, `effects.clearAllEffects`

## Читает
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `render.render`

## Где используется
- [[code/js/render/effect-renderer|render/effect-renderer.js]] · `effects.getNow`, `effects.getActiveEffects`
- [[code/js/render/entity-renderer|render/entity-renderer.js]] · `effects.getNow`, `effects.getActiveEffects`
- [[code/js/ui/ui-system|ui/ui-system.js]] · `effects.spawnInventoryUse`, `effects.spawnChestResolution`
- [[code/js/dialogue/dialogue-runtime|dialogue/dialogue-runtime.js]] · `effects.spawnInventoryUse`
- [[code/js/init|init.js]] · `effects.clearAllEffects`
- [[code/js/render/scene-renderer|render/scene-renderer.js]] · `effects.pruneExpiredEffects`
- [[code/js/ui/action-ui|ui/action-ui.js]] · `effects.spawnInventoryUse`
- [[code/js/ui/merchant-ui|ui/merchant-ui.js]] · `effects.spawnInventoryUse`
