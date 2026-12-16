# master-seed-generator.js

Код — `js/worldgen/phase0/master-seed-generator.js` · загрузка через `index.html`
Раздел — [[phase0]]

## Точки входа
`worldgenPhase0.assemblePhase0Bundle`, `worldgenPhase0.normalizePhase0Input`, `worldgenPhase0.deriveStreamsForProfile`, `worldgenPhase0.createPhase0World`, `worldgenPhase0.intakeBaseRandomSeed`, `worldgenPhase0.intakeWorldPresetMode`, `worldgenPhase0.intakeHardConstraintsProfile`, `worldgenPhase0.normalizePhase0Options`, `worldgenPhase0.getPhase0GenerationScaffoldStatus`

## Читает
- [[code/js/worldgen/phase0/shared|worldgen/phase0/shared.js]] · `worldgenPhase0.normalizeSeed`, `worldgenPhase0.getRegisteredModules`, `worldgenPhase0.getPipelineStepDescriptors` и ещё 5
- [[code/js/worldgen/phase0/contracts|worldgen/phase0/contracts.js]] · `worldgenPhase0.getPhase0ContractFactories`, `worldgenPhase0.createWorldSeedProfileSkeleton`, `worldgenPhase0.createDerivedWorldTendenciesSkeleton` и ещё 3
- [[code/js/worldgen/phase0/validation|worldgen/phase0/validation.js]] · `worldgenPhase0.buildPhase0ValidationReport`, `worldgenPhase0.validatePhase0Export`
- [[code/js/worldgen/phase0/causal-streams|worldgen/phase0/causal-streams.js]] · `worldgenPhase0.causalStreams`
- [[code/js/worldgen/phase0/derived-tendencies|worldgen/phase0/derived-tendencies.js]] · `worldgenPhase0.deriveWorldTendencies`
- [[code/js/worldgen/phase0/subseed-deriver|worldgen/phase0/subseed-deriver.js]] · `worldgenPhase0.deriveWorldSubSeedMap`
- [[code/js/worldgen/phase0/world-profile-synthesizer|worldgen/phase0/world-profile-synthesizer.js]] · `worldgenPhase0.buildWorldSeedProfile`

## Где используется
- [[code/js/worldgen/phase0/adapters/index|worldgen/phase0/adapters/index.js]] · `worldgenPhase0.assemblePhase0Bundle`, `worldgenPhase0.createPhase0World`
- [[code/js/worldgen/phase0/debug/index|worldgen/phase0/debug/index.js]] · `worldgenPhase0.assemblePhase0Bundle`
- [[code/js/worldgen/phase0/validation|worldgen/phase0/validation.js]] · `worldgenPhase0.deriveStreamsForProfile`
- [[code/js/worldgen/phase0/world-profile-synthesizer|worldgen/phase0/world-profile-synthesizer.js]] · `worldgenPhase0.normalizePhase0Input`
