# interaction-router.js

Код — `js/interactions/interaction-router.js` · загрузка через `index.html`
Раздел — [[interactions]]

## Точки входа
`interactionRouter.getInteractionAtChunkTile`, `interactionRouter.getInteractionAtWorld`, `interactionRouter.getGroundItemAtWorld`, `interactionRouter.getAdjacentInteraction`, `interactionRouter.isAdjacentToInteraction`, `interactionRouter.resolveClickTarget`, `interactions.router`, `interactions.getInteractionAtChunkTile`, `interactions.getInteractionAtWorld`, `interactions.getGroundItemAtWorld` и ещё 3

## Читает
- [[code/js/content-registry|content-registry.js]] · `content.isPassableTile`
- [[code/js/houses/house-runtime|houses/house-runtime.js]] · `houses.canTraverseBetweenTiles`
- [[code/js/pathfinding|pathfinding.js]] · `pathfinding.findPathResult`

## Где используется
- [[code/js/interaction-system|interaction-system.js]] · `interactionRouter.getInteractionAtChunkTile`, `interactionRouter.getInteractionAtWorld`, `interactionRouter.getGroundItemAtWorld` и ещё 3
