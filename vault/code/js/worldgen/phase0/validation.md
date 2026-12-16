# validation.js

Код — `js/worldgen/phase0/validation.js` · загрузка через `index.html`
Раздел — [[phase0]]

## Точки входа
`worldgenPhase0.buildPhase0ValidationReport`, `worldgenPhase0.validatePhase0Export`, `worldgenPhase0.getPhase0ExpressivenessScoringConfig`, `worldgenPhase0.getPhase0ControlledExtremenessScoringConfig`, `worldgenPhase0.getPhase0DerivedReadabilityScoringConfig`, `worldgenPhase0.getPhase0DownstreamUsabilityScoringConfig`, `worldgenPhase0.getPhase0RerollAdviceConfig`, `worldgenPhase0.getPhase0ArchipelagoPotentialScoringConfig`, `worldgenPhase0.scorePhase0Expressiveness`, `worldgenPhase0.scorePhase0ControlledExtremeness` и ещё 16

## Читает
- [[code/js/worldgen/phase0/contracts|worldgen/phase0/contracts.js]] · `worldgenPhase0.createWorldSeedProfileSkeleton`, `worldgenPhase0.createDerivedWorldTendenciesSkeleton`, `worldgenPhase0.createWorldSubSeedMapSkeleton` и ещё 4
- [[code/js/worldgen/phase0/shared|worldgen/phase0/shared.js]] · `worldgenPhase0.registerModule`, `worldgenPhase0.registerPipelineStep`
- [[code/js/worldgen/phase0/subseed-deriver|worldgen/phase0/subseed-deriver.js]] · `worldgenPhase0.getPhaseSubSeedNamespaceRegistry`, `worldgenPhase0.deriveWorldSubSeedMap`
- [[code/js/worldgen/phase0/derived-tendencies|worldgen/phase0/derived-tendencies.js]] · `worldgenPhase0.deriveWorldTendencies`
- [[code/js/worldgen/phase0/master-seed-generator|worldgen/phase0/master-seed-generator.js]] · `worldgenPhase0.deriveStreamsForProfile`
- [[code/js/worldgen/phase0/world-profile-synthesizer|worldgen/phase0/world-profile-synthesizer.js]] · `worldgenPhase0.getWorldSeedProfileAxisFieldIds`
- [[code/js/worldgen/phase0/world-tone-synthesizer|worldgen/phase0/world-tone-synthesizer.js]] · `worldgenPhase0.synthesizeWorldTone`

## Где используется
- [[code/js/worldgen/phase0/master-seed-generator|worldgen/phase0/master-seed-generator.js]] · `worldgenPhase0.buildPhase0ValidationReport`, `worldgenPhase0.validatePhase0Export`
- [[code/js/worldgen/phase0/debug/index|worldgen/phase0/debug/index.js]] · `worldgenPhase0.buildPhase0ValidationReport`
