# marine-carving-generator.js

Код — `js/worldgen/macro/marine-carving-generator.js` · загрузка через `index.html`
Раздел — [[climate]]

## Точки входа
`worldgenMacro.getMarineCarvingGeneratorDescriptor`, `worldgenMacro.generateMarineCarving`, `worldgenMacro.getMarineCarvingInputContract`, `worldgenMacro.getMarineCarvingOutputContract`, `worldgenMacro.getMarineInvasionFieldContract`, `worldgenMacro.getBayCarvedLandWaterMaskFieldContract`, `worldgenMacro.getBayCarvingSummaryContract`, `worldgenMacro.getStraitCarvedLandWaterMaskFieldContract`, `worldgenMacro.getStraitCarvingSummaryContract`, `worldgenMacro.getIslandChainFragmentedLandWaterMaskFieldContract` и ещё 15

## Читает
- [[code/js/worldgen/macro/shared|worldgen/macro/shared.js]] · `worldgenMacro.phaseVersion`, `worldgenMacro.normalizeSeed`, `worldgenMacro.phaseId` и ещё 2
- [[code/js/worldgen/macro/deterministic-rng|worldgen/macro/deterministic-rng.js]] · `worldgenMacro.buildMacroSubSeedNamespace`, `worldgenMacro.deriveMacroSubSeed`
- [[code/js/worldgen/macro/continental-shoreline|worldgen/macro/continental-shoreline.js]] · `worldgenMacro.getContinentMinimumSize`
- [[code/js/worldgen/macro/final-terrain|worldgen/macro/final-terrain.js]] · `worldgenMacro.buildFinalTerrain`
- [[code/js/worldgen/macro/relief-elevation-generator|worldgen/macro/relief-elevation-generator.js]] · `worldgenMacro.collectLandWaterComponents`
- [[code/js/worldgen/macro/seed-constraint-bounds|worldgen/macro/seed-constraint-bounds.js]] · `worldgenMacro.normalizePhase1SeedConstraintValue`

## Где используется
- [[code/js/worldgen/macro/physical/generators/index|worldgen/macro/physical/generators/index.js]] · `worldgenMacro.getMarineCarvingGeneratorDescriptor`, `worldgenMacro.generateMarineCarving`
