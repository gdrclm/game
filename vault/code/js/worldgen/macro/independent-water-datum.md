# independent-water-datum.js

Код — `js/worldgen/macro/independent-water-datum.js` · загрузка через `index.html`
Раздел — [[geology]]

## Точки входа
`worldgenMacro.referenceBasinWaterInventory`, `worldgenMacro.buildIndependentShoreline`, `worldgenMacro.solveIndependentWaterDatum`, `worldgenMacro.measureWaterAccommodation`

## Читает
- [[code/js/worldgen/macro/coastal-access-topology|worldgen/macro/coastal-access-topology.js]] · `worldgenMacro.forEachCardinalNeighbor`
- [[code/js/worldgen/macro/deterministic-rng|worldgen/macro/deterministic-rng.js]] · `worldgenMacro.deriveMacroSubSeed`
- [[code/js/worldgen/macro/offshore-elevation|worldgen/macro/offshore-elevation.js]] · `worldgenMacro.depositInheritedHotspotChain`

## Где используется
- [[code/js/worldgen/macro/relief-elevation-generator|worldgen/macro/relief-elevation-generator.js]] · `worldgenMacro.buildIndependentShoreline`, `worldgenMacro.referenceBasinWaterInventory`
