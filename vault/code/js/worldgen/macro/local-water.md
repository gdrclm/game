# local-water.js

Код — `js/worldgen/macro/local-water.js` · загрузка через `index.html`
Раздел — [[climate]]

## Точки входа
`worldgenMacro.measureLocalWater`, `worldgenMacro.createWaterAccessSummary`, `worldgenMacro.addWaterAccessCell`, `worldgenMacro.summarizeWaterAccess`, `worldgenMacro.serializeDrainageBranch`, `worldgenMacro.validateDrainageCoverage`, `worldgenMacro.validateWaterAccessSummary`, `worldgenMacro.validateWaterAccessSubset`, `worldgenMacro.validRetentionToSurfaceWater`, `worldgenMacro.traceDryLandAccess` и ещё 3

## Читает
- [[code/js/worldgen/macro/coastal-access-topology|worldgen/macro/coastal-access-topology.js]] · `worldgenMacro.forEachCardinalNeighbor`

## Где используется
- [[code/js/worldgen/macro/regional-island-environment|worldgen/macro/regional-island-environment.js]] · `worldgenMacro.measureLocalWater`, `worldgenMacro.createWaterAccessSummary`, `worldgenMacro.addWaterAccessCell` и ещё 9
- [[code/js/worldgen/macro/environmental-coverage|worldgen/macro/environmental-coverage.js]] · `worldgenMacro.serializeDrainageBranch`, `worldgenMacro.createWaterAccessSummary`, `worldgenMacro.addWaterAccessCell` и ещё 2
- [[code/js/worldgen/macro/macro-geography-generator|worldgen/macro/macro-geography-generator.js]] · `worldgenMacro.measureLocalWater`
