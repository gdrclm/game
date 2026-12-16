# marine-route-geometry.js

Код — `js/worldgen/macro/marine-route-geometry.js` · загрузка через `index.html`
Раздел — [[transport]]

## Точки входа
`worldgenMacro.measureChangedLanes`, `worldgenMacro.validateMarineRouteGeometry`, `worldgenMacro.buildMarineAccessEdges`, `worldgenMacro.findIslandPassages`, `worldgenMacro.findCoastalInletPassages`, `worldgenMacro.collectCorridorOutage`, `worldgenMacro.buildMarineRouteGeometry`, `worldgenMacro.surveyMarineRouteGeometry`

## Читает
- [[code/js/worldgen/macro/marine-passage-geometry|worldgen/macro/marine-passage-geometry.js]] · `worldgenMacro.isOpenWaterTerminal`, `worldgenMacro.buildIslandPassageSections`, `worldgenMacro.buildCoastalInletSections`
- [[code/js/worldgen/macro/regional-passage-geometry|worldgen/macro/regional-passage-geometry.js]] · `worldgenMacro.measureRegionalPassages`
- [[code/js/worldgen/macro/stitched-marine-survey|worldgen/macro/stitched-marine-survey.js]] · `worldgenMacro.validateStitchedMarineGeometry`

## Где используется
- [[code/js/worldgen/macro/connectivity-graph-builder|worldgen/macro/connectivity-graph-builder.js]] · `worldgenMacro.measureChangedLanes`, `worldgenMacro.collectCorridorOutage`, `worldgenMacro.buildMarineAccessEdges` и ещё 2
- [[code/js/worldgen/macro/macro-geography-package-builder|worldgen/macro/macro-geography-package-builder.js]] · `worldgenMacro.buildMarineRouteGeometry`, `worldgenMacro.surveyMarineRouteGeometry`
- [[code/js/worldgen/macro/contracts|worldgen/macro/contracts.js]] · `worldgenMacro.validateMarineRouteGeometry`
- [[code/js/worldgen/macro/regional-passage-geometry|worldgen/macro/regional-passage-geometry.js]] · `worldgenMacro.measureChangedLanes`
- [[code/js/worldgen/phase2/intake/index|worldgen/phase2/intake/index.js]] · `worldgenMacro.validateMarineRouteGeometry`
