# environmental-coverage.js

Код — `js/worldgen/macro/environmental-coverage.js` · загрузка через `index.html`
Раздел — [[climate]]

## Точки входа
`worldgenMacro.validateEnvironmentalCoverage`, `worldgenMacro.buildEnvironmentalCoverage`, `worldgenMacro.measureReliefRefuges`

## Читает
- [[code/js/worldgen/macro/local-water|worldgen/macro/local-water.js]] · `worldgenMacro.serializeDrainageBranch`, `worldgenMacro.createWaterAccessSummary`, `worldgenMacro.addWaterAccessCell` и ещё 2
- [[code/js/worldgen/macro/coastal-access-topology|worldgen/macro/coastal-access-topology.js]] · `worldgenMacro.forEachCardinalNeighbor`

## Где используется
- [[code/js/worldgen/macro/contracts|worldgen/macro/contracts.js]] · `worldgenMacro.validateEnvironmentalCoverage`
- [[code/js/worldgen/macro/macro-geography-package-builder|worldgen/macro/macro-geography-package-builder.js]] · `worldgenMacro.buildEnvironmentalCoverage`
- [[code/js/worldgen/phase2/intake/index|worldgen/phase2/intake/index.js]] · `worldgenMacro.validateEnvironmentalCoverage`
