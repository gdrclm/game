# subseed-deriver.js

Код — `js/worldgen/phase0/subseed-deriver.js` · загрузка через `index.html`
Раздел — [[phase0]]

## Точки входа
`worldgenPhase0.getPhaseSubSeedNamespaceRegistry`, `worldgenPhase0.deriveWorldSubSeedMap`, `worldgenPhase0.getPhaseSubSeedNamingConventions`, `worldgenPhase0.resolvePhaseSubSeedNamespace`, `worldgenPhase0.getDownstreamReadableSubSeedExportContract`, `worldgenPhase0.buildDownstreamReadableSubSeedExport`, `worldgenPhase0.resolveDownstreamReadableSubSeedEntry`, `worldgenPhase0.deriveCollisionSafeNamespaceSeed`

## Читает
- [[code/js/worldgen/phase0/contracts|worldgen/phase0/contracts.js]] · `worldgenPhase0.createWorldSeedProfileSkeleton`, `worldgenPhase0.createWorldSubSeedMapSkeleton`, `worldgenPhase0.assertWorldSubSeedMap`
- [[code/js/worldgen/phase0/shared|worldgen/phase0/shared.js]] · `worldgenPhase0.normalizeSeed`, `worldgenPhase0.registerModule`, `worldgenPhase0.registerPipelineStep`
- [[code/js/worldgen/phase0/world-profile-synthesizer|worldgen/phase0/world-profile-synthesizer.js]] · `worldgenPhase0.getWorldSeedProfileAxisFieldIds`

## Где используется
- [[code/js/worldgen/phase0/validation|worldgen/phase0/validation.js]] · `worldgenPhase0.getPhaseSubSeedNamespaceRegistry`, `worldgenPhase0.deriveWorldSubSeedMap`
- [[code/js/worldgen/phase0/causal-streams|worldgen/phase0/causal-streams.js]] · `worldgenPhase0.getPhaseSubSeedNamespaceRegistry`
- [[code/js/worldgen/phase0/debug/index|worldgen/phase0/debug/index.js]] · `worldgenPhase0.getPhaseSubSeedNamespaceRegistry`
- [[code/js/worldgen/phase0/master-seed-generator|worldgen/phase0/master-seed-generator.js]] · `worldgenPhase0.deriveWorldSubSeedMap`
