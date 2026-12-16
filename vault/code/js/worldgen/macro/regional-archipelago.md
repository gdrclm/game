# regional-archipelago.js

Код — `js/worldgen/macro/regional-archipelago.js` · загрузка через `index.html`
Раздел — [[islands]]

## Точки входа
`worldgenMacro.buildRegionalArchipelago`, `worldgenMacro.bindRegionalArchipelago`, `worldgenMacro.validateRegionalArchipelago`

## Читает
- [[code/js/worldgen/macro/regional-archipelago-islands|worldgen/macro/regional-archipelago-islands.js]] · `worldgenMacro.extractRegionalArchipelagoIslands`, `worldgenMacro.preserveRegionalWaterSeparations`, `worldgenMacro.validateRegionalIslandSurface`
- [[code/js/worldgen/macro/regional-archipelago-surface|worldgen/macro/regional-archipelago-surface.js]] · `worldgenMacro.buildRegionalArchipelagoSurface`, `worldgenMacro.encodeRegionalElevation`, `worldgenMacro.decodeRegionalElevation`
- [[code/js/worldgen/macro/regional-archipelago-water|worldgen/macro/regional-archipelago-water.js]] · `worldgenMacro.buildRegionalArchipelagoWaterNetwork`, `worldgenMacro.measureRegionalCarrierCapacity`
- [[code/js/worldgen/macro/regional-island-environment|worldgen/macro/regional-island-environment.js]] · `worldgenMacro.buildRegionalIslandEnvironment`, `worldgenMacro.validateRegionalIslandEnvironment`
- [[code/js/worldgen/macro/regional-water-projection|worldgen/macro/regional-water-projection.js]] · `worldgenMacro.measureRegionalWaterProjection`, `worldgenMacro.allowsRegionalWaterStep`
- [[code/js/worldgen/macro/coastal-access-topology|worldgen/macro/coastal-access-topology.js]] · `worldgenMacro.forEachCardinalNeighbor`
- [[code/js/worldgen/macro/connectivity-graph-builder|worldgen/macro/connectivity-graph-builder.js]] · `worldgenMacro.resolvePhysicalCoastalTopology`
- [[code/js/worldgen/macro/deterministic-rng|worldgen/macro/deterministic-rng.js]] · `worldgenMacro.deriveMacroSubSeed`

## Где используется
- [[code/js/worldgen/macro/macro-geography-generator|worldgen/macro/macro-geography-generator.js]] · `worldgenMacro.buildRegionalArchipelago`, `worldgenMacro.bindRegionalArchipelago`
- [[code/js/worldgen/macro/contracts|worldgen/macro/contracts.js]] · `worldgenMacro.validateRegionalArchipelago`
