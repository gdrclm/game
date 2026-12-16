# regional-island-environment.js

Код — `js/worldgen/macro/regional-island-environment.js` · загрузка через `index.html`
Раздел — [[islands]]

## Точки входа
`worldgenMacro.validateRegionalIslandEnvironment`, `worldgenMacro.buildRegionalIslandEnvironment`, `worldgenMacro.measureIslandDrainage`

## Читает
- [[code/js/worldgen/macro/local-water|worldgen/macro/local-water.js]] · `worldgenMacro.measureLocalWater`, `worldgenMacro.createWaterAccessSummary`, `worldgenMacro.addWaterAccessCell` и ещё 9
- [[code/js/worldgen/macro/regional-island-terrain|worldgen/macro/regional-island-terrain.js]] · `worldgenMacro.measureIslandPhysicalSetting`, `worldgenMacro.validateIslandPhysicalSetting`
- [[code/js/worldgen/macro/coastal-access-topology|worldgen/macro/coastal-access-topology.js]] · `worldgenMacro.forEachCardinalNeighbor`
- [[code/js/worldgen/macro/final-drainage|worldgen/macro/final-drainage.js]] · `worldgenMacro.routeSurfaceDrainage`
- [[code/js/worldgen/macro/regional-archipelago-surface|worldgen/macro/regional-archipelago-surface.js]] · `worldgenMacro.decodeRegionalElevation`
- [[code/js/worldgen/macro/regional-archipelago-water|worldgen/macro/regional-archipelago-water.js]] · `worldgenMacro.indexRegionalOpenWater`

## Где используется
- [[code/js/worldgen/macro/regional-archipelago|worldgen/macro/regional-archipelago.js]] · `worldgenMacro.buildRegionalIslandEnvironment`, `worldgenMacro.validateRegionalIslandEnvironment`
- [[code/js/worldgen/phase2/intake/index|worldgen/phase2/intake/index.js]] · `worldgenMacro.validateRegionalIslandEnvironment`
