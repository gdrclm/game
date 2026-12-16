# expedition-shared.js

Код — `js/expedition/expedition-shared.js` · загрузка через `index.html`
Раздел — [[expedition]]

## Точки входа
`expeditionShared.clamp`, `expeditionShared.chunkKey`, `expeditionShared.createIslandRandom`, `expeditionShared.finalIslandIndex`, `expeditionShared.DIRECTIONS`, `expeditionShared.directionByName`, `expedition.finalIslandIndex`

## Читает
- [[code/js/utils|utils.js]] · `utils.createSeededRandom`

## Где используется
- [[code/js/expedition/island-layout|expedition/island-layout.js]] · `expeditionShared.finalIslandIndex`, `expeditionShared.DIRECTIONS`, `expeditionShared.directionByName` и ещё 3
- [[code/js/expedition/shape-builders|expedition/shape-builders.js]] · `expeditionShared.DIRECTIONS`, `expeditionShared.directionByName`, `expeditionShared.chunkKey` и ещё 1
- [[code/js/expedition/house-profiles|expedition/house-profiles.js]] · `expeditionShared.createIslandRandom`, `expeditionShared.clamp`
- [[code/js/expedition/progression|expedition/progression.js]] · `expeditionShared.chunkKey`, `expeditionShared.finalIslandIndex`
- [[code/js/expedition/weather-runtime|expedition/weather-runtime.js]] · `expeditionShared.clamp`, `expeditionShared.createIslandRandom`

Неоднозначные имена — `expedition.finalIslandIndex`.
