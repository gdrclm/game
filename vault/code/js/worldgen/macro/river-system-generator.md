# river-system-generator.js

Код — `js/worldgen/macro/river-system-generator.js` · загрузка через `index.html`
Раздел — [[climate]]

## Точки входа
`worldgenMacro.getRiverSystemGeneratorDescriptor`, `worldgenMacro.generateRiverSystem`, `worldgenMacro.getRiverSystemInputContract`, `worldgenMacro.getRiverSystemOutputContract`, `worldgenMacro.getDownhillFlowRoutingContract`, `worldgenMacro.getFlowAccumulationFieldContract`, `worldgenMacro.getDeltaLakeMarshTaggingContract`, `worldgenMacro.getMajorRiverCandidatesContract`, `worldgenMacro.getRiverBasinRecordOutputContract`, `worldgenMacro.getHydrologyDebugExportContract` и ещё 9

## Читает
- [[code/js/worldgen/macro/shared|worldgen/macro/shared.js]] · `worldgenMacro.phaseVersion`, `worldgenMacro.normalizeSeed`, `worldgenMacro.phaseId` и ещё 2
- [[code/js/worldgen/macro/deterministic-rng|worldgen/macro/deterministic-rng.js]] · `worldgenMacro.buildMacroSubSeedNamespace`, `worldgenMacro.deriveMacroSubSeed`
- [[code/js/worldgen/macro/region-contracts|worldgen/macro/region-contracts.js]] · `worldgenMacro.createRiverBasinRecordSkeleton`, `worldgenMacro.validateRiverBasinRecord`

## Где используется
- [[code/js/worldgen/macro/physical/generators/index|worldgen/macro/physical/generators/index.js]] · `worldgenMacro.getRiverSystemGeneratorDescriptor`, `worldgenMacro.generateRiverSystem`

Неоднозначные имена — `worldgenMacro.buildFieldDebugArtifact`.
