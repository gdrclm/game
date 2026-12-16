# hydrosphere-generator.js

Код — `js/worldgen/macro/hydrosphere-generator.js` · загрузка через `index.html`
Раздел — [[climate]]

## Точки входа
`worldgenMacro.getHydrosphereGeneratorDescriptor`, `worldgenMacro.generateHydrosphere`, `worldgenMacro.getHydrosphereInputContract`, `worldgenMacro.getHydrosphereOutputContract`, `worldgenMacro.getOceanBasinFloodFillContract`, `worldgenMacro.getOceanConnectivityMaskFieldContract`, `worldgenMacro.getSeaRegionClustersContract`, `worldgenMacro.getSeaNavigabilityTaggingContract`, `worldgenMacro.getCoastalShelfDepthFieldContract`, `worldgenMacro.getCoastalDepthApproximationContract` и ещё 11

## Читает
- [[code/js/worldgen/macro/shared|worldgen/macro/shared.js]] · `worldgenMacro.todoContractedCode`, `worldgenMacro.phaseVersion`, `worldgenMacro.normalizeSeed` и ещё 3
- [[code/js/worldgen/macro/deterministic-rng|worldgen/macro/deterministic-rng.js]] · `worldgenMacro.buildMacroSubSeedNamespace`, `worldgenMacro.deriveMacroSubSeed`
- [[code/js/worldgen/macro/region-contracts|worldgen/macro/region-contracts.js]] · `worldgenMacro.createSeaRegionRecordSkeleton`, `worldgenMacro.createRiverBasinRecordSkeleton`

## Где используется
- [[code/js/worldgen/macro/physical/generators/index|worldgen/macro/physical/generators/index.js]] · `worldgenMacro.getHydrosphereGeneratorDescriptor`, `worldgenMacro.generateHydrosphere`
