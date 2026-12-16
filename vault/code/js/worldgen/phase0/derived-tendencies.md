# derived-tendencies.js

Код — `js/worldgen/phase0/derived-tendencies.js` · загрузка через `index.html`
Раздел — [[phase0]]

## Точки входа
`worldgenPhase0.deriveWorldTendencies`, `worldgenPhase0.synthesizeLikelyWorldPattern`, `worldgenPhase0.synthesizeLikelyConflictMode`, `worldgenPhase0.synthesizeLikelyCollapseMode`, `worldgenPhase0.synthesizeLikelyReligiousPattern`, `worldgenPhase0.synthesizeLikelyArchipelagoRole`

## Читает
- [[code/js/worldgen/phase0/contracts|worldgen/phase0/contracts.js]] · `worldgenPhase0.createDerivedWorldTendenciesSkeleton`, `worldgenPhase0.assertDerivedWorldTendencies`
- [[code/js/worldgen/phase0/shared|worldgen/phase0/shared.js]] · `worldgenPhase0.registerModule`, `worldgenPhase0.registerPipelineStep`
- [[code/js/worldgen/phase0/world-profile-synthesizer|worldgen/phase0/world-profile-synthesizer.js]] · `worldgenPhase0.getWorldSeedProfileAxisFieldIds`

## Где используется
- [[code/js/worldgen/phase0/master-seed-generator|worldgen/phase0/master-seed-generator.js]] · `worldgenPhase0.deriveWorldTendencies`
- [[code/js/worldgen/phase0/validation|worldgen/phase0/validation.js]] · `worldgenPhase0.deriveWorldTendencies`
