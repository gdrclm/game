# relief-elevation-generator.js

Код — `js/worldgen/macro/relief-elevation-generator.js` · загрузка через `index.html`
Раздел — [[geology]]

## Точки входа
`worldgenMacro.collectLandWaterComponents`, `worldgenMacro.generateReliefElevation`, `worldgenMacro.getReliefElevationGeneratorDescriptor`, `worldgenMacro.sampleInitialSubmarineBed`, `worldgenMacro.generateContinentBodies`, `worldgenMacro.generateReliefRegions`, `worldgenMacro.getReliefElevationInputContract`, `worldgenMacro.getReliefElevationOutputContract`, `worldgenMacro.getBaseContinentalMassFieldContract`, `worldgenMacro.getMacroElevationFieldContract` и ещё 24

## Читает
- [[code/js/worldgen/macro/shared|worldgen/macro/shared.js]] · `worldgenMacro.todoContractedCode`, `worldgenMacro.phaseVersion`, `worldgenMacro.normalizeSeed` и ещё 4
- [[code/js/worldgen/macro/tectonic-skeleton-generator|worldgen/macro/tectonic-skeleton-generator.js]] · `worldgenMacro.readRidgeLoad`, `worldgenMacro.generateMountainBeltCandidates`, `worldgenMacro.generateBasinSeeds` и ещё 1
- [[code/js/worldgen/macro/continental-shoreline|worldgen/macro/continental-shoreline.js]] · `worldgenMacro.getContinentMinimumSize`, `worldgenMacro.selectContinentalShoreline`
- [[code/js/worldgen/macro/deterministic-rng|worldgen/macro/deterministic-rng.js]] · `worldgenMacro.buildMacroSubSeedNamespace`, `worldgenMacro.deriveMacroSubSeed`
- [[code/js/worldgen/macro/independent-water-datum|worldgen/macro/independent-water-datum.js]] · `worldgenMacro.buildIndependentShoreline`, `worldgenMacro.referenceBasinWaterInventory`
- [[code/js/worldgen/macro/region-contracts|worldgen/macro/region-contracts.js]] · `worldgenMacro.createContinentRecordSkeleton`, `worldgenMacro.createReliefRegionRecordSkeleton`
- [[code/js/worldgen/macro/crust-relief-response|worldgen/macro/crust-relief-response.js]] · `worldgenMacro.applyCrustReliefResponse`
- [[code/js/worldgen/macro/mask-field|worldgen/macro/mask-field.js]] · `worldgenMacro.createMaskField`
- [[code/js/worldgen/macro/offshore-elevation|worldgen/macro/offshore-elevation.js]] · `worldgenMacro.raiseOffshoreHotspotChain`
- [[code/js/worldgen/macro/scalar-field|worldgen/macro/scalar-field.js]] · `worldgenMacro.createScalarField`

## Где используется
- [[code/js/worldgen/macro/macro-geography-generator|worldgen/macro/macro-geography-generator.js]] · `worldgenMacro.generateReliefElevation`, `worldgenMacro.collectLandWaterComponents`, `worldgenMacro.generateContinentBodies` и ещё 1
- [[code/js/worldgen/macro/physical/generators/index|worldgen/macro/physical/generators/index.js]] · `worldgenMacro.getReliefElevationGeneratorDescriptor`, `worldgenMacro.generateReliefElevation`
- [[code/js/worldgen/macro/coastal-access-topology|worldgen/macro/coastal-access-topology.js]] · `worldgenMacro.collectLandWaterComponents`
- [[code/js/worldgen/macro/continental-crust|worldgen/macro/continental-crust.js]] · `worldgenMacro.collectLandWaterComponents`
- [[code/js/worldgen/macro/crust-relief-response|worldgen/macro/crust-relief-response.js]] · `worldgenMacro.sampleInitialSubmarineBed`
- [[code/js/worldgen/macro/marine-carving-generator|worldgen/macro/marine-carving-generator.js]] · `worldgenMacro.collectLandWaterComponents`

Неоднозначные имена — `worldgenMacro.buildFieldDebugArtifact`.
