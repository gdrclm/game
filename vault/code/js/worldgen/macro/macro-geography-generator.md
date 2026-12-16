# macro-geography-generator.js

Код — `js/worldgen/macro/macro-geography-generator.js` · загрузка через `index.html`
Раздел — [[macro]]

## Точки входа
- `generateMacroGeographyEndToEnd(input = {})` — принимает исходные данные мира и переданные стадии, собирает пакет Phase 1 и пакет передачи в Phase 2.
- `invalidateSuppliedClimate(input)` — при наличии climateEnvelope возвращает копию входа без климатической и следующих стадий, их алиасов и validationRebalance. Климат заново вычисляет [[code/js/worldgen/macro/climate-envelope-generator|climate-envelope-generator.js]].

`worldgenMacro.generateMacroGeographyPackage`, `worldgenMacro.buildMacroGeographyHandoffPackage`, `worldgenMacro.buildDownstreamGeneratorIntegrationHook`, `worldgenMacro.generateMacroGeographyEndToEnd`, `worldgenMacro.getMacroGenerationScaffoldStatus`

## Читает · показано 10 из 14
- [[code/js/worldgen/macro/shared|worldgen/macro/shared.js]] · `worldgenMacro.phaseVersion`, `worldgenMacro.createTodoContractedError`, `worldgenMacro.normalizeSeed` и ещё 5
- [[code/js/worldgen/macro/relief-elevation-generator|worldgen/macro/relief-elevation-generator.js]] · `worldgenMacro.generateReliefElevation`, `worldgenMacro.collectLandWaterComponents`, `worldgenMacro.generateContinentBodies` и ещё 1
- [[code/js/worldgen/macro/regional-archipelago|worldgen/macro/regional-archipelago.js]] · `worldgenMacro.buildRegionalArchipelago`, `worldgenMacro.bindRegionalArchipelago`
- [[code/js/worldgen/macro/tectonic-skeleton-generator|worldgen/macro/tectonic-skeleton-generator.js]] · `worldgenMacro.generateSharedFaceTectonicSkeleton`, `worldgenMacro.generateObservedContactTectonicSkeleton`
- [[code/js/worldgen/macro/archipelago-significance-generator|worldgen/macro/archipelago-significance-generator.js]] · `worldgenMacro.generateArchipelagoSignificance`
- [[code/js/worldgen/macro/connectivity-graph-builder|worldgen/macro/connectivity-graph-builder.js]] · `worldgenMacro.resolvePhysicalCoastalTopology`
- [[code/js/worldgen/macro/continental-crust|worldgen/macro/continental-crust.js]] · `worldgenMacro.buildContinentalCrust`
- [[code/js/worldgen/macro/continental-shoreline|worldgen/macro/continental-shoreline.js]] · `worldgenMacro.getContinentMinimumSize`
- [[code/js/worldgen/macro/contracts|worldgen/macro/contracts.js]] · `worldgenMacro.getMacroGeographyPackageContract`
- [[code/js/worldgen/macro/debug/index|worldgen/macro/debug/index.js]] · `worldgenMacro.buildDebugArtifactBundle`

## Где используется
- [[code/js/worldgen/macro/orchestration/index|worldgen/macro/orchestration/index.js]] · `worldgenMacro.generateMacroGeographyPackage`
