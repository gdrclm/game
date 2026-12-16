# tectonic-skeleton-generator.js

Код — `js/worldgen/macro/tectonic-skeleton-generator.js` · загрузка через `index.html`
Раздел — [[geology]]

## Точки входа
`worldgenMacro.readRidgeLoad`, `worldgenMacro.getTectonicSkeletonGeneratorDescriptor`, `worldgenMacro.generatePlateSeedDistribution`, `worldgenMacro.generateBasinSeeds`, `worldgenMacro.generateMountainBeltCandidates`, `worldgenMacro.buildTectonicFieldSnapshots`, `worldgenMacro.generateTectonicSkeleton`, `worldgenMacro.generateSharedFaceTectonicSkeleton`, `worldgenMacro.generateObservedContactTectonicSkeleton`, `worldgenMacro.getTectonicSkeletonInputContract` и ещё 28

## Читает
- [[code/js/worldgen/macro/shared|worldgen/macro/shared.js]] · `worldgenMacro.todoContractedCode`, `worldgenMacro.phaseVersion`, `worldgenMacro.normalizeSeed` и ещё 4
- [[code/js/worldgen/macro/deterministic-rng|worldgen/macro/deterministic-rng.js]] · `worldgenMacro.buildMacroSubSeedNamespace`, `worldgenMacro.deriveMacroSubSeed`, `worldgenMacro.createMacroRng`
- [[code/js/worldgen/macro/region-contracts|worldgen/macro/region-contracts.js]] · `worldgenMacro.createPlateRecordSkeleton`, `worldgenMacro.createMountainSystemRecordSkeleton`
- [[code/js/worldgen/macro/directional-field|worldgen/macro/directional-field.js]] · `worldgenMacro.createDirectionalField`
- [[code/js/worldgen/macro/finite-contact|worldgen/macro/finite-contact.js]] · `worldgenMacro.finiteContact`
- [[code/js/worldgen/macro/scalar-field|worldgen/macro/scalar-field.js]] · `worldgenMacro.createScalarField`

## Где используется
- [[code/js/worldgen/macro/relief-elevation-generator|worldgen/macro/relief-elevation-generator.js]] · `worldgenMacro.readRidgeLoad`, `worldgenMacro.generateMountainBeltCandidates`, `worldgenMacro.generateBasinSeeds` и ещё 1
- [[code/js/worldgen/macro/macro-geography-generator|worldgen/macro/macro-geography-generator.js]] · `worldgenMacro.generateSharedFaceTectonicSkeleton`, `worldgenMacro.generateObservedContactTectonicSkeleton`
- [[code/js/worldgen/macro/physical/generators/index|worldgen/macro/physical/generators/index.js]] · `worldgenMacro.getTectonicSkeletonGeneratorDescriptor`, `worldgenMacro.generateTectonicSkeleton`
- [[code/js/worldgen/macro/final-terrain|worldgen/macro/final-terrain.js]] · `worldgenMacro.readRidgeLoad`
- [[code/js/worldgen/macro/physical/debug/index|worldgen/macro/physical/debug/index.js]] · `worldgenMacro.buildTectonicFieldSnapshots`

Неоднозначные имена — `worldgenMacro.buildFieldDebugArtifact`.
