# world-profile-synthesizer.js

Код — `js/worldgen/phase0/world-profile-synthesizer.js` · загрузка через `index.html`
Раздел — [[phase0]]

## Точки входа
`worldgenPhase0.getWorldSeedProfileAxisFieldIds`, `worldgenPhase0.buildWorldSeedProfile`, `worldgenPhase0.getAntiFlatnessShapingConfig`, `worldgenPhase0.getCorrelationShapingConfig`, `worldgenPhase0.getPairConsistencyConfig`, `worldgenPhase0.enforceNormalizedProfileValueRange`, `worldgenPhase0.enforceNormalizedLatentAxisRanges`, `worldgenPhase0.sampleCorrelationClusters`, `worldgenPhase0.shapeCorrelatedAxisValue`, `worldgenPhase0.applyCorrelationShaping` и ещё 5

## Читает
- [[code/js/worldgen/phase0/shared|worldgen/phase0/shared.js]] · `worldgenPhase0.normalizeSeed`, `worldgenPhase0.registerModule`, `worldgenPhase0.registerPipelineStep`
- [[code/js/worldgen/phase0/contracts|worldgen/phase0/contracts.js]] · `worldgenPhase0.createWorldSeedProfileSkeleton`, `worldgenPhase0.assertWorldSeedProfile`
- [[code/js/worldgen/phase0/deterministic-rng|worldgen/phase0/deterministic-rng.js]] · `worldgenPhase0.createPhase0Rng`
- [[code/js/worldgen/phase0/master-seed-generator|worldgen/phase0/master-seed-generator.js]] · `worldgenPhase0.normalizePhase0Input`
- [[code/js/worldgen/phase0/world-tone-synthesizer|worldgen/phase0/world-tone-synthesizer.js]] · `worldgenPhase0.synthesizeWorldTone`

## Где используется
- [[code/js/worldgen/phase0/debug/index|worldgen/phase0/debug/index.js]] · `worldgenPhase0.getWorldSeedProfileAxisFieldIds`
- [[code/js/worldgen/phase0/derived-tendencies|worldgen/phase0/derived-tendencies.js]] · `worldgenPhase0.getWorldSeedProfileAxisFieldIds`
- [[code/js/worldgen/phase0/master-seed-generator|worldgen/phase0/master-seed-generator.js]] · `worldgenPhase0.buildWorldSeedProfile`
- [[code/js/worldgen/phase0/subseed-deriver|worldgen/phase0/subseed-deriver.js]] · `worldgenPhase0.getWorldSeedProfileAxisFieldIds`
- [[code/js/worldgen/phase0/validation|worldgen/phase0/validation.js]] · `worldgenPhase0.getWorldSeedProfileAxisFieldIds`
- [[code/js/worldgen/phase0/world-tone-synthesizer|worldgen/phase0/world-tone-synthesizer.js]] · `worldgenPhase0.getWorldSeedProfileAxisFieldIds`
