# contracts.js

Код — `js/worldgen/phase0/contracts.js` · загрузка через `index.html`
Раздел — [[phase0]]

## Точки входа
`worldgenPhase0.createWorldSeedProfileSkeleton`, `worldgenPhase0.createDerivedWorldTendenciesSkeleton`, `worldgenPhase0.createWorldSubSeedMapSkeleton`, `worldgenPhase0.getPhase0ContractFactories`, `worldgenPhase0.createPhase0ValidationReportSkeleton`, `worldgenPhase0.assertWorldSubSeedMap`, `worldgenPhase0.assertPhase0BundleShape`, `worldgenPhase0.getPhase0BundleContract`, `worldgenPhase0.assertWorldSeedProfile`, `worldgenPhase0.assertDerivedWorldTendencies` и ещё 17

## Читает
- [[code/js/worldgen/phase0/shared|worldgen/phase0/shared.js]] · `worldgenPhase0.phaseVersion`, `worldgenPhase0.normalizeSeed`, `worldgenPhase0.registerModule`
- [[code/js/worldgen/phase0/causal-streams|worldgen/phase0/causal-streams.js]] · `worldgenPhase0.causalStreams`

## Где используется
- [[code/js/worldgen/phase0/validation|worldgen/phase0/validation.js]] · `worldgenPhase0.createWorldSeedProfileSkeleton`, `worldgenPhase0.createDerivedWorldTendenciesSkeleton`, `worldgenPhase0.createWorldSubSeedMapSkeleton` и ещё 4
- [[code/js/worldgen/phase0/master-seed-generator|worldgen/phase0/master-seed-generator.js]] · `worldgenPhase0.getPhase0ContractFactories`, `worldgenPhase0.createWorldSeedProfileSkeleton`, `worldgenPhase0.createDerivedWorldTendenciesSkeleton` и ещё 3
- [[code/js/worldgen/phase0/subseed-deriver|worldgen/phase0/subseed-deriver.js]] · `worldgenPhase0.createWorldSeedProfileSkeleton`, `worldgenPhase0.createWorldSubSeedMapSkeleton`, `worldgenPhase0.assertWorldSubSeedMap`
- [[code/js/worldgen/phase0/derived-tendencies|worldgen/phase0/derived-tendencies.js]] · `worldgenPhase0.createDerivedWorldTendenciesSkeleton`, `worldgenPhase0.assertDerivedWorldTendencies`
- [[code/js/worldgen/phase0/world-profile-synthesizer|worldgen/phase0/world-profile-synthesizer.js]] · `worldgenPhase0.createWorldSeedProfileSkeleton`, `worldgenPhase0.assertWorldSeedProfile`
- [[code/js/worldgen/phase0/adapters/index|worldgen/phase0/adapters/index.js]] · `worldgenPhase0.getPhase0BundleContract`
- [[code/js/worldgen/phase0/causal-streams|worldgen/phase0/causal-streams.js]] · `worldgenPhase0.assertWorldSubSeedMap`
