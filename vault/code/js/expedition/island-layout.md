# island-layout.js

Код — `js/expedition/island-layout.js` · загрузка через `index.html`
Раздел — [[expedition]]

## Точки входа
`islandLayout.resetLayoutState`, `islandLayout.buildPlacedIsland`, `islandLayout.finalIslandIndex`, `islandLayout.getWorldLayoutPlan`, `islandLayout.getArchetypeDefinition`, `islandLayout.getScenarioDefinition`, `islandLayout.buildResourceNodeDensityProfile`, `islandLayout.buildIslandProgression`, `islandLayout.assignHouseProfile`, `expedition.islandLayout` и ещё 5

## Читает
- [[code/js/expedition/shape-builders|expedition/shape-builders.js]] · `expeditionShapeBuilders.getAbsoluteBoundaryChunks`, `expeditionShapeBuilders.getRelativeBoundaryChunks`, `expeditionShapeBuilders.buildTranslatedChunks` и ещё 5
- [[code/js/expedition/expedition-shared|expedition/expedition-shared.js]] · `expeditionShared.finalIslandIndex`, `expeditionShared.DIRECTIONS`, `expeditionShared.directionByName` и ещё 3
- [[code/js/expedition/house-profiles|expedition/house-profiles.js]] · `expeditionHouseProfiles.assignIslandHousePlan`, `expeditionHouseProfiles.assignHouseProfile`
- [[code/js/utils|utils.js]] · `utils.createSeededRandom`

## Где используется
- [[code/js/expedition/progression|expedition/progression.js]] · `islandLayout.buildPlacedIsland`, `islandLayout.resetLayoutState`
